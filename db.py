import os

import pymysql
from dotenv import load_dotenv

HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, ".env"))

COLUMNS = """id INT AUTO_INCREMENT PRIMARY KEY, fy CHAR(7), flow CHAR(6), hs8 CHAR(8),
             partner VARCHAR(60), quantity DOUBLE, value DOUBLE"""


def connect(name=None):
    name = name or os.getenv("DB_NAME", "index_study")
    conn = pymysql.connect(host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", 3306)),
                           user=os.getenv("DB_USER", "root"), password=os.getenv("DB_PASSWORD", ""), autocommit=True)
    conn.cursor().execute(f"CREATE DATABASE IF NOT EXISTS `{name}`")
    conn.select_db(name)
    return conn


def make_table(conn, table="trade"):
    cur = conn.cursor()
    cur.execute(f"DROP TABLE IF EXISTS {table}")
    cur.execute(f"CREATE TABLE {table} ({COLUMNS})")


def insert(conn, rows, table="trade"):
    sql = f"INSERT INTO {table} (fy, flow, hs8, partner, quantity, value) VALUES (%s, %s, %s, %s, %s, %s)"
    cur = conn.cursor()
    conn.begin()
    for i in range(0, len(rows), 5000):
        cur.executemany(sql, rows[i:i + 5000])
    conn.commit()
