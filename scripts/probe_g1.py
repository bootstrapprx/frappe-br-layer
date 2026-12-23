"""Run only against a disposable localhost site. No application credentials in output."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pymysql


def connect():
    cfg = json.loads(Path("g1.localhost/site_config.json").read_text())
    assert cfg["db_name"] in ("g1test", "g1restore") and cfg["db_socket"].startswith(
        "/tmp/g1."
    )
    return pymysql.connect(
        unix_socket=cfg["db_socket"],
        user=cfg.get("db_user") or cfg["db_name"],
        password=cfg["db_password"],
        database=cfg["db_name"],
    )


def claim(key, fault=0, barrier=None):
    with connect() as db, db.cursor() as sql:
        if barrier:
            barrier.wait(timeout=10)
        sql.execute("SELECT free FROM g1_probe_wallet WHERE id=1 FOR UPDATE")
        free = sql.fetchone()[0]
        sql.execute("SELECT state FROM g1_probe_run WHERE op=%s FOR UPDATE", key)
        if sql.fetchone():
            return "retry"
        if free < 4000:
            return "denied"
        sql.execute("UPDATE g1_probe_wallet SET free=free-4000 WHERE id=1")
        if fault == 1:
            raise ConnectionError
        sql.execute("INSERT INTO g1_probe_run VALUES (%s,'reserved',4000)", key)
        if fault == 2:
            raise ConnectionError
        db.commit()
        if fault == 3:
            raise ConnectionError
        return "committed"


def check(total):
    with connect() as db, db.cursor() as sql:
        sql.execute(
            "SELECT free,(SELECT count(*) FROM g1_probe_run),"
            "(SELECT coalesce(sum(amount),0) FROM g1_probe_run) FROM g1_probe_wallet"
        )
        result = sql.fetchone()
        assert result == (4990 - total, int(total > 0), total), result
        print(result)


if sys.argv[1] == "create":
    with connect() as db, db.cursor() as sql:
        sql.execute("SELECT version(),@@tx_isolation")
        print(sql.fetchone())
        sql.execute(
            "CREATE TABLE g1_probe_wallet(id int primary key, free int check(free>=0)) ENGINE=InnoDB"
        )
        sql.execute(
            "CREATE TABLE g1_probe_run(op varchar(40) primary key,state varchar(30),amount int) ENGINE=InnoDB"
        )
        sql.execute("INSERT INTO g1_probe_wallet VALUES(1,4990)")
        db.commit()
    for fault in (1, 2):
        try:
            claim("lost", fault)
        except ConnectionError:
            check(0)
    gate = Barrier(2)
    with ThreadPoolExecutor(2) as pool:

        def compete(key):
            try:
                return claim(key, 3, gate)
            except ConnectionError:
                return "ack lost"

        results = sorted(pool.map(compete, ("a", "b")))
        print(results)
        assert results == ["ack lost", "denied"]
assert sorted(claim(key) for key in ("a", "b")) == ["denied", "retry"]
check(4000)
