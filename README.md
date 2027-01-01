# MySQL index study

Live page: https://mysql-index-study-site.vercel.app

Does adding an index always make a query faster? This project tests it on 360,775 Nepal customs records.

Short answer: no. It depends on how many rows the query needs.

![Time with and without the index](results/selectivity.png)

## What came out

The query adds up the import and export value for one country.

- Senegal has only 34 rows, and the index was about 70 times faster.
- India has 16% of the rows, and the index was slower (86 ms) than reading the full table (59 ms).
- The change happens at around 10% of the table.
- MySQL picked the index for India anyway, so it does not always pick the fastest way.
- An index on (partner, value) solved it. The India query went down to 9 ms.

Some other things tested:

| Test | Without a useful index | With a useful index |
|---|---|---|
| Search by year and product code | 47.8 ms | 0.1 ms |
| Search by product code only | 51.9 ms with (fy, hs8) | 0.2 ms with (hs8, fy) |
| Product codes starting with 2710 | 55.2 ms with LEFT() | 1.6 ms with LIKE |

Indexes also have a cost. Adding 50,000 rows took 0.76 s with no index and 1.39 s with five.

All the numbers are in the `results` folder. The web page is in `site`.

## Run it

1. Download `nepal_fts_records.csv.gz` from https://doi.org/10.17632/89cjvbr8hx.1 and put it in `data`
2. Start MySQL. If it has a password, copy `.env.example` to `.env` and add it
3. Run:

```
pip install -r requirements.txt
python load.py
python experiments.py
python chart.py
```

`python -m pytest` runs the tests.

## Good to know

Times are the median of 15 runs on MySQL 8.0, on a small cloud machine with the full table in memory. They will be
different on another computer, and the 10% point can move too. Only one kind of query was tested.

Data: Bishal Khatiwada, Harmonised Nepal Customs Trade Records, 2026 (CC BY 4.0).
