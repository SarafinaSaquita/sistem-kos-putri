"""Koneksi database. Satu koneksi per request, commit dilakukan eksplisit oleh controller."""
from flask import g, current_app

_factory = None  # dipakai pengujian untuk mengganti koneksi


def set_factory(fn):
    global _factory
    _factory = fn


def _connect():
    if _factory:
        return _factory()
    import pymysql
    c = current_app.config
    return pymysql.connect(
        host=c["DB_HOST"], port=c["DB_PORT"], user=c["DB_USER"], password=c["DB_PASSWORD"],
        database=c["DB_NAME"], charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor,
    )


def conn():
    if "db" not in g:
        g.db = _connect()
    return g.db


def query(sql, params=(), one=False):
    cur = conn().cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    if one:
        return rows[0] if rows else None
    return rows


def execute(sql, params=()):
    cur = conn().cursor()
    cur.execute(sql, params)
    last = cur.lastrowid
    cur.close()
    return last


def commit():
    conn().commit()


def close(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        try:
            db.rollback()  # transaksi yang belum di-commit dibatalkan
        except Exception:
            pass
        db.close()
