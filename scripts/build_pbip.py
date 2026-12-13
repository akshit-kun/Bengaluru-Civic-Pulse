"""Writes the semantic model (TMDL) and report pages (PBIR) for the Power BI project."""
import json, os, shutil, sys
OUT = sys.argv[1]; ROOT = r"C:\Users\Dell\Desktop\Bengaluru-Civic-Pulse"
SM = f"{OUT}/Bengaluru Civic Pulse.SemanticModel/definition"; RP = f"{OUT}/Bengaluru Civic Pulse.Report/definition"
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(f"{SM}/tables"); os.makedirs(f"{RP}/pages")
def w(p, s): open(p, "w", encoding="utf-8").write(s)

# ---------- semantic model ----------
w(f"{SM}/model.tmdl", """model Model
\tculture: en-US
\tdefaultPowerBIDataSourceVersion: powerBI_V3
\tsourceQueryCulture: en-IN
\tvalueFilterBehavior: independent
\tdataAccessOptions
\t\tlegacyRedirects
\t\treturnErrorValuesAsNull

annotation __PBI_TimeIntelligenceEnabled = 0

annotation PBI_ProTooling = ["DevMode"]

ref table Grievances
ref table Remarks

ref cultureInfo en-US
""")
cols = [("complaint_id","string",None),("filed_at","dateTime","dd mmm yyyy hh:nn"),("category","string",None),
        ("sub_category","string",None),("zone","string",None),("ward","string",None),("channel","string",None),
        ("status","string",None),("rating","int64","0"),("staff_role","string",None),("filed_date","dateTime","dd mmm yyyy"),
        ("filed_month","dateTime","mmm yyyy"),("month_num","int64","0"),("month_name","string",None),("filed_year","int64","0"),
        ("ward_system","string",None),("status_group","string",None),("low_rating","int64","0"),("remark_type","string",None)]
G = "Grievances"
NICE = {"complaint_id":"Complaint ID","filed_at":"Filed At","category":"Category","sub_category":"Sub Category","zone":"Zone",
        "ward":"Ward","channel":"Channel","status":"Status","rating":"Rating","staff_role":"Staff Role","filed_date":"Date",
        "filed_month":"Month","month_num":"Month Number","month_name":"Calendar Month","filed_year":"Year",
        "ward_system":"Ward Layout","status_group":"Status Group","low_rating":"Low Rating Flag","remark_type":"Closing Note Type"}
ROAD = 'Grievances[Category] IN {"Road Maintenance(Engg)", "Road Infrastructure", "Storm Water Drain(SWD)"}'
measures = [
 ("Total Complaints", "COUNTROWS(Grievances)", "#,0"),
 ("Closed Complaints", 'CALCULATE([Total Complaints], Grievances[Status Group] = "Closed")', "#,0"),
 ("Open Complaints", 'CALCULATE([Total Complaints], Grievances[Status Group] = "Open")', "#,0"),
 ("Closure Rate", "DIVIDE([Closed Complaints], [Total Complaints])", "0.0%"),
 ("Rejection Rate", 'DIVIDE(CALCULATE([Total Complaints], Grievances[Status Group] = "Rejected / Not relevant"), [Total Complaints])', "0.0%"),
 ("Rated Closed Complaints", 'CALCULATE(COUNT(Grievances[Rating]), Grievances[Status Group] = "Closed")', "#,0"),
 ("Low Rating Rate", 'DIVIDE(CALCULATE([Total Complaints], Grievances[Status Group] = "Closed", Grievances[Low Rating Flag] = 1), [Rated Closed Complaints])', "0.0%"),
 ("Rating Coverage", "DIVIDE([Rated Closed Complaints], [Closed Complaints])", "0.0%"),
 ("Average Rating", 'CALCULATE(AVERAGE(Grievances[Rating]), Grievances[Status Group] = "Closed")', "0.00"),
 ("One-liner Closure Share", 'DIVIDE(CALCULATE([Total Complaints], Grievances[Status Group] = "Closed", Grievances[Closing Note Type] = "Generic (one-liner)"), [Closed Complaints])', "0.0%"),
 ("Low Rating Rate (100+ ratings)", "IF([Rated Closed Complaints] >= 100, [Low Rating Rate])", "0.0%"),
 ("Road and Drain Complaints", f"CALCULATE([Total Complaints], {ROAD})", "#,0"),
 ("Road and Drain per Year", "DIVIDE([Road and Drain Complaints], DISTINCTCOUNT(Grievances[Year]))", "#,0"),
]
t = f"table {G}\n\n"
for n, e, f in measures: t += f"\tmeasure '{n}' = {e}\n\t\tformatString: {f}\n\n"
for n, dt, f in cols:
    t += f"\tcolumn '{NICE[n]}'\n\t\tdataType: {dt}\n" + (f"\t\tformatString: {f}\n" if f else "") + "\t\tsummarizeBy: none\n\t\tsourceColumn: " + n + "\n"
    if n == "month_name": t += "\t\tsortByColumn: 'Month Number'\n"
    t += "\n"
types = '{{"filed_at", type datetime}, {"filed_date", type date}, {"filed_month", type date}, {"rating", Int64.Type}, {"low_rating", Int64.Type}, {"month_num", Int64.Type}, {"filed_year", Int64.Type}}'
t += f"""\tpartition {G} = m
\t\tmode: import
\t\tsource =
\t\t\t\tlet
\t\t\t\t    Source = Parquet.Document(File.Contents("{ROOT}\\data\\grievances_clean.parquet")),
\t\t\t\t    Typed = Table.TransformColumnTypes(Source, {types})
\t\t\t\tin
\t\t\t\t    Typed

"""
w(f"{SM}/tables/{G}.tmdl", t)
w(f"{SM}/tables/Remarks.tmdl", f"""table Remarks

\tcolumn 'Rating Band'
\t\tdataType: string
\t\tsummarizeBy: none
\t\tsourceColumn: rating_band

\tcolumn 'Closing Note'
\t\tdataType: string
\t\tsummarizeBy: none
\t\tsourceColumn: remark

\tcolumn Complaints
\t\tdataType: int64
\t\tformatString: #,0
\t\tsummarizeBy: sum
\t\tsourceColumn: complaints

\tpartition Remarks = m
\t\tmode: import
\t\tsource =
\t\t\t\tlet
\t\t\t\t    Source = Csv.Document(File.Contents("{ROOT}\\data\\closing_remarks_by_rating.csv"), [Delimiter = ",", Columns = 3, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
\t\t\t\t    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
\t\t\t\t    Typed = Table.TransformColumnTypes(Promoted, {{{{"rating_band", type text}}, {{"remark", type text}}, {{"complaints", Int64.Type}}}})
\t\t\t\tin
\t\t\t\t    Typed

""")

# ---------- report ----------
VS = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.4.0/schema.json"
lit = lambda v: {"expr": {"Literal": {"Value": v}}}
RNICE = {"rating_band":"Rating Band","remark":"Closing Note","complaints":"Complaints"}
def fld(name, table=G):
    name = NICE.get(name, RNICE.get(name, name)) if not any(name == m[0] for m in measures) else name
    kind = "Measure" if any(name == m[0] for m in measures) else "Column"
    return {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}
def proj(name, table=G):
    f = fld(name, table); n = list(f.values())[0]["Property"]
    return {"field": f, "queryRef": f"{table}.{n}", "nativeQueryRef": n}
def visual(page, vid, vtype, pos, buckets, title=None, sort=None, objects=None, table=G):
    x, y, wd, h = pos
    v = {"visualType": vtype, "query": {"queryState": {b: {"projections": [proj(f, table) for f in fs]} for b, fs in buckets.items()}},
         "drillFilterOtherVisuals": True}
    if sort: v["query"]["sortDefinition"] = {"sort": [{"field": fld(sort[0], table), "direction": sort[1]}], "isDefaultSort": True}
    if objects: v["objects"] = objects
    if title: v["visualContainerObjects"] = {"title": [{"properties": {"show": lit("true"), "text": lit(f"'{title}'")}}]}
    d = f"{RP}/pages/{page}/visuals/{vid}"; os.makedirs(d)
    w(f"{d}/visual.json", json.dumps({"$schema": VS, "name": vid, "position": {"x": x, "y": y, "z": 0, "height": h, "width": wd, "tabOrder": 0}, "visual": v}, indent=2))
def page(pid, name):
    os.makedirs(f"{RP}/pages/{pid}/visuals")
    w(f"{RP}/pages/{pid}/page.json", json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
       "name": pid, "displayName": name, "displayOption": "FitToPage", "height": 720, "width": 1280}, indent=2))
dropdown = {"data": [{"properties": {"mode": lit("'Dropdown'")}}]}
def cards(p, names, y=95):
    for i, n in enumerate(names): visual(p, f"{p}_card{i}", "card", (20 + i * 315, y, 295, 110), {"Values": [n]},
        objects={"labels": [{"properties": {"labelDisplayUnits": lit("1D")}}]})

p = "p1_overview"; page(p, "Overview")
visual(p, "p1_year", "slicer", (20, 15, 250, 70), {"Values": ["filed_year"]}, "Year", objects=dropdown)
visual(p, "p1_zone", "slicer", (285, 15, 250, 70), {"Values": ["zone"]}, "Zone", objects=dropdown)
cards(p, ["Total Complaints", "Closure Rate", "Rejection Rate", "Open Complaints"])
visual(p, "p1_trend", "lineChart", (20, 220, 760, 235), {"Category": ["filed_month"], "Y": ["Total Complaints"]}, "Complaints per month (Dec 2026 is a partial month)")
visual(p, "p1_channel", "clusteredBarChart", (795, 220, 465, 235), {"Category": ["channel"], "Y": ["Total Complaints"]}, "How citizens complain", sort=("Total Complaints", "Descending"))
visual(p, "p1_cat", "clusteredBarChart", (20, 470, 1240, 235), {"Category": ["category"], "Y": ["Total Complaints"]}, "Complaints by category", sort=("Total Complaints", "Descending"))

p = "p2_wards"; page(p, "Wards and Zones")
visual(p, "p2_wsys", "slicer", (20, 15, 300, 70), {"Values": ["ward_system"]}, "Ward layout", objects=dropdown)
visual(p, "p2_year", "slicer", (335, 15, 250, 70), {"Values": ["filed_year"]}, "Year", objects=dropdown)
visual(p, "p2_zone", "clusteredBarChart", (20, 95, 610, 300), {"Category": ["zone"], "Y": ["Total Complaints"]}, "Complaints by zone", sort=("Total Complaints", "Descending"))
visual(p, "p2_zrej", "clusteredBarChart", (650, 95, 610, 300), {"Category": ["zone"], "Y": ["Rejection Rate"]}, "Share rejected or marked not relevant, by zone", sort=("Rejection Rate", "Descending"))
visual(p, "p2_table", "tableEx", (20, 410, 1240, 295), {"Values": ["ward", "zone", "Total Complaints", "Closure Rate", "Rejection Rate", "Rated Closed Complaints", "Low Rating Rate (100+ ratings)"]}, "Ward scorecard", sort=("Total Complaints", "Descending"))

p = "p3_closed"; page(p, "Closed is not Fixed")
visual(p, "p3_year", "slicer", (20, 15, 250, 70), {"Values": ["filed_year"]}, "Year", objects=dropdown)
cards(p, ["Low Rating Rate", "Rating Coverage", "One-liner Closure Share", "Average Rating"])
visual(p, "p3_cat", "clusteredBarChart", (20, 220, 610, 280), {"Category": ["category"], "Y": ["Low Rating Rate (100+ ratings)"], "Tooltips": ["Rated Closed Complaints"]}, "Closed but rated 1-2 stars, by category (100+ ratings only)", sort=("Low Rating Rate (100+ ratings)", "Descending"))
visual(p, "p3_remark", "clusteredColumnChart", (650, 220, 610, 280), {"Category": ["remark_type"], "Y": ["Low Rating Rate"], "Tooltips": ["Rated Closed Complaints"]}, "Does a detailed closing note help?")
visual(p, "p3_words", "tableEx", (20, 515, 1240, 190), {"Values": ["rating_band", "remark", "complaints"]}, "Most common closing notes on rated complaints", sort=("complaints", "Descending"), table="Remarks")

p = "p4_monsoon"; page(p, "Monsoon Effect")
cards(p, ["Road and Drain Complaints"], y=15)
visual(p, "p4_month", "clusteredColumnChart", (335, 15, 925, 330), {"Category": ["month_name"], "Y": ["Road and Drain per Year"]}, "Road, pothole and drain complaints: average per calendar month")
visual(p, "p4_trend", "lineChart", (20, 360, 610, 345), {"Category": ["filed_month"], "Y": ["Road and Drain Complaints"]}, "Road and drain complaints per month (Dec 2026 partial)")
visual(p, "p4_sub", "clusteredBarChart", (650, 360, 610, 345), {"Category": ["sub_category"], "Y": ["Road and Drain Complaints"]}, "Top road and drain problems", sort=("Road and Drain Complaints", "Descending"))

order = ["p1_overview", "p2_wards", "p3_closed", "p4_monsoon"]
w(f"{RP}/pages/pages.json", json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
   "pageOrder": order, "activePageName": order[0]}, indent=2))
n = sum(len(os.listdir(f"{RP}/pages/{p}/visuals")) for p in order)
assert n == 26, n
print("visuals:", n)
