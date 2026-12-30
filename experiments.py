# Five small experiments about MySQL indexes. Results are saved in results/.
#
# Time depends on the computer, so each query runs many times in mixed order and the
# median is used. "rows_read" is counted by MySQL itself and does not depend on speed.
import os
import random
import statistics
import time

import pandas as pd

from db import HERE, connect, insert, make_table
from load import read_rows

RUNS = 15
OUT = os.path.join(HERE, "results")


def set_indexes(conn, indexes, table="trade"):
    """Remove all indexes except the primary key, then add the given ones."""
    cur = conn.cursor()
    cur.execute(f"SHOW INDEX FROM {table}")
    for name in {r[2] for r in cur.fetchall()} - {"PRIMARY"}:
        cur.execute(f"DROP INDEX {name} ON {table}")
    for name, columns in indexes.items():
        cur.execute(f"CREATE INDEX {name} ON {table} ({columns})")
    cur.execute(f"ANALYZE TABLE {table}")
    cur.fetchall()


def rows_read(conn, sql, args=None):
    """How many rows (or index entries) MySQL touched to answer the query."""
    cur = conn.cursor()
    cur.execute("FLUSH STATUS")
    cur.execute(sql, args)
    cur.fetchall()
    cur.execute("SHOW SESSION STATUS LIKE 'Handler_read%'")
    return sum(int(v) for _, v in cur.fetchall())


def plan(conn, sql, args=None):
    """Which index does MySQL choose, and does it need the table too?"""
    cur = conn.cursor()
    cur.execute("EXPLAIN " + sql, args)
    row = dict(zip([c[0] for c in cur.description], cur.fetchone()))
    return row["key"] or "none (full scan)", "Using index" in (row["Extra"] or "").split("; ")


def measure(conn, queries, runs=RUNS):
    """queries = {label: (sql, args)}. Returns {label: median milliseconds}."""
    cur = conn.cursor()
    times = {k: [] for k in queries}
    for i in range(runs + 2):
        order = list(queries)
        random.shuffle(order)
        for label in order:
            sql, args = queries[label]
            start = time.perf_counter()
            cur.execute(sql, args)
            cur.fetchall()
            if i >= 2:                     # the first two rounds only warm up the cache
                times[label].append((time.perf_counter() - start) * 1000)
    return {k: statistics.median(v) for k, v in times.items()}


def selectivity(conn):
    """1. The same index, for countries with few rows and with many rows."""
    set_indexes(conn, {"idx_partner": "partner"})
    cur = conn.cursor()
    cur.execute("SELECT partner, COUNT(*) FROM trade GROUP BY partner ORDER BY COUNT(*)")
    counts = cur.fetchall()
    total = sum(n for _, n in counts)
    rows, seen = [], set()
    for target in (0.0001, 0.001, 0.005, 0.01, 0.02, 0.035, 0.05, 0.12, 0.16):
        partner, n = min(counts, key=lambda c: abs(c[1] / total - target))
        if partner in seen:
            continue
        seen.add(partner)
        sql = "SELECT SUM(value) FROM trade {} WHERE partner = %s"
        ms = measure(conn, {"index": (sql.format("FORCE INDEX (idx_partner)"), (partner,)),
                            "scan": (sql.format("IGNORE INDEX (idx_partner)"), (partner,))})
        rows.append([partner, n, 100 * n / total, ms["index"], ms["scan"], ms["scan"] / ms["index"],
                     plan(conn, sql.format(""), (partner,))[0]])
    return pd.DataFrame(rows, columns=["partner", "rows", "pct_of_table", "index_ms", "scan_ms",
                                       "times_faster", "mysql_chooses"])


def compare(conn, cases):
    """cases = [(label, indexes, sql, args)]"""
    rows = []
    for label, indexes, sql, args in cases:
        set_indexes(conn, indexes)
        key, covering = plan(conn, sql, args)
        rows.append([label, key, covering, rows_read(conn, sql, args), measure(conn, {"q": (sql, args)})["q"]])
    return pd.DataFrame(rows, columns=["case", "index_used", "index_only", "rows_read", "ms"])


def column_order(conn):
    """2. An index on (fy, hs8) can be used from the left, not from the middle."""
    both = {"idx_fy_hs8": "fy, hs8"}
    q = "SELECT SUM(value) FROM trade WHERE {}"
    return compare(conn, [
        ("fy and hs8, no index", {}, q.format("fy = %s AND hs8 = %s"), ("2082/83", "27101930")),
        ("fy and hs8, index (fy, hs8)", both, q.format("fy = %s AND hs8 = %s"), ("2082/83", "27101930")),
        ("only hs8, index (fy, hs8)", both, q.format("hs8 = %s"), ("27101930",)),
        ("only hs8, index (hs8, fy)", {"idx_hs8_fy": "hs8, fy"}, q.format("hs8 = %s"), ("27101930",))])


def covering(conn):
    """3. If the index holds every column the query needs, the table is not read."""
    q = "SELECT SUM(value) FROM trade {} WHERE partner = 'India'"
    return compare(conn, [
        ("no index", {}, q.format(""), None),
        ("index (partner)", {"idx_partner": "partner"}, q.format("FORCE INDEX (idx_partner)"), None),
        ("index (partner, value)", {"idx_partner_value": "partner, value"}, q.format(""), None)])


def functions(conn):
    """4. A function around the column hides it from the index."""
    index = {"idx_hs8": "hs8"}
    return compare(conn, [
        ("LEFT(hs8, 4) = '2710'", index, "SELECT SUM(value) FROM trade WHERE LEFT(hs8, 4) = '2710'", None),
        ("hs8 LIKE '2710%'", index, "SELECT SUM(value) FROM trade WHERE hs8 LIKE '2710%'", None)])


def write_cost(conn, rows, runs=5):
    """5. Every index has to be updated on every insert."""
    index = {"idx_partner": "partner", "idx_hs8": "hs8", "idx_fy": "fy", "idx_value": "value", "idx_quantity": "quantity"}
    sets = {n: dict(list(index.items())[:n]) for n in (0, 1, 3, 5)}
    times = {n: [] for n in sets}
    cur = conn.cursor()
    for _ in range(runs):
        for n in random.sample(list(sets), len(sets)):
            make_table(conn, "trade_copy")
            set_indexes(conn, sets[n], "trade_copy")
            start = time.perf_counter()
            insert(conn, rows, "trade_copy")
            times[n].append(time.perf_counter() - start)
    result = []
    for n in sets:
        make_table(conn, "trade_copy")
        set_indexes(conn, sets[n], "trade_copy")
        insert(conn, rows, "trade_copy")
        cur.execute("ANALYZE TABLE trade_copy")
        cur.fetchall()
        cur.execute("""SELECT SUM(stat_value * @@innodb_page_size) / 1048576 FROM mysql.innodb_index_stats
                       WHERE database_name = DATABASE() AND table_name = 'trade_copy' AND stat_name = 'size'""")
        result.append([n, statistics.median(times[n]), float(cur.fetchone()[0])])
    cur.execute("DROP TABLE trade_copy")
    df = pd.DataFrame(result, columns=["indexes", "seconds", "size_mb"])
    df["slower_pct"] = 100 * (df.seconds / df.seconds[0] - 1)
    return df


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    random.seed(1)
    conn = connect()
    sample = random.sample(read_rows(), 50_000)
    for name, run in (("1_selectivity", lambda: selectivity(conn)), ("2_column_order", lambda: column_order(conn)),
                      ("3_covering", lambda: covering(conn)), ("4_functions", lambda: functions(conn)),
                      ("5_write_cost", lambda: write_cost(conn, sample))):
        table = run()
        table.to_csv(os.path.join(OUT, name + ".csv"), index=False)
        print(f"\n{name}\n{table.round(2).to_string(index=False)}")
