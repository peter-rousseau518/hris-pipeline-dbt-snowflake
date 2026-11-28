import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import kpi_queries as k

OUT = "HRIS KPI Workbook.xlsx"
F = "Arial"
H_FILL = PatternFill("solid", fgColor="1F3864")
SUB_FILL = PatternFill("solid", fgColor="D9E2F3")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
PCT = "0.0%"
NUM = "#,##0"
DEC1 = "#,##0.0"

wb = Workbook()


def title(ws, text, sub=None):
    ws["A1"] = text
    ws["A1"].font = Font(name=F, size=14, bold=True, color="1F3864")
    if sub:
        ws["A2"] = sub
        ws["A2"].font = Font(name=F, size=9, italic=True, color="595959")


def header(ws, row, cols, start_col=1):
    for i, c in enumerate(cols):
        cell = ws.cell(row=row, column=start_col + i, value=c)
        cell.font = Font(name=F, bold=True, color="FFFFFF", size=10)
        cell.fill = H_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        cell.border = BOX


def body(cell, fmt=None, bold=False):
    cell.font = Font(name=F, size=10, bold=bold)
    cell.border = BOX
    if fmt:
        cell.number_format = fmt


def widths(ws, w):
    for i, x in enumerate(w, 1):
        ws.column_dimensions[get_column_letter(i)].width = x


FILTER_LABEL = {"Region": "Region", "Gender": "Employee Gender", "Race_Ethnicity": "Race / Ethnicity",
                "Job_Profile_Name": "Job Profile", "tenure_group": "Tenure Group", "age_group": "Employee Age Group"}

# =============================================================== Monthly Trend
ws = wb.active
ws.title = "Monthly Trend"
title(ws, "Monthly Headcount, Turnover and Promotions",
      "Jan 2024 – Nov 2026. Counts come from the HRIS files; every rate is a formula on this sheet. "
      "November 2026 is as of the extract date (27 Nov 2026).")
cols = ["Month", "Year", "Month #", "Headcount (month end)", "Hires", "Terminations", "Voluntary Terminations",
        "Monthly Turnover %", "Avg Headcount (12 mo)", "Terminations (12 mo)", "Turnover Rate R12 %",
        "Voluntary Turnover R12 %", "Promotions", "Promotion Count YTD"]
header(ws, 4, cols)
m = k.monthly
first = 5
for i, r in enumerate(m.itertuples(), start=first):
    d = pd.Timestamp(r.month_start)
    ws.cell(i, 1, d.to_pydatetime()).number_format = "mmm yyyy"
    ws.cell(i, 2, str(d.year))
    ws.cell(i, 3, d.month)
    ws.cell(i, 4, int(r.headcount))
    ws.cell(i, 5, int(r.hires))
    ws.cell(i, 6, int(r.terminations))
    ws.cell(i, 7, int(r.voluntary_terminations))
    ws.cell(i, 8, f"=IFERROR(F{i}/D{i},0)")
    if i - first >= 11:
        ws.cell(i, 9, f"=AVERAGE(D{i-11}:D{i})")
        ws.cell(i, 10, f"=SUM(F{i-11}:F{i})")
        ws.cell(i, 11, f"=IFERROR(J{i}/I{i},0)")
        ws.cell(i, 12, f"=IFERROR(SUM(G{i-11}:G{i})/I{i},0)")
    else:
        for c in (9, 10, 11, 12):
            ws.cell(i, c, "n/a")
    ws.cell(i, 13, int(r.promotions))
    ws.cell(i, 14, f"=SUMIFS($M${first}:M{i},$B${first}:B{i},B{i})")
    for c, fmt in zip(range(1, 15), ["mmm yyyy", None, "0", NUM, NUM, NUM, NUM, PCT, DEC1, NUM, PCT, PCT, NUM, NUM]):
        body(ws.cell(i, c), fmt)
last = first + len(m) - 1
ws.cell(last + 2, 1, "n/a: fewer than 12 months of history before this month.").font = Font(name=F, size=9, italic=True)
widths(ws, [11, 7, 8, 13, 9, 12, 12, 12, 13, 13, 13, 13, 11, 12])
ws.freeze_panes = "B5"
MT = "'Monthly Trend'"

# =============================================================== Turnover by filter
ws2 = wb.create_sheet("Turnover R12 by Filter")
title(ws2, "Turnover Rate, Rolling 12 Months (Dec 2025 – Nov 2026), by Filter",
      "Turnover Rate = Terminations in the 12 months ÷ average month-end headcount over the same 12 months. "
      "Tenure and age are measured at each month end (headcount) and at termination (terminations).")
row = 4
for col, df in k.r12.items():
    ws2.cell(row, 1, FILTER_LABEL[col]).font = Font(name=F, bold=True, size=11, color="1F3864")
    row += 1
    header(ws2, row, [FILTER_LABEL[col], "Avg Headcount (12 mo)", "Terminations", "Voluntary Terminations",
                      "Turnover Rate R12 %", "Voluntary Turnover R12 %"])
    s = row + 1
    for r in df.itertuples(index=False):
        row += 1
        label = str(r[0]).split(". ", 1)[-1] if col in ("tenure_group", "age_group") else r[0]
        ws2.cell(row, 1, label)
        ws2.cell(row, 2, float(r[1]))
        ws2.cell(row, 3, int(r[2]))
        ws2.cell(row, 4, int(r[3]))
        ws2.cell(row, 5, f"=IFERROR(C{row}/B{row},0)")
        ws2.cell(row, 6, f"=IFERROR(D{row}/B{row},0)")
        for c, fmt in zip(range(1, 7), [None, DEC1, NUM, NUM, PCT, PCT]):
            body(ws2.cell(row, c), fmt)
    row += 1
    ws2.cell(row, 1, "Total")
    ws2.cell(row, 2, f"=SUM(B{s}:B{row-1})")
    ws2.cell(row, 3, f"=SUM(C{s}:C{row-1})")
    ws2.cell(row, 4, f"=SUM(D{s}:D{row-1})")
    ws2.cell(row, 5, f"=IFERROR(C{row}/B{row},0)")
    ws2.cell(row, 6, f"=IFERROR(D{row}/B{row},0)")
    for c, fmt in zip(range(1, 7), [None, DEC1, NUM, NUM, PCT, PCT]):
        body(ws2.cell(row, c), fmt, bold=True)
        ws2.cell(row, c).fill = SUB_FILL
    row += 3
widths(ws2, [34, 14, 13, 13, 14, 14])

# =============================================================== Engagement
ws3 = wb.create_sheet("Engagement")
title(ws3, "Engagement Score (employee × year grain)",
      "Annual survey on 15 October, scored 1–5. Response rate = responses ÷ employees active on the survey date.")
header(ws3, 4, ["Survey Year", "Responses", "Employees Eligible", "Response Rate %", "Avg Engagement Score"])
r0 = 5
for i, r in enumerate(k.engagement_year.itertuples(index=False), start=r0):
    ws3.cell(i, 1, str(r.survey_year))
    ws3.cell(i, 2, int(r.responses))
    ws3.cell(i, 3, int(r.eligible_employees))
    ws3.cell(i, 4, f"=IFERROR(B{i}/C{i},0)")
    ws3.cell(i, 5, float(r.avg_engagement_score))
    for c, fmt in zip(range(1, 6), [None, NUM, NUM, PCT, "0.00"]):
        body(ws3.cell(i, c), fmt)
ENG_LAST = r0 + len(k.engagement_year) - 1
row = ENG_LAST + 3
for col, df in k.eng.items():
    ws3.cell(row, 1, FILTER_LABEL[col]).font = Font(name=F, bold=True, size=11, color="1F3864")
    row += 1
    header(ws3, row, [FILTER_LABEL[col], "2024", "2025", "2026", "Change 2025→2026", "Responses 2026"])
    for r in df.itertuples(index=False):
        row += 1
        label = str(r[0]).split(". ", 1)[-1] if col in ("tenure_group", "age_group") else r[0]
        ws3.cell(row, 1, label)
        for c, v in zip((2, 3, 4), r[1:4]):
            ws3.cell(row, c, None if pd.isna(v) else float(v))
        ws3.cell(row, 5, f'=IF(OR(C{row}="",D{row}=""),"",D{row}-C{row})')
        ws3.cell(row, 6, int(r[4]))
        for c, fmt in zip(range(1, 7), [None, "0.00", "0.00", "0.00", "+0.00;-0.00;0.00", NUM]):
            body(ws3.cell(row, c), fmt)
    row += 3
widths(ws3, [34, 11, 12, 12, 15, 13])

# =============================================================== Spanish speakers
ws4 = wb.create_sheet("Spanish Speakers")
title(ws4, "Spanish-Speaking Population, Location Coverage and Manager Coverage",
      "Active employees as of 27 Nov 2026. A Spanish speaker is anyone with Spanish in languages.csv "
      "(Native, Fluent or Conversational).")
sc, sm = k.spanish_company.iloc[0], k.spanish_managers.iloc[0]
items = [
    ("Spanish Speaking Population", "Active employees", int(sc.active_employees), None),
    (None, "Active employees who speak Spanish", int(sc.spanish_speakers), None),
    (None, "% of employees who speak Spanish", "=IFERROR(C6/C5,0)", PCT),
    ("Spanish Speaking Locations", "Managers with at least one active direct report", int(sm.managers_with_reports), None),
    (None, "Managers with at least 1 Spanish-speaking employee", int(sm.managers_with_spanish_speaker), None),
    (None, "% of managers with at least 1 Spanish-speaking employee", "=IFERROR(C9/C8,0)", PCT),
]
header(ws4, 4, ["KPI", "Measure", "Value"])
for i, (a, b, c, fmt) in enumerate(items, start=5):
    ws4.cell(i, 1, a)
    ws4.cell(i, 2, b)
    ws4.cell(i, 3, c)
    for cc in (1, 2, 3):
        body(ws4.cell(i, cc), fmt if cc == 3 else None, bold=(cc == 1))
# coverage by region
r = 13
ws4.cell(r - 1, 1, "Spanish Speaking Location Coverage, by Region").font = Font(name=F, bold=True, size=11, color="1F3864")
header(ws4, r, ["Region", "Active Employees", "Spanish Speakers", "% Spanish Speakers", "Branch Locations",
                "Locations with ≥1 Spanish Speaker", "% Locations Covered", "Locations Requiring a Spanish Speaker",
                "Requiring Locations Covered", "% Requiring Locations Covered"])
s = r + 1
for row_i, x in enumerate(k.spanish_region.itertuples(index=False), start=s):
    vals = [x.Region, int(x.active_employees), int(x.spanish_speakers), f"=IFERROR(C{row_i}/B{row_i},0)",
            int(x.locations), int(x.locations_with_spanish_speaker), f"=IFERROR(F{row_i}/E{row_i},0)",
            int(x.locations_requiring_spanish), int(x.requiring_locations_covered), f"=IFERROR(I{row_i}/H{row_i},0)"]
    for c, v in enumerate(vals, 1):
        ws4.cell(row_i, c, v)
        body(ws4.cell(row_i, c), PCT if c in (4, 7, 10) else (NUM if c > 1 else None))
e = s + len(k.spanish_region) - 1
t = e + 1
ws4.cell(t, 1, "Total (branches)")
for c in (2, 3, 5, 6, 8, 9):
    L = get_column_letter(c)
    ws4.cell(t, c, f"=SUM({L}{s}:{L}{e})")
for c, (n, d) in {4: ("C", "B"), 7: ("F", "E"), 10: ("I", "H")}.items():
    ws4.cell(t, c, f"=IFERROR({n}{t}/{d}{t},0)")
for c in range(1, 11):
    body(ws4.cell(t, c), PCT if c in (4, 7, 10) else (NUM if c > 1 else None), bold=True)
    ws4.cell(t, c).fill = SUB_FILL
SP_TOTAL = t
# managers by region
r = t + 3
ws4.cell(r - 1, 1, "Managers with at Least 1 Spanish-Speaking Employee, by Region").font = Font(name=F, bold=True, size=11, color="1F3864")
header(ws4, r, ["Manager's Region", "Managers with Reports", "With ≥1 Spanish Speaker", "% of Managers"])
for row_i, x in enumerate(k.spanish_manager_region.itertuples(index=False), start=r + 1):
    for c, v in enumerate([x.Region, int(x.managers_with_reports), int(x.managers_with_spanish_speaker),
                           f"=IFERROR(C{row_i}/B{row_i},0)"], 1):
        ws4.cell(row_i, c, v)
        body(ws4.cell(row_i, c), PCT if c == 4 else (NUM if c > 1 else None))
r = row_i + 3
ws4.cell(r - 1, 1, "Coverage Gaps: Locations That Require a Spanish Speaker but Have None").font = Font(name=F, bold=True, size=11, color="C00000")
header(ws4, r, ["Location ID", "Location", "State", "Area", "Region", "Active Employees"])
for row_i, x in enumerate(k.spanish_gaps.itertuples(index=False), start=r + 1):
    for c, v in enumerate([x.Location_ID, x.Location_Name, x.State, x.Area, x.Region, int(x.active_employees)], 1):
        ws4.cell(row_i, c, v)
        body(ws4.cell(row_i, c), NUM if c == 6 else None)
widths(ws4, [30, 46, 12, 14, 14, 16, 13, 16, 14, 14])

# =============================================================== Summary (first sheet)
wsS = wb.create_sheet("KPI Summary", 0)
title(wsS, "HRIS Pipeline: KPI Summary",
      "Fictitious data for a landscape-supply distributor (17,593 workers, 306 branches + corporate). "
      "As of 27 Nov 2026. R12 = rolling 12 months, Dec 2025 – Nov 2026.")
header(wsS, 4, ["KPI", "Value", "Definition"])
LR = last  # Nov 2026 row in Monthly Trend
summary = [
    ("Headcount (end of Nov 2026)", f"={MT}!D{LR}", NUM, "Active employees at month end (monthly grain)."),
    ("Average Headcount, R12", f"={MT}!I{LR}", DEC1, "SUM(12 month-end headcounts) ÷ 12."),
    ("Terminations, R12", f"={MT}!J{LR}", NUM, "Terminations from Dec 2025 through Nov 2026."),
    ("Turnover Rate, R12", f"={MT}!K{LR}", PCT, "(Turnover count ÷ 12-month average headcount) × 100."),
    ("Voluntary Turnover Rate, R12", f"={MT}!L{LR}", PCT, "Voluntary terminations ÷ 12-month average headcount."),
    ("Promotion Count, Nov 2026", f"={MT}!M{LR}", NUM, "Promotions effective in the month (monthly grain)."),
    ("Promotion Count YTD, 2026", f"={MT}!N{LR}", NUM, "Current year through current month; prior years are full years."),
    ("Promotion Count, full year 2025", f"=SUMIFS({MT}!M:M,{MT}!B:B,\"2025\")", NUM, "All promotions in 2025."),
    ("Engagement Score, 2026", f"=Engagement!E{ENG_LAST}", "0.00", "Average 1–5 score at the employee × year grain."),
    ("Survey Response Rate, 2026", f"=Engagement!D{ENG_LAST}", PCT, "Responses ÷ employees active on the survey date."),
    ("Spanish Speaking Population", "='Spanish Speakers'!C7", PCT, "% of active employees who speak Spanish."),
    ("Spanish Speaking Locations (managers)", "='Spanish Speakers'!C10", PCT,
     "% of managers with at least 1 Spanish-speaking employee (definition as specified)."),
    ("Spanish Speaking Location Coverage (count)", f"='Spanish Speakers'!F{SP_TOTAL}", NUM,
     "Branch locations with at least one active Spanish speaker."),
    ("Spanish Speaking Location Coverage (%)", f"='Spanish Speakers'!G{SP_TOTAL}", PCT, "…as a % of all branch locations."),
    ("Locations requiring a Spanish speaker that have one", f"='Spanish Speakers'!J{SP_TOTAL}", PCT,
     "Coverage where Location_Requires_Spanish_Speaker = Y; gaps listed on the Spanish Speakers tab."),
]
for i, (kpi, f, fmt, dfn) in enumerate(summary, start=5):
    wsS.cell(i, 1, kpi)
    wsS.cell(i, 2, f)
    wsS.cell(i, 3, dfn)
    body(wsS.cell(i, 1), bold=True)
    body(wsS.cell(i, 2), fmt)
    body(wsS.cell(i, 3))
    wsS.cell(i, 3).alignment = Alignment(wrap_text=True, vertical="top")
n = 5 + len(summary) + 1
wsS.cell(n, 1, "Filters available on every breakdown: Employee Gender, Race / Ethnicity, Job Profile, Tenure Group "
              "(Under 1, 1–2, 3–5, 6–10, 11–15, Over 15 years), Employee Age Group (18–25, 26–35, 36–50, 51–65, Over 65), "
              "plus Region.").font = Font(name=F, size=9, italic=True)
wsS.cell(n + 1, 1, "Turnover is shown as a percentage, which is the ×100 in the definition.").font = Font(name=F, size=9, italic=True)
widths(wsS, [46, 14, 80])

# =============================================================== Data dictionary
wsD = wb.create_sheet("Data Dictionary")
title(wsD, "Source Files (fictitious HRIS extracts)", "One row per employee or per event, as an HRIS such as Workday exports.")
DESC = {
    "workers.csv": "One row per worker (active and terminated): location, region, manager, age, tenure, demographics, pay.",
    "job_history.csv": "Hire, rehire and promotion events with job profile, location, grade and pay after the event.",
    "terminations.csv": "One row per termination: type, reason, regrettable, eligible for rehire, job, location, manager.",
    "engagement_survey.csv": "Annual engagement score (1–5) per responding employee; employee × year grain.",
    "locations.csv": "Branches and the corporate office: area, region, division, Spanish-speaker requirement.",
    "job_profiles.csv": "Job catalog: family, salaried/hourly, EEO-1, SOC code, workers' comp code, exempt, salary grade.",
    "supervisory_orgs.csv": "Manager positions (company, division, region, area, branch, department) and current incumbents.",
    "certifications.csv": "Employee certifications (CDL, forklift, OSHA, irrigation, pesticide …) with issue and expiry dates.",
    "languages.csv": "Languages each employee speaks, with proficiency.",
    "education.csv": "Highest education level and field of study per employee.",
}
header(wsD, 4, ["File", "Rows", "Description", "Columns"])
for i, (fname, dsc) in enumerate(DESC.items(), start=5):
    df = pd.read_csv(f"{k.D}/{fname}", nrows=1)
    rows = sum(1 for _ in open(f"{k.D}/{fname}")) - 1
    for c, v in enumerate([fname, rows, dsc, ", ".join(df.columns)], 1):
        wsD.cell(i, c, v)
        body(wsD.cell(i, c), NUM if c == 2 else None)
        wsD.cell(i, c).alignment = Alignment(wrap_text=True, vertical="top")
widths(wsD, [22, 9, 50, 90])

for w in wb.worksheets:
    w.sheet_view.showGridLines = False
wb.save(OUT)
print("saved", OUT)
