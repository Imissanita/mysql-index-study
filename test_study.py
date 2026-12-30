import pymysql
import pytest

from db import connect, insert, make_table
from experiments import plan, rows_read, set_indexes


@pytest.fixture
def conn():
    try:
        c = connect("index_study_test")
    except pymysql.err.OperationalError:
        pytest.skip("MySQL is not running")
    make_table(c)
    # 1000 rows, 10 of them from Bhutan
    insert(c, [["2082/83", "import", f"{i:08d}", "Bhutan" if i % 100 == 0 else "India", 1, i] for i in range(1000)])
    yield c
    c.cursor().execute("DROP DATABASE index_study_test")


Q = "SELECT SUM(value) FROM trade WHERE partner = %s"


def test_index_reads_fewer_rows(conn):
    set_indexes(conn, {})
    assert plan(conn, Q, ("Bhutan",))[0].startswith("none")
    assert rows_read(conn, Q, ("Bhutan",)) >= 1000
    set_indexes(conn, {"idx_partner": "partner"})
    assert plan(conn, Q, ("Bhutan",)) == ("idx_partner", False)
    assert rows_read(conn, Q, ("Bhutan",)) <= 12


def test_index_does_not_change_the_answer(conn):
    cur = conn.cursor()
    answers = set()
    for indexes in ({}, {"a": "partner"}, {"b": "partner, value"}):
        set_indexes(conn, indexes)
        cur.execute(Q, ("Bhutan",))
        answers.add(cur.fetchone()[0])
    assert answers == {4500.0}      # 0 + 100 + ... + 900


def test_covering_index_is_recognised(conn):
    set_indexes(conn, {"b": "partner, value"})
    assert plan(conn, Q, ("Bhutan",)) == ("b", True)


def test_old_indexes_are_removed(conn):
    set_indexes(conn, {"a": "partner"})
    set_indexes(conn, {"b": "hs8"})
    cur = conn.cursor()
    cur.execute("SHOW INDEX FROM trade")
    assert {r[2] for r in cur.fetchall()} == {"PRIMARY", "b"}
