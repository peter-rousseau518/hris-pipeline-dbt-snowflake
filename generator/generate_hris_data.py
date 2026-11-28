"""
generate_hris_data.py

Generates 10 fictitious HRIS extract files (CSV) for the HRIS pipeline portfolio project.
Everything is synthetic: no names, no real employees, no real company data. IDs are random.

Files (one row per employee or per event, as an HRIS such as Workday would export):
  1. workers.csv             one row per worker (active and terminated), current/last state
  2. job_history.csv         hire, rehire, promotion and transfer events
  3. terminations.csv        one row per termination
  4. engagement_survey.csv   one row per employee per survey year (employee x year grain)
  5. locations.csv           branch locations: area, region, division, Spanish-speaker requirement
  6. job_profiles.csv        job catalog: family, EEO-1, SOC, workers' comp code, FLSA, grade
  7. supervisory_orgs.csv    manager positions: who manages which location/area/region
  8. certifications.csv      employee certifications (CDL, forklift, OSHA ...)
  9. languages.csv           languages each employee speaks
 10. education.csv           highest education level per employee

Simulation: a starting workforce on 2024-01-01, then month by month to the extract date:
seasonal staffing targets per branch, terminations (higher for short tenure and hourly yard
and driver roles), backfill hires, promotions along job ladders, manager replacements,
and an engagement survey every October. Deterministic: same seed, same files.

Usage: python generate_hris_data.py --out ../data --seed 518
"""
import argparse
import random
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
import pandas as pd

EXTRACT_DATE = date(2026, 11, 27)
SIM_START = date(2024, 1, 1)

# --------------------------------------------------------------------------- reference data
DIVISIONS = {
    "East": ["Northeast", "Mid-Atlantic", "Southeast"],
    "Central": ["Great Lakes", "Texas", "Florida"],
    "West": ["Mountain", "Pacific"],
}
REGION_STATES = {
    "Northeast": ["NY", "MA", "CT", "NJ", "PA"], "Mid-Atlantic": ["MD", "VA", "NC", "DE"],
    "Southeast": ["GA", "SC", "TN", "AL"], "Great Lakes": ["OH", "MI", "IL", "IN", "WI", "MN"],
    "Texas": ["TX", "OK", "LA"], "Florida": ["FL"], "Mountain": ["AZ", "CO", "UT", "NV", "NM"],
    "Pacific": ["CA", "OR", "WA"],
}
# share of Hispanic/Latino employees and chance a branch requires a Spanish speaker, by region
REGION_HISPANIC = {"Northeast": .07, "Mid-Atlantic": .08, "Southeast": .12, "Great Lakes": .06,
                   "Texas": .45, "Florida": .35, "Mountain": .30, "Pacific": .38}
REGION_SPANISH_REQ = {"Northeast": .25, "Mid-Atlantic": .30, "Southeast": .40, "Great Lakes": .20,
                      "Texas": .85, "Florida": .75, "Mountain": .65, "Pacific": .75}
REGION_BRANCHES = {"Northeast": 34, "Mid-Atlantic": 36, "Southeast": 40, "Great Lakes": 38,
                   "Texas": 44, "Florida": 40, "Mountain": 34, "Pacific": 40}

# job catalog: id, name, family, pay type, EEO-1, SOC, WC code, exempt, grade, pay range, branch weight
JOBS = [
    ("JP001", "Yard Associate", "Operations", "Hourly", "8 - Laborers and Helpers", "53-7062", "8018", "N", "H1", (15.5, 19.0), 6.5),
    ("JP002", "Warehouse Associate", "Operations", "Hourly", "8 - Laborers and Helpers", "53-7062", "8018", "N", "H1", (15.5, 19.5), 3.0),
    ("JP003", "Forklift Operator", "Operations", "Hourly", "7 - Operatives", "53-7051", "8018", "N", "H2", (17.5, 22.0), 1.6),
    ("JP004", "Delivery Driver", "Logistics", "Hourly", "7 - Operatives", "53-3033", "7219", "N", "H2", (17.0, 22.0), 1.5),
    ("JP005", "CDL Driver", "Logistics", "Hourly", "7 - Operatives", "53-3032", "7219", "N", "H4", (22.0, 30.0), 2.4),
    ("JP006", "Sales Associate", "Sales", "Hourly", "4 - Sales Workers", "41-2022", "8018", "N", "H2", (16.5, 21.5), 3.2),
    ("JP007", "Customer Service Representative", "Sales", "Hourly", "5 - Administrative Support Workers", "43-4051", "8810", "N", "H2", (17.0, 22.0), 1.0),
    ("JP008", "Inside Sales Representative", "Sales", "Hourly", "4 - Sales Workers", "41-4012", "8810", "N", "H3", (19.0, 25.0), 1.2),
    ("JP009", "Outside Sales Representative", "Sales", "Salaried", "4 - Sales Workers", "41-4012", "8742", "Y", "S3", (55000, 85000), 1.5),
    ("JP010", "Irrigation Specialist", "Product Specialists", "Hourly", "3 - Technicians", "41-4012", "8018", "N", "H3", (19.0, 26.0), 0.7),
    ("JP011", "Nursery Specialist", "Product Specialists", "Hourly", "3 - Technicians", "45-2092", "8018", "N", "H3", (18.0, 24.0), 0.7),
    ("JP012", "Inventory Specialist", "Operations", "Hourly", "5 - Administrative Support Workers", "43-5081", "8018", "N", "H3", (18.5, 24.0), 0.5),
    ("JP013", "Equipment Mechanic", "Operations", "Hourly", "6 - Craft Workers", "49-3042", "8380", "N", "H4", (23.0, 31.0), 0.25),
    ("JP014", "Assistant Branch Manager", "Branch Management", "Salaried", "1.2 - First/Mid-Level Officials and Managers", "41-1012", "8810", "Y", "S2", (50000, 65000), 0),
    ("JP015", "Branch Manager", "Branch Management", "Salaried", "1.2 - First/Mid-Level Officials and Managers", "11-1021", "8810", "Y", "S4", (68000, 95000), 0),
    ("JP016", "Area Manager", "Field Leadership", "Salaried", "1.2 - First/Mid-Level Officials and Managers", "11-1021", "8810", "Y", "S6", (98000, 130000), 0),
    ("JP017", "Regional Director", "Field Leadership", "Salaried", "1.1 - Executive/Senior-Level Officials and Managers", "11-1021", "8810", "Y", "S7", (135000, 170000), 0),
    ("JP018", "Division Vice President", "Field Leadership", "Salaried", "1.1 - Executive/Senior-Level Officials and Managers", "11-1011", "8810", "Y", "S8", (185000, 240000), 0),
    ("JP019", "Purchasing Agent", "Corporate", "Salaried", "2 - Professionals", "13-1023", "8810", "Y", "S3", (58000, 78000), 0),
    ("JP020", "Credit Analyst", "Corporate", "Salaried", "2 - Professionals", "13-2041", "8810", "Y", "S3", (56000, 76000), 0),
    ("JP021", "Accounts Receivable Specialist", "Corporate", "Hourly", "5 - Administrative Support Workers", "43-3031", "8810", "N", "H3", (20.0, 27.0), 0),
    ("JP022", "HR Business Partner", "Corporate", "Salaried", "2 - Professionals", "13-1071", "8810", "Y", "S4", (72000, 98000), 0),
    ("JP023", "Payroll Specialist", "Corporate", "Hourly", "5 - Administrative Support Workers", "43-3051", "8810", "N", "H3", (22.0, 29.0), 0),
    ("JP024", "Data Analyst", "Corporate", "Salaried", "2 - Professionals", "15-2051", "8810", "Y", "S4", (75000, 105000), 0),
    ("JP025", "Marketing Specialist", "Corporate", "Salaried", "2 - Professionals", "13-1161", "8810", "Y", "S3", (60000, 82000), 0),
    ("JP026", "Safety Coordinator", "Corporate", "Salaried", "2 - Professionals", "19-5011", "8810", "Y", "S3", (62000, 84000), 0),
    ("JP027", "Corporate Department Manager", "Corporate", "Salaried", "1.2 - First/Mid-Level Officials and Managers", "11-3012", "8810", "Y", "S6", (105000, 140000), 0),
]
JOB = {j[0]: j for j in JOBS}
CORPORATE_TEAM = {"JP019": 14, "JP020": 10, "JP021": 18, "JP022": 16, "JP023": 10, "JP024": 12,
                  "JP025": 10, "JP026": 8}
# promotion ladders: from -> to
LADDER = {"JP001": "JP003", "JP002": "JP003", "JP003": "JP012", "JP004": "JP005", "JP006": "JP008",
          "JP007": "JP008", "JP008": "JP009", "JP012": "JP014", "JP010": "JP014", "JP011": "JP014",
          "JP009": "JP014", "JP014": "JP015", "JP015": "JP016", "JP016": "JP017"}
# monthly termination base rate by job family
TERM_RATE = {"Operations": .029, "Logistics": .025, "Sales": .018, "Product Specialists": .014,
             "Branch Management": .009, "Field Leadership": .006, "Corporate": .010}
VOL_REASONS = ["Better Pay", "Career Advancement", "Schedule / Hours", "Relocation", "Personal Reasons",
               "Returned to School", "Commute", "Work Environment", "Retirement"]
INV_REASONS = ["Attendance", "Performance", "Policy Violation", "Job Abandonment", "Position Eliminated",
               "Failed Probation"]
RACES = ["White", "Black or African American", "Asian", "Two or More Races",
         "American Indian or Alaska Native", "Native Hawaiian or Other Pacific Islander", "Not Disclosed"]
RACE_W = [.70, .15, .04, .04, .01, .005, .055]
CERTS_BY_JOB = {
    "JP003": [("Forklift Operator Certification", .95)], "JP012": [("Forklift Operator Certification", .7)],
    "JP001": [("Forklift Operator Certification", .25), ("OSHA 10", .2)],
    "JP002": [("Forklift Operator Certification", .3), ("OSHA 10", .2)],
    "JP005": [("CDL Class A", .85), ("CDL Class B", .15), ("DOT Medical Card", .98), ("HAZMAT Endorsement", .2)],
    "JP004": [("Non-CDL Driver Qualification", .9), ("DOT Medical Card", .7)],
    "JP010": [("Certified Irrigation Technician", .6), ("Backflow Prevention Tester", .35)],
    "JP011": [("Pesticide Applicator License", .45), ("Certified Nursery Professional", .4)],
    "JP013": [("ASE Certification", .5), ("OSHA 10", .4)],
    "JP014": [("OSHA 30", .5), ("First Aid / CPR", .6)], "JP015": [("OSHA 30", .7), ("First Aid / CPR", .6)],
    "JP026": [("OSHA 30", 1.0), ("Certified Safety Professional", .5), ("First Aid / CPR", 1.0)],
    "JP009": [("Landscape Industry Certified", .3)], "JP008": [("Landscape Industry Certified", .15)],
}
EDU_LEVELS = ["Less than High School", "High School / GED", "Some College", "Associate Degree",
              "Bachelor's Degree", "Master's Degree"]
EDU_BY_FAMILY = {
    "Operations": [.10, .55, .22, .08, .05, 0], "Logistics": [.08, .60, .20, .08, .04, 0],
    "Sales": [.02, .35, .30, .13, .19, .01], "Product Specialists": [.02, .30, .28, .22, .17, .01],
    "Branch Management": [0, .25, .25, .17, .30, .03], "Field Leadership": [0, .05, .10, .10, .55, .20],
    "Corporate": [0, .05, .10, .12, .55, .18],
}
FIELDS = {"Associate Degree": ["Business", "Horticulture", "Agriculture", "General Studies", "Logistics"],
          "Bachelor's Degree": ["Business Administration", "Horticulture", "Marketing", "Finance",
                                "Supply Chain Management", "Human Resources", "Data Analytics", "Agronomy"],
          "Master's Degree": ["MBA", "Human Resources", "Data Science", "Supply Chain Management"]}


def month_iter(start, end):
    d = date(start.year, start.month, 1)
    while d <= end:
        yield d
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def month_end(d):
    nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return min(nxt - timedelta(days=1), EXTRACT_DATE)


def seasonal(month, family):
    """Landscape supply is seasonal: more yard, driver and counter staff in spring and summer."""
    if family not in ("Operations", "Logistics", "Sales"):
        return 1.0
    return {1: .90, 2: .92, 3: 1.02, 4: 1.12, 5: 1.15, 6: 1.14, 7: 1.10, 8: 1.05, 9: 1.0, 10: .97,
            11: .93, 12: .90}[month]


class Sim:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        random.seed(seed)
        self.next_id = 100000
        self.used_ids = set()
        self.emp = {}            # id -> dict
        self.active = set()
        self.events = []         # job history
        self.terms = []
        self.positions = {}      # position key -> {"job": , "loc": , "incumbent": }
        self.loc_pos = {}        # loc -> position key of branch manager
        self.build_locations()

    # ----------------------------------------------------------------- reference tables
    def build_locations(self):
        rows, n, a = [], 1, 1
        for div, regions in DIVISIONS.items():
            for reg in regions:
                n_br = REGION_BRANCHES[reg]
                areas = [f"AR{a + i:02d}" for i in range(3)]
                a += 3
                for i in range(n_br):
                    st = random.choice(REGION_STATES[reg])
                    rows.append(dict(Location_ID=f"L{n:04d}", Location_Name=f"Branch {n:04d}", State=st,
                                     Area=f"{reg} {['North', 'Central', 'South'][i % 3]}",
                                     Area_ID=areas[i % 3], Region=reg, Division=div,
                                     Location_Type="Branch",
                                     Location_Requires_Spanish_Speaker="Y" if self.rng.random() < REGION_SPANISH_REQ[reg] else "N",
                                     Branch_Size=self.rng.choice(["Small", "Medium", "Large"], p=[.35, .45, .2])))
                    n += 1
        rows.append(dict(Location_ID="L9000", Location_Name="Corporate Support Center", State="GA",
                         Area="Corporate", Area_ID="AR99", Region="Corporate", Division="Corporate",
                         Location_Type="Corporate", Location_Requires_Spanish_Speaker="N", Branch_Size="Large"))
        self.locations = pd.DataFrame(rows)
        self.loc = self.locations.set_index("Location_ID").to_dict("index")

    # ----------------------------------------------------------------- people
    def new_id(self):
        while True:
            self.next_id += int(self.rng.integers(1, 9))
            if self.next_id not in self.used_ids:
                self.used_ids.add(self.next_id)
                return f"E{self.next_id}"

    def pay(self, job_id, tenure_years=0.0):
        lo, hi = JOB[job_id][9]
        pos = min(1.0, self.rng.beta(2, 3) + tenure_years * 0.02)
        val = lo + (hi - lo) * pos
        if JOB[job_id][3] == "Hourly":
            return round(val, 2), round(val * 2080, 0)
        return round(val / 2080, 2), round(val / 500) * 500

    def new_person(self, job_id, loc_id, hire_date, original_hire=None):
        family = JOB[job_id][2]
        region = self.loc[loc_id]["Region"]
        hisp = REGION_HISPANIC.get(region, .15)
        if family in ("Corporate", "Field Leadership"):
            hisp *= .5
        if self.rng.random() < hisp:
            race = "Hispanic or Latino"
        else:
            race = self.rng.choice(RACES, p=RACE_W)
        female = {"Operations": .08, "Logistics": .05, "Sales": .30, "Product Specialists": .30,
                  "Branch Management": .18, "Field Leadership": .15, "Corporate": .58}[family]
        gender = self.rng.choice(["Male", "Female", "Not Disclosed"], p=[.99 - female, female, .01])
        lvl = {"Field Leadership": 44, "Branch Management": 38, "Corporate": 36}.get(family, 30)
        years_since_hire = (EXTRACT_DATE - hire_date).days / 365.25
        age_at_hire = float(np.clip(self.rng.normal(lvl, 9 if family != "Operations" else 10), 18.3,
                                    max(18.5, min(68, 72 - years_since_hire))))   # nobody over ~72 today
        birth = hire_date - timedelta(days=int(age_at_hire * 365.25))
        eid = self.new_id()
        p = dict(Employee_ID=eid, Location_ID=loc_id, Job_Profile_ID=job_id, Gender=gender,
                 Race_Ethnicity=race, Birth_Date=birth, Last_Date_of_Hire=hire_date,
                 Original_Date_of_Hire=original_hire or hire_date, Termination_Date=None,
                 Manager_ID=None, Grade=JOB[job_id][8])
        p["Hourly_Rate"], p["Annual_Base_Salary"] = self.pay(job_id)
        self.emp[eid] = p
        self.active.add(eid)
        return eid

    def hire(self, job_id, loc_id, hire_date):
        rehire = self.rng.random() < .06
        orig = hire_date - timedelta(days=int(self.rng.uniform(400, 3000))) if rehire else None
        eid = self.new_person(job_id, loc_id, hire_date, orig)
        self.events.append(dict(Employee_ID=eid, Effective_Date=hire_date,
                                Event_Type="Rehire" if rehire else "Hire", Job_Profile_ID=job_id,
                                Prior_Job_Profile_ID=None, Location_ID=loc_id,
                                Salary_Grade=JOB[job_id][8],
                                Annual_Base_Salary=self.emp[eid]["Annual_Base_Salary"],
                                Hourly_Rate=self.emp[eid]["Hourly_Rate"]))
        return eid

    def promote(self, eid, to_job, when, loc_id=None, reason="Promotion"):
        p = self.emp[eid]
        frm = p["Job_Profile_ID"]
        tenure = (when - p["Last_Date_of_Hire"]).days / 365.25
        hr, base = self.pay(to_job, tenure)
        base = max(base, round(p["Annual_Base_Salary"] * 1.06 / 500) * 500)
        hr = max(hr, round(p["Hourly_Rate"] * 1.06, 2))
        p.update(Job_Profile_ID=to_job, Grade=JOB[to_job][8], Hourly_Rate=hr, Annual_Base_Salary=base)
        if loc_id:
            p["Location_ID"] = loc_id
        self.events.append(dict(Employee_ID=eid, Effective_Date=when, Event_Type=reason,
                                Job_Profile_ID=to_job, Prior_Job_Profile_ID=frm, Location_ID=p["Location_ID"],
                                Salary_Grade=JOB[to_job][8], Annual_Base_Salary=base, Hourly_Rate=hr))

    def terminate(self, eid, when):
        p = self.emp[eid]
        p["Termination_Date"] = when
        p["Manager_ID"] = self.manager_of(eid)
        self.active.discard(eid)
        tenure = (when - p["Last_Date_of_Hire"]).days / 365.25
        age = (when - p["Birth_Date"]).days / 365.25
        if age >= 62 and self.rng.random() < .6:
            ttype, reason = "Voluntary", "Retirement"
        elif self.rng.random() < (.72 if tenure > .5 else .58):
            ttype, reason = "Voluntary", self.rng.choice(VOL_REASONS[:-1])
        else:
            ttype = "Involuntary"
            reason = "Failed Probation" if tenure < .25 and self.rng.random() < .5 else self.rng.choice(INV_REASONS[:-1])
        self.terms.append(dict(Employee_ID=eid, Termination_Date=when, Termination_Type=ttype,
                               Termination_Reason=reason,
                               Regrettable="Y" if ttype == "Voluntary" and self.rng.random() < .35 else "N",
                               Eligible_for_Rehire="N" if reason in ("Policy Violation", "Job Abandonment") else "Y",
                               Job_Profile_ID=p["Job_Profile_ID"], Location_ID=p["Location_ID"],
                               Manager_ID=p["Manager_ID"]))
        # if they held a manager position, open it
        for k, pos in self.positions.items():
            if pos["incumbent"] == eid:
                pos["incumbent"] = None

    # ----------------------------------------------------------------- org
    def manager_of(self, eid):
        p = self.emp[eid]
        job, loc = p["Job_Profile_ID"], p["Location_ID"]
        L = self.loc[loc]
        if self.positions.get("CEO", {}).get("incumbent") == eid:
            return None
        if job == "JP018":                       # division VPs and the CHRO report to the CEO
            key = "CEO"
        elif job == "JP017":
            key = f"VP_{L['Division']}"
        elif job == "JP016":
            key = f"RD_{L['Region']}"
        elif job == "JP015":
            key = f"AM_{L['Area_ID']}"
        elif loc == "L9000":
            key = "CORP_CHRO" if job == "JP027" else f"CORPMGR_{job}"
        else:
            key = f"BM_{loc}"
        pos = self.positions.get(key)
        return pos["incumbent"] if pos else None

    def setup_positions(self):
        for div in DIVISIONS:
            self.positions[f"VP_{div}"] = dict(job="JP018", loc="L9000", incumbent=None, scope=div)
        for reg in REGION_BRANCHES:
            self.positions[f"RD_{reg}"] = dict(job="JP017", loc=self.locations[self.locations.Region == reg].Location_ID.iloc[0],
                                               incumbent=None, scope=reg)
        for area_id, grp in self.locations[self.locations.Location_Type == "Branch"].groupby("Area_ID"):
            self.positions[f"AM_{area_id}"] = dict(job="JP016", loc=grp.Location_ID.iloc[0], incumbent=None, scope=area_id)
        for loc in self.locations[self.locations.Location_Type == "Branch"].Location_ID:
            self.positions[f"BM_{loc}"] = dict(job="JP015", loc=loc, incumbent=None, scope=loc)
        for j in CORPORATE_TEAM:
            self.positions[f"CORPMGR_{j}"] = dict(job="JP027", loc="L9000", incumbent=None, scope=j)
        self.positions["CORP_CHRO"] = dict(job="JP018", loc="L9000", incumbent=None, scope="Corporate")
        self.positions["CEO"] = dict(job="JP018", loc="L9000", incumbent=None, scope="Company")

    def targets(self, month):
        """Seasonal staffing target per (location, job)."""
        t = {}
        size_mult = {"Small": 0.7, "Medium": 1.0, "Large": 1.45}
        for loc, L in self.loc.items():
            if L["Location_Type"] == "Branch":
                m = size_mult[L["Branch_Size"]]
                for j in JOBS:
                    if j[10] > 0:
                        t[(loc, j[0])] = max(0, int(round(j[10] * m * seasonal(month, j[2]))))
                t[(loc, "JP014")] = 1 if L["Branch_Size"] != "Small" else 0
            else:
                for j, n in CORPORATE_TEAM.items():
                    t[(loc, j)] = n
        return t

    def tenure_start(self, family):
        """Hire date for the starting workforce (spread over the past ~25 years)."""
        yrs = self.rng.choice([.5, 1.5, 4, 8, 13, 19],
                              p={"Operations": [.30, .24, .24, .13, .06, .03],
                                 "Logistics": [.25, .22, .26, .15, .08, .04]}.get(family, [.14, .16, .27, .22, .12, .09]))
        yrs = max(0.05, yrs + self.rng.uniform(-.5, .5) * (1 if yrs < 1 else 2))
        return SIM_START - timedelta(days=int(yrs * 365.25))

    def initial_workforce(self):
        self.setup_positions()
        for key, pos in self.positions.items():
            fam = JOB[pos["job"]][2]
            h = self.tenure_start(fam)
            eid = self.new_person(pos["job"], pos["loc"], h)
            self.events.append(dict(Employee_ID=eid, Effective_Date=h, Event_Type="Hire", Job_Profile_ID=pos["job"],
                                    Prior_Job_Profile_ID=None, Location_ID=pos["loc"], Salary_Grade=JOB[pos["job"]][8],
                                    Annual_Base_Salary=self.emp[eid]["Annual_Base_Salary"],
                                    Hourly_Rate=self.emp[eid]["Hourly_Rate"]))
            pos["incumbent"] = eid
        for (loc, job), n in self.targets(1).items():
            for _ in range(n):
                h = self.tenure_start(JOB[job][2])
                eid = self.new_person(job, loc, h)
                self.events.append(dict(Employee_ID=eid, Effective_Date=h, Event_Type="Hire", Job_Profile_ID=job,
                                        Prior_Job_Profile_ID=None, Location_ID=loc, Salary_Grade=JOB[job][8],
                                        Annual_Base_Salary=self.emp[eid]["Annual_Base_Salary"],
                                        Hourly_Rate=self.emp[eid]["Hourly_Rate"]))

    def rand_day(self, m):
        last = month_end(m)
        return m + timedelta(days=int(self.rng.integers(0, (last - m).days + 1)))

    def run(self):
        self.initial_workforce()
        for m in month_iter(SIM_START, EXTRACT_DATE):
            # 1. terminations
            for eid in list(self.active):
                p = self.emp[eid]
                fam = JOB[p["Job_Profile_ID"]][2]
                tenure = (m - p["Last_Date_of_Hire"]).days / 365.25
                rate = TERM_RATE[fam] * (2.4 if tenure < .25 else 1.6 if tenure < 1 else 1.0 if tenure < 5 else .6)
                if m.month in (10, 11) and fam in ("Operations", "Logistics"):
                    rate *= 1.35                       # end of season
                if self.rng.random() < rate:
                    d = self.rand_day(m)
                    if d >= p["Last_Date_of_Hire"]:
                        self.terminate(eid, d)
            # 2. fill open manager positions: internal promotion (60%) or external hire
            holders = {q["incumbent"] for q in self.positions.values()}
            for key, pos in self.positions.items():
                if pos["incumbent"] is None:
                    d = self.rand_day(m)
                    feeder = [e for e in self.active
                              if LADDER.get(self.emp[e]["Job_Profile_ID"]) == pos["job"]
                              and (pos["job"] != "JP015" or self.emp[e]["Location_ID"] == pos["loc"]
                                   or self.loc[self.emp[e]["Location_ID"]]["Area_ID"] == self.loc[pos["loc"]]["Area_ID"])
                              and e not in holders]
                    if feeder and self.rng.random() < .6:
                        eid = feeder[int(self.rng.integers(len(feeder)))]
                        self.promote(eid, pos["job"], d, pos["loc"])
                    else:
                        eid = self.hire(pos["job"], pos["loc"], d)
                    pos["incumbent"] = eid
                    holders.add(eid)
            # 3. ladder promotions for tenured non-managers
            for eid in list(self.active):
                p = self.emp[eid]
                to = LADDER.get(p["Job_Profile_ID"])
                if not to or to in ("JP015", "JP016", "JP017"):
                    continue
                tenure = (m - p["Last_Date_of_Hire"]).days / 365.25
                if tenure > 1 and self.rng.random() < .0055:
                    self.promote(eid, to, self.rand_day(m))
            # 4. backfill hires to the seasonal target
            counts = defaultdict(int)
            manager_ids = {q["incumbent"] for q in self.positions.values()}
            for eid in self.active:
                if eid not in manager_ids:
                    counts[(self.emp[eid]["Location_ID"], self.emp[eid]["Job_Profile_ID"])] += 1
            for key, n in self.targets(m.month).items():
                for _ in range(max(0, n - counts[key])):
                    self.hire(key[1], key[0], self.rand_day(m))

        for eid in self.active:
            self.emp[eid]["Manager_ID"] = self.manager_of(eid)

    # ----------------------------------------------------------------- outputs
    def workers(self):
        rows = []
        for e in self.emp.values():
            asof = e["Termination_Date"] or EXTRACT_DATE
            j = JOB[e["Job_Profile_ID"]]
            L = self.loc[e["Location_ID"]]
            rows.append(dict(
                Employee_ID=e["Employee_ID"], Worker_Status="Terminated" if e["Termination_Date"] else "Active",
                Location_ID=e["Location_ID"], Region=L["Region"], Manager_ID=e["Manager_ID"] or "",
                Employee_Age=int((asof - e["Birth_Date"]).days // 365.25),
                Employee_Tenure=round((asof - e["Last_Date_of_Hire"]).days / 365.25, 1),
                Race_Ethnicity=e["Race_Ethnicity"], Gender=e["Gender"], Salary_Hourly=j[3],
                Last_Date_of_Hire=e["Last_Date_of_Hire"], Original_Date_of_Hire=e["Original_Date_of_Hire"],
                Termination_Date=e["Termination_Date"] or "", Job_Profile_ID=j[0],
                Business_Title=f"{j[1]}" + ("" if L["Location_Type"] == "Corporate" else f" - {L['Location_Name']}"
                                            if j[2] in ("Branch Management",) else ""),
                Salary_Grade=e["Grade"], Annual_Base_Salary=int(e["Annual_Base_Salary"]),
                Hourly_Rate=e["Hourly_Rate"]))
        return pd.DataFrame(rows).sort_values("Employee_ID")

    def engagement(self):
        rows = []
        later_vol = {t["Employee_ID"]: t for t in self.terms if t["Termination_Type"] == "Voluntary"}
        for yr in (2024, 2025, 2026):
            sdate = date(yr, 10, 15)
            for e in self.emp.values():
                if e["Last_Date_of_Hire"] <= sdate and (e["Termination_Date"] is None or e["Termination_Date"] > sdate):
                    if self.rng.random() > .82:
                        continue                      # did not respond
                    s = self.rng.normal(3.75, .62)
                    t = later_vol.get(e["Employee_ID"])
                    if t and 0 < (t["Termination_Date"] - sdate).days < 210:
                        s -= .55                      # disengagement before leaving
                    if JOB[e["Job_Profile_ID"]][2] in ("Branch Management", "Field Leadership"):
                        s += .2
                    rows.append(dict(Employee_ID=e["Employee_ID"], Survey_Year=yr, Survey_Date=sdate,
                                     Engagement_Score=round(float(np.clip(s, 1, 5)), 1)))
        return pd.DataFrame(rows)

    def certifications(self):
        rows = []
        for e in self.emp.values():
            for cert, p in CERTS_BY_JOB.get(e["Job_Profile_ID"], []) + [("First Aid / CPR", .08)]:
                if self.rng.random() < p:
                    issued = e["Last_Date_of_Hire"] + timedelta(days=int(self.rng.integers(0, 200)))
                    issued = min(issued, EXTRACT_DATE)
                    life = {"CDL Class A": 4, "CDL Class B": 4, "DOT Medical Card": 2, "OSHA 10": None,
                            "OSHA 30": None}.get(cert, 3)
                    rows.append(dict(Employee_ID=e["Employee_ID"], Certification=cert, Issue_Date=issued,
                                     Expiration_Date=issued + timedelta(days=365 * life) if life else ""))
        return pd.DataFrame(rows).drop_duplicates(["Employee_ID", "Certification"])

    def languages(self):
        rows = []
        for e in self.emp.values():
            rows.append(dict(Employee_ID=e["Employee_ID"], Language="English",
                             Proficiency="Native" if self.rng.random() < .8 else "Fluent"))
            hisp = e["Race_Ethnicity"] == "Hispanic or Latino"
            if self.rng.random() < (.80 if hisp else .03):
                rows.append(dict(Employee_ID=e["Employee_ID"], Language="Spanish",
                                 Proficiency=self.rng.choice(["Native", "Fluent", "Conversational"],
                                                             p=[.6, .25, .15] if hisp else [.05, .35, .6])))
            if self.rng.random() < .025:
                rows.append(dict(Employee_ID=e["Employee_ID"],
                                 Language=self.rng.choice(["Portuguese", "Vietnamese", "Haitian Creole", "French",
                                                           "Mandarin", "Polish"]),
                                 Proficiency=self.rng.choice(["Native", "Fluent", "Conversational"])))
        return pd.DataFrame(rows)

    def education(self):
        rows = []
        for e in self.emp.values():
            fam = JOB[e["Job_Profile_ID"]][2]
            lvl = self.rng.choice(EDU_LEVELS, p=EDU_BY_FAMILY[fam])
            rows.append(dict(Employee_ID=e["Employee_ID"], Highest_Education=lvl,
                             Field_of_Study=self.rng.choice(FIELDS[lvl]) if lvl in FIELDS else ""))
        return pd.DataFrame(rows)

    def supervisory_orgs(self):
        rows = []
        for key, pos in self.positions.items():
            kind = key.split("_")[0]
            rows.append(dict(Supervisory_Org_ID=f"SO_{key}", Manager_Position=key, Manager_ID=pos["incumbent"] or "",
                             Manager_Job_Profile_ID=pos["job"], Org_Level={"CEO": "Company", "VP": "Division",
                                                                            "RD": "Region", "AM": "Area",
                                                                            "BM": "Branch", "CORPMGR": "Department",
                                                                            "CORP": "Corporate"}[kind],
                             Location_ID=pos["loc"], Scope=pos.get("scope", "")))
        return pd.DataFrame(rows)

    def job_profiles(self):
        return pd.DataFrame([dict(Job_Profile_ID=j[0], Job_Profile_Name=j[1], Job_Family=j[2], Salary_Hourly=j[3],
                                  EEO1_Category=j[4], Standard_Occupational_Code=j[5],
                                  Workers_Compensation_Code=j[6], Exempt=j[7], Salary_Grade=j[8]) for j in JOBS])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="source_system/reports")
    ap.add_argument("--seed", type=int, default=518)
    a = ap.parse_args()
    s = Sim(a.seed)
    s.run()
    files = {
        "workers.csv": s.workers(),
        "job_history.csv": pd.DataFrame(s.events).sort_values(["Employee_ID", "Effective_Date"]),
        "terminations.csv": pd.DataFrame(s.terms).sort_values(["Termination_Date", "Employee_ID"]),
        "engagement_survey.csv": s.engagement(),
        "locations.csv": s.locations,
        "job_profiles.csv": s.job_profiles(),
        "supervisory_orgs.csv": s.supervisory_orgs(),
        "certifications.csv": s.certifications(),
        "languages.csv": s.languages(),
        "education.csv": s.education(),
    }
    for name, df in files.items():
        df.to_csv(f"{a.out}/{name}", index=False)
        print(f"{name:24s} {len(df):>7,} rows")


if __name__ == "__main__":
    main()
