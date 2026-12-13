<div align="center">

# 🏙️ Bengaluru Civic Pulse
### Is "Closed" really fixed?

**An analysis of 13.15 lakh (1.3 million) citizen complaints filed with Bengaluru's city corporation, 2020–2026**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB_SQL-FFF000?logo=duckdb&logoColor=black)
![Power BI](https://img.shields.io/badge/Power_BI-F2C811?logo=powerbi&logoColor=black)
![Rows](https://img.shields.io/badge/rows-13.15_lakh-2ea44f)
![Data licence](https://img.shields.io/badge/data-ODbL--1.0-blue)

</div>

---

## 📌 The question

Bengaluru's municipal corporation (BBMP) runs **Sahaaya**, a portal where citizens report potholes, garbage, broken streetlights and blocked drains. Nearly every complaint ends up marked **"Closed"**.

But closed by whom, and fixed for whom? When a complaint is closed, the citizen can rate the outcome from 1 to 5 stars, and staff write a closing note. This project uses those two signals to test whether **"Closed" means the citizen got what they needed.**

## 💡 Key findings

| | Finding |
|:-:|---|
| ⭐ | **38.6% of rated "Closed" complaints got only 1 or 2 stars.** More than one in three citizens who rated a closed complaint were unhappy with it. |
| 📝 | **The closing note tells you nothing.** The same one-word notes ("attended", "resolved", "cleared") top the list for both 1–2 star *and* 4–5 star complaints. "Attended" alone closes 3,234 low-rated and 5,923 high-rated complaints. |
| ⏳ | **Some complaints are closed with only a promise.** Notes such as *"action will be taken"* and *"action initiated"* appear **592 times** among the most common notes on rated, closed complaints. The complaint is closed before the work is done. |
| ⚠️ | **Caveat:** only about **3%** of closed complaints are rated at all (40,794 of 12,28,233). Unhappy citizens may be more likely to leave a rating, so the 38.6% describes *citizens who rated*, not every complaint. |

## 📊 The dashboard

A four-page Power BI report built on a two-table import model with 13 DAX measures.

| Page | What it answers |
|---|---|
| **Overview** | How many complaints, which channels citizens use to file them, what they are about, and how volume moved month by month. Filter by year and zone. |
| **Wards and Zones** | Which zones get the most complaints and which reject the most. A ward scorecard ranks every ward by volume, closure rate, rejection rate and low-rating rate. |
| **Closed is not Fixed** | The core question. Low-rating rate, rating coverage, the share of closures with a one-line note, low ratings by category, and the most common closing notes side by side for unhappy and happy citizens. |
| **Monsoon Effect** | Do road, pothole and storm-drain complaints rise with the rains? Average complaints per calendar month, the monthly trend, and the top road and drain problems. |

**Small-sample guard:** low-rating rates are only shown where a category or ward has 100+ ratings, so a ward with three angry ratings can't top the chart.

## 🔧 How it's built

```mermaid
flowchart LR
    A["Raw Sahaaya data<br/>13,16,505 rows"] --> B["clean_grievances.py<br/>(DuckDB SQL)"]
    B --> C["grievances_clean.parquet"]
    B --> D["closing_remarks_by_rating.csv"]
    C --> E["Power BI semantic model<br/>(TMDL, 13 measures)"]
    D --> E
    E --> F["4-page report<br/>(PBIR)"]
```

The Power BI project is saved in the **PBIP** text format, so the model (`.tmdl`) and every visual (`visual.json`) are readable, diffable files rather than one opaque `.pbix`.

## 🧹 Data cleaning

Every fix is in [`scripts/clean_grievances.py`](scripts/clean_grievances.py), and the script stops with an error if a check fails.

| Problem found | Fix |
|---|---|
| 972 rows dated 1900 or 2048 | Dropped. Sahaaya 2.0 started on 8 Feb 2020. |
| 9 different status values | Grouped into Closed, Open, Rejected / Not relevant, and Long-term fix. |
| 489 ward names, though Bengaluru had 198 wards | A new ward layout takes over from Aug 2026. Each row is tagged with its ward layout so ward charts compare like with like. |
| Messy categories (double spaces) | Spaces trimmed and collapsed. |
| Free-text closing notes ("Attended", "resloved sir", "c", "Action will be taken") | Each note tagged **Blank**, **Action promised**, **Generic** (3 words or fewer, or a stock phrase) or **Detailed**. Kannada text is kept rather than stripped. |
| Staff names in the data ("Ramesh/AE") | Only the role is kept, so **no staff member is named**. |

**Self-checks the script runs:** only bad-date rows are dropped, complaint IDs are unique, fewer than 100 statuses are unmapped, the old layout has exactly 198 wards, and the closing-note classifier is tested against known examples (including Kannada) before the full run.

<details>
<summary><b>📐 All 13 DAX measures</b></summary>

| Measure | Meaning |
|---|---|
| Total Complaints | Row count |
| Closed Complaints / Open Complaints | Complaints in each status group |
| Closure Rate | Closed ÷ total |
| Rejection Rate | Rejected or "not relevant" ÷ total |
| Rated Closed Complaints | Closed complaints with a star rating |
| Low Rating Rate | Rated 1–2 stars ÷ rated closed complaints |
| Low Rating Rate (100+ ratings) | Same, blank when fewer than 100 ratings |
| Rating Coverage | Rated closed ÷ all closed |
| Average Rating | Mean stars on closed complaints |
| One-liner Closure Share | Closures with a generic one-line note ÷ all closures |
| Road and Drain Complaints | Road maintenance, road infrastructure and storm-water drain complaints |
| Road and Drain per Year | The above ÷ number of years, for monthly seasonality |

</details>

## 📁 Repository

```
├── data/
│   ├── grievances_clean.parquet          # cleaned table the dashboard loads (13.15 lakh rows)
│   └── closing_remarks_by_rating.csv     # top 25 closing notes, low vs high ratings
├── scripts/
│   ├── clean_grievances.py               # cleaning pipeline with self-checks
│   └── build_pbip.py                     # generates the Power BI model and pages as code
├── Bengaluru Civic Pulse.pbip            # open this in Power BI Desktop
├── Bengaluru Civic Pulse.SemanticModel/  # data model (TMDL)
└── Bengaluru Civic Pulse.Report/         # report pages and visuals (PBIR)
```

## ▶️ Run it yourself

1. **Open the dashboard:** open `Bengaluru Civic Pulse.pbip` in Power BI Desktop. The data paths in `Bengaluru Civic Pulse.SemanticModel/definition/tables/*.tmdl` point to `C:\Users\Dell\Desktop\Bengaluru-Civic-Pulse\data`. Change them to where you cloned the repo, then refresh.
2. **Rebuild the clean data (optional):** download the raw parquet from [Vonter/bbmp-citizen-grievances](https://github.com/Vonter/bbmp-citizen-grievances), then:
   ```bash
   pip install duckdb
   python scripts/clean_grievances.py <raw.parquet> data/
   ```

> `build_pbip.py` deletes and recreates the folder you give it. Point it at an empty output folder, never the repo itself.

## 📚 Data and credits

- **Source:** BBMP Sahaaya 2.0 citizen grievances, compiled by Vivek Matthew in [Vonter/bbmp-citizen-grievances](https://github.com/Vonter/bbmp-citizen-grievances) from the Bengaluru Smart City Limited website. Also on [data.opencity.in](https://data.opencity.in).
- **Licence:** the source data is released under the [Open Database License (ODbL-1.0)](https://opendatacommons.org/licenses/odbl/1-0/). The cleaned data in `data/` is a derived database and is shared under the same licence.
- **Coverage:** 8 Feb 2020 to 6 Dec 2026. December 2026 is a partial month.
