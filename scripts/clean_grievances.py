"""Clean BBMP Sahaaya grievances for the Power BI dashboard.
Usage: python clean_grievances.py <raw.parquet> <out_dir>
Source: github.com/Vonter/bbmp-citizen-grievances (compiled from BBMP's Sahaaya portal)."""
import sys, duckdb

raw, out = sys.argv[1], sys.argv[2]
con = duckdb.connect()
con.sql(f"create view raw as select * from read_parquet('{raw}')")

# Closing-note classifier. A whitelist missed typos ('resloved'), filler ('clear sir') and junk ('c'),
# so any note of 3 words or fewer counts as a one-liner, plus a few longer stock phrases.
con.sql(r"""
-- Letters in any script, so Kannada notes survive (\p{M} keeps Kannada vowel signs attached to their words).
create macro clean_note(s) as trim(regexp_replace(lower(regexp_replace(coalesce(s, ''), '[^\p{L}\p{M} ]', ' ', 'g')), '\s+', ' ', 'g'));
create macro note_type(s) as case
  when clean_note(s) = '' then 'Blank'
  -- Closed while staff only promise to act: 'action will be taken', 'action initiated'.
  when regexp_matches(clean_note(s), 'action (will be|initiated|is being)|will be (attended|cleared|done|resolved|taken)') then 'Action promised'
  when len(string_split(clean_note(s), ' ')) <= 3
    or clean_note(s) in ('the complaint has been resolved', 'complaint has been resolved', 'complaint attended and cleared',
                         'the complaint has been attended', 'complaint has been attended') then 'Generic (one-liner)'
  else 'Detailed' end;
""")
for note, want in [(None, 'Blank'), ('.', 'Blank'), ('Attended.', 'Generic (one-liner)'), ('resloved sir', 'Generic (one-liner)'),
                   ('c', 'Generic (one-liner)'), ('The complaint has been resolved', 'Generic (one-liner)'),
                   ('ಕಸ ತೆರವುಗೊಳಿಸಲಾಗಿದೆ', 'Generic (one-liner)'),  # Kannada, 2 words: must not become Blank or split apart
                   ('Action will be taken', 'Action promised'), ('action initiated', 'Action promised'),
                   ('Pothole filled with cold mix on 5th cross', 'Detailed')]:
    got = con.execute("select note_type(?)", [note]).fetchone()[0]
    assert got == want, (note, got, want)

con.sql(f"""
create table clean as
with base as (
  select
    trim("Complaint ID")                                   as complaint_id,
    cast("Grievance Date" as timestamp)                    as filed_at,  -- microseconds; Power BI misreads nanosecond timestamps
    -- spaces collapsed: 'Storm  Water Drain(SWD)' -> 'Storm Water Drain(SWD)'
    regexp_replace(trim(coalesce(Category,'Unknown')), '\\s+', ' ', 'g')       as category,
    regexp_replace(trim(coalesce("Sub Category",'Unknown')), '\\s+', ' ', 'g') as sub_category,
    coalesce(trim("Zone Name"), 'Unknown')                 as zone,
    coalesce(trim("Ward Name"), 'Unknown')                 as ward,
    coalesce(trim("Grievance Mode"), 'Unknown')            as channel,
    coalesce("Grievance Status", 'Unknown')                as status,
    Rating                                                 as rating,
    -- Field holds 'Name/Role' (e.g. 'Ramesh/AE'); keep only the role so no staff are named.
    coalesce(nullif(upper(trim(split_part("Staff Designation", '/', -1))), ''), 'UNKNOWN') as staff_role,
    note_type("Staff Remarks")                             as remark_type
  from raw
)
select *,
  cast(filed_at as date) as filed_date,
  cast(date_trunc('month', filed_at) as date) as filed_month,
  month(filed_at) as month_num,
  strftime(filed_at, '%b') as month_name,
  year(filed_at) as filed_year,
  -- The 198-ward names hold until mid-2026; a new ward layout takes over from Aug 2026.
  case when ward in (select distinct trim("Ward Name") from raw where "Grievance Date" between '2020-02-08' and '2023-12-31')
       then 'BBMP 198 wards' else 'New ward layout (Aug 2026+)' end as ward_system,
  case
    when status in ('Closed','Resolved')                       then 'Closed'
    when status in ('Registered','In Progress','ReOpen')       then 'Open'
    when status in ('Rejected','Non Relevant')                 then 'Rejected / Not relevant'
    when status = 'Long Term Solution'                         then 'Long-term fix'
    else 'Unknown' end                                         as status_group,
  case when rating is null then null when rating <= 2 then 1 else 0 end as low_rating
from base
-- Sahaaya 2.0 data starts 8 Feb 2020; dates in 1900 or 2048 are entry errors.
where filed_at >= '2020-02-08' and filed_at <= current_date + 1
""")

n_raw = con.sql("select count(*) from raw").fetchall()[0][0]
n = con.sql("select count(*) from clean").fetchall()[0][0]
dropped = n_raw - n
assert 0 < dropped < 2000, dropped                      # only the bad-date rows go
assert con.sql("select count(*) - count(distinct complaint_id) from clean").fetchall()[0][0] == 0
assert con.sql("select count(*) from clean where status_group='Unknown'").fetchall()[0][0] < 100
assert con.sql("select count(distinct ward) from clean where ward_system='BBMP 198 wards'").fetchall()[0][0] in (198, 199)  # 199 = 198 + 'Unknown'

con.sql(f"copy clean to '{out}/grievances_clean.parquet' (format parquet, compression zstd)")

# Most common closing remarks on rated, closed complaints: low vs high ratings.
con.sql(f"""
copy (
  with r as (
    select clean_note("Staff Remarks") as remark,
           case when Rating <= 2 then 'Low (1-2 stars)' else 'High (4-5 stars)' end as rating_band
    from raw where "Grievance Status" in ('Closed','Resolved') and Rating is not null and Rating <> 3
  )
  select rating_band, remark, count(*) as complaints from r where remark <> ''
  group by rating_band, remark qualify row_number() over (partition by rating_band order by count(*) desc) <= 25
  order by rating_band, complaints desc
) to '{out}/closing_remarks_by_rating.csv' (header)
""")
print(f"raw rows {n_raw:,} | kept {n:,} | dropped bad dates {dropped:,}")
