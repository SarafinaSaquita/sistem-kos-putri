from .. import db


def cari_username(username):
    return db.query("SELECT * FROM pengguna WHERE username = %s", (username,), one=True)


def ganti_password(id_pengguna, hash_baru):
    db.execute("UPDATE pengguna SET password = %s WHERE id_pengguna = %s", (hash_baru, id_pengguna))


def cari(id_pengguna):
    return db.query("SELECT * FROM pengguna WHERE id_pengguna = %s", (id_pengguna,), one=True)
