# When does a MySQL index help?

Five small experiments on 360,775 real Nepal customs records. An index is usually added to make queries
faster, but it can also do nothing or make them slower.

![Time with and without the index](results/selectivity.png)

## Results

**1. An index helps when few rows match.** The query adds up the value for one country. For Senegal (34 rows) the
index was about 70 times faster. For the United States (5% of the table) it was 1.8 times faster. For China (12%)
and India (16%) it was **slower** than reading the whole table. The two lines cross at around 10%.
MySQL still chose the index for China and India, so its choice was not the fastest one here.

**2. Column order matters.** An index on `(fy, hs8)` works for a query on both columns, but not for one on `hs8` alone.

| Query | Index | Rows read | Time (ms) |
|---|---|---|---|
| fy and hs8 | none | 360,778 | 47.8 |
| fy and hs8 | (fy, hs8) | 2 | 0.1 |
| only hs8 | (fy, hs8) | 360,778 | 51.9 |
| only hs8 | (hs8, fy) | 18 | 0.2 |

**3. A covering index fixes the India problem.** With `(partner, value)` MySQL never needs the table itself.
The India query took 9.3 ms, against 81.9 ms with `(partner)` and 60.0 ms with no index.

**4. A function hides the column from the index.** `LEFT(hs8, 4) = '2710'` read all 360,778 rows (55.2 ms).
`hs8 LIKE '2710%'` gives the same answer from 1,116 rows (1.6 ms).

**5. Every index makes inserts slower.** For 50,000 new rows:

| Indexes | Time (s) | Slower | Size (MB) |
|---|---|---|---|
| 0 | 0.76 | | 4.5 |
| 1 | 0.83 | 9% | 7.0 |
| 3 | 1.15 | 51% | 10.1 |
| 5 | 1.39 | 82% | 13.1 |

## How to run

Download `nepal_fts_records.csv.gz` from https://doi.org/10.17632/89cjvbr8hx.1 (Khatiwada, 2026, CC BY 4.0) and put
it in `data`. Start MySQL, then:

    pip install -r requirements.txt
    python load.py
    python experiments.py
    python chart.py

If MySQL has a password, copy `.env.example` to `.env` and write it there. Tests: `python -m pytest`

## Method and limits

- Each time is the median of 15 runs in mixed order, after 2 warm-up runs. Inserts use 5 runs.
- "Rows read" is counted by MySQL, so it does not depend on the computer. The times do.
- Measured on MySQL 8.0 with default settings, on a 2-core cloud machine. The whole table was in memory. On a slow disk
  or with a bigger table, the crossing point would move.
- Only one simple type of query was tested, with one user at a time.
