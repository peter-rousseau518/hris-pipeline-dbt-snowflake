"""HRIS Workforce Dashboard (Streamlit in Snowflake).

Reads only the KPI marts and dimensions in HRIS_PROD.GOLD, never individual-level sensitive fields.
Groups under 5 people arrive already suppressed by dbt, so nothing here can reveal one person.
All data is fictitious.
"""
import pandas as pd
import streamlit as st
from snowflake.snowpark.context import get_active_session

st.set_page_config(page_title="HRIS Workforce Dashboard", layout="wide")
session = get_active_session()
DB = "HRIS_PROD.GOLD"   # the dashboard reads production only


# ------------------------------------------------------------------ data
@st.cache_data(ttl=60)
def data_as_of():
    """Time of the last successful dbt build, checked at most once a minute."""
    try:
        return session.sql(f"select max(refreshed_at) as t from {DB}.refresh_log").to_pandas().iloc[0, 0]
    except Exception:
        return None


@st.cache_data(ttl=3600)
def query(sql, as_of):
    """Run a query. as_of is part of the cache key, so a new dbt build reloads the data."""
    df = session.sql(sql).to_pandas()
    df.columns = [c.lower() for c in df.columns]
    for c in df.columns:
        if df[c].dtype == object:
            converted = pd.to_numeric(df[c], errors="coerce")
            if converted.notna().sum() == df[c].notna().sum() and df[c].notna().any():
                df[c] = converted
    return df


as_of = data_as_of()
key = str(as_of)
monthly = query(f"select * from {DB}.kpi_workforce_monthly order by month_start", key)
turnover_groups = query(f"select * from {DB}.kpi_turnover_r12_by_group", key)
eng_year = query(f"select * from {DB}.kpi_engagement_by_year order by survey_year", key)
eng_groups = query(f"select * from {DB}.kpi_engagement_by_group", key)
spanish_loc = query(f"select * from {DB}.kpi_spanish_locations", key)
spanish_mgr = query(f"select * from {DB}.kpi_spanish_managers", key)
spanish_share = query(
    f"select avg(case when is_spanish_speaker then 1 else 0 end) as share from {DB}.dim_employee where is_active", key)

monthly["month_start"] = pd.to_datetime(monthly["month_start"])
monthly["month"] = monthly["month_start"].dt.strftime("%Y-%m")
latest = monthly.iloc[-1]
previous = monthly.iloc[-2]


def pct(x, digits=1):
    return "–" if pd.isna(x) else f"{x * 100:.{digits}f}%"


# ------------------------------------------------------------------ header
st.title("HRIS Workforce Dashboard")
st.caption("Fictitious data for a landscape-supply distributor: 306 branches, 8 regions. "
           f"Latest month: {latest['month_start']:%B %Y}.")
st.sidebar.caption(f"Data as of {pd.Timestamp(as_of):%b %d, %Y %H:%M}" if as_of is not None else "Data as of: unknown")
st.sidebar.info("Privacy: groups with fewer than 5 people are hidden, and no individual's gender, "
                "race/ethnicity, age or pay is shown.")

overview, trend, by_group, engagement, spanish = st.tabs(
    ["Overview", "Headcount & Turnover", "Turnover by Group", "Engagement", "Spanish Speakers"])

# ------------------------------------------------------------------ overview
with overview:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Headcount", f"{int(latest['headcount']):,}",
              f"{int(latest['headcount'] - previous['headcount']):+,} vs last month")
    c2.metric("Average headcount (R12)", f"{latest['avg_headcount_r12']:,.1f}")
    c3.metric("Turnover (R12)", pct(latest["turnover_rate_r12"]))
    c4.metric("Voluntary turnover (R12)", pct(latest["voluntary_turnover_rate_r12"]))

    this_year = eng_year.iloc[-1]
    last_year = eng_year.iloc[-2] if len(eng_year) > 1 else None
    c5, c6, c7, c8 = st.columns(4)
    c5.metric(f"Promotions ({latest['month_start']:%b %Y})", f"{int(latest['promotions']):,}")
    c6.metric(f"Promotions YTD {int(latest['calendar_year'])}", f"{int(latest['promotions_ytd']):,}")
    c7.metric(f"Engagement {int(this_year['survey_year'])} (1-5)", f"{this_year['avg_engagement_score']:.2f}",
              None if last_year is None else f"{this_year['avg_engagement_score'] - last_year['avg_engagement_score']:+.2f} vs {int(last_year['survey_year'])}")
    c8.metric("Spanish-speaking employees", pct(spanish_share.iloc[0, 0]))

    st.caption("R12 = rolling 12 months. Average headcount = sum of the last 12 month-end headcounts / 12. "
               "Turnover = terminations in the last 12 months / average headcount.")

# ------------------------------------------------------------------ trend
with trend:
    st.subheader("Month-end headcount")
    st.line_chart(monthly.set_index("month")[["headcount"]])

    st.subheader("Turnover, rolling 12 months (%)")
    r12 = monthly.dropna(subset=["turnover_rate_r12"]).set_index("month")
    st.line_chart((r12[["turnover_rate_r12", "voluntary_turnover_rate_r12"]] * 100)
                  .rename(columns={"turnover_rate_r12": "Total", "voluntary_turnover_rate_r12": "Voluntary"}))

    st.subheader("Hires and terminations by month")
    st.bar_chart(monthly.set_index("month")[["hires", "terminations"]])

    with st.expander("Monthly table"):
        table = monthly[["month", "headcount", "hires", "terminations", "voluntary_terminations", "promotions",
                         "promotions_ytd", "avg_headcount_r12", "turnover_rate_r12"]].copy()
        table["turnover_rate_r12"] = table["turnover_rate_r12"].map(pct)
        st.dataframe(table.set_index("month"))

# ------------------------------------------------------------------ turnover by group
with by_group:
    dims = ["Region", "Gender", "Race / Ethnicity", "Job Profile", "Tenure Group", "Age Group"]
    dim = st.selectbox("Break turnover down by", dims, key="turnover_dim")
    g = turnover_groups[turnover_groups["dimension"] == dim].sort_values("group_value")
    shown = g[~g["is_small_group"].astype(bool)]
    st.subheader(f"Turnover (R12) by {dim.lower()}, % of average headcount")
    st.bar_chart((shown.set_index("group_value")[["turnover_rate_r12", "voluntary_turnover_rate_r12"]] * 100)
                 .rename(columns={"turnover_rate_r12": "Total", "voluntary_turnover_rate_r12": "Voluntary"}))
    hidden = int(g["is_small_group"].astype(bool).sum())
    if hidden:
        st.caption(f"{hidden} group(s) with fewer than 5 people are hidden.")
    out = shown[["group_value", "avg_headcount_r12", "terminations_r12", "voluntary_terminations_r12",
                 "turnover_rate_r12", "voluntary_turnover_rate_r12"]].copy()
    out["turnover_rate_r12"] = out["turnover_rate_r12"].map(pct)
    out["voluntary_turnover_rate_r12"] = out["voluntary_turnover_rate_r12"].map(pct)
    st.dataframe(out.rename(columns={"group_value": dim}).set_index(dim))

# ------------------------------------------------------------------ engagement
with engagement:
    st.subheader("Engagement survey by year")
    ey = eng_year.copy()
    ey["response_rate"] = ey["response_rate"].map(pct)
    st.dataframe(ey[["survey_year", "survey_date", "responses", "eligible_employees", "response_rate",
                     "avg_engagement_score"]].set_index("survey_year"))

    left, right = st.columns(2)
    edim = left.selectbox("Break engagement down by", dims, key="eng_dim")
    years = sorted(eng_groups["survey_year"].astype(int).unique())
    eyear = right.selectbox("Survey year", years, index=len(years) - 1)
    eg = eng_groups[(eng_groups["dimension"] == edim) & (eng_groups["survey_year"].astype(int) == eyear)]
    eg_shown = eg[~eg["is_small_group"].astype(bool)].sort_values("group_value")
    st.subheader(f"Average engagement score ({eyear}) by {edim.lower()}")
    st.bar_chart(eg_shown.set_index("group_value")[["avg_engagement_score"]])
    hidden = int(eg["is_small_group"].astype(bool).sum())
    if hidden:
        st.caption(f"{hidden} group(s) with fewer than 5 responses are hidden.")

# ------------------------------------------------------------------ spanish speakers
with spanish:
    # Corporate has managers but no branches, so the list combines both sources
    regions = sorted(set(spanish_loc["region"]) | set(spanish_mgr["manager_region"]))
    chosen = st.multiselect("Region", regions, default=regions)
    loc = spanish_loc[spanish_loc["region"].isin(chosen)]
    mgr = spanish_mgr[spanish_mgr["manager_region"].isin(chosen)]
    if not chosen:
        st.warning("Choose at least one region.")
        st.stop()

    requiring = loc[loc["requires_spanish_speaker"].astype(bool)]
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Spanish speakers at branches",
              pct(loc["spanish_speakers"].sum() / loc["active_employees"].sum() if len(loc) else None))
    s2.metric("Managers with ≥1 Spanish-speaking report",
              pct(mgr["has_spanish_speaking_report"].astype(bool).mean() if len(mgr) else None))
    s3.metric("Branches with a Spanish speaker",
              f"{int(loc['has_spanish_speaker'].astype(bool).sum())} of {len(loc)}" if len(loc) else "–")
    s4.metric("Branches that require one: covered",
              pct(requiring["has_spanish_speaker"].astype(bool).mean() if len(requiring) else None))

    st.subheader("By region")
    by_region = loc.groupby("region").agg(
        active_employees=("active_employees", "sum"),
        spanish_speakers=("spanish_speakers", "sum"),
        branches=("location_id", "count"),
        branches_requiring=("requires_spanish_speaker", lambda s: int(s.astype(bool).sum())),
        coverage_gaps=("coverage_gap", lambda s: int(s.astype(bool).sum())))
    by_region["spanish_share"] = (by_region["spanish_speakers"] / by_region["active_employees"]).map(pct)
    st.dataframe(by_region)

    st.subheader("Coverage gaps: branches that require a Spanish speaker and have none")
    gaps = loc[loc["coverage_gap"].astype(bool)][["location_id", "location_name", "state", "area", "region",
                                                  "active_employees"]]
    if gaps.empty:
        st.success("No gaps in the selected regions.")
    else:
        st.dataframe(gaps.set_index("location_id"))
