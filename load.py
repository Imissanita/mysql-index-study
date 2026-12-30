# Load the Nepal customs records into MySQL, with no indexes except the primary key.
import os
import sys

import pandas as pd

from db import HERE, connect, insert, make_table

FILE = os.path.join(HERE, "data", "nepal_fts_records.csv.gz")


def read_rows(path=FILE):
    df = pd.read_csv(path, usecols=["fy", "flow", "level", "hs8", "partner", "qty", "value"],
                     dtype={"hs8": str}, keep_default_na=False, na_values={"qty": [""], "value": [""]})
    df = df[(df.level == "partner") & df.value.notna()]
    df = df[["fy", "flow", "hs8", "partner", "qty", "value"]].astype(object)
    return df.where(df.notna(), None).values.tolist()


if __name__ == "__main__":
    if not os.path.exists(FILE):
        sys.exit("Put nepal_fts_records.csv.gz in the data folder first (see README).")
    conn = connect()
    make_table(conn)
    rows = read_rows()
    insert(conn, rows)
    print(f"{len(rows):,} rows loaded")
