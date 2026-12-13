from .. import db

SELECT = """SELECT p.*, k.nomor_kamar FROM penghuni p JOIN kamar k ON k.id_kamar = p.id_kamar"""


def semua():
    return db.query(SELECT + " ORDER BY p.id_penghuni")


def aktif():
    return db.query(SELECT + " WHERE p.status_penghuni = 'aktif' ORDER BY p.nama")


def cari(id_penghuni):
    return db.query(SELECT + " WHERE p.id_penghuni = %s", (id_penghuni,), one=True)


def tambah(id_kamar, nama, no_hp, alamat, tgl_masuk, status="aktif"):
    return db.execute("""INSERT INTO penghuni (id_kamar, nama, no_hp, alamat_asal, tanggal_masuk, status_penghuni)
                         VALUES (%s, %s, %s, %s, %s, %s)""", (id_kamar, nama, no_hp, alamat, tgl_masuk, status))


def ubah(id_penghuni, id_kamar, nama, no_hp, alamat, tgl_masuk, status):
    db.execute("""UPDATE penghuni SET id_kamar = %s, nama = %s, no_hp = %s, alamat_asal = %s,
                  tanggal_masuk = %s, status_penghuni = %s WHERE id_penghuni = %s""",
               (id_kamar, nama, no_hp, alamat, tgl_masuk, status, id_penghuni))


def hapus(id_penghuni):
    db.execute("DELETE FROM penghuni WHERE id_penghuni = %s", (id_penghuni,))


def jumlah_tagihan(id_penghuni):
    return db.query("SELECT COUNT(*) AS n FROM tagihan WHERE id_penghuni = %s", (id_penghuni,), one=True)["n"]


def cari_pengguna(id_pengguna):
    """Data penghuni milik akun yang sedang login."""
    return db.query(SELECT + " WHERE p.id_pengguna = %s", (id_pengguna,), one=True)


def cari_filter(q="", status=""):
    sql, p = SELECT + " WHERE 1 = 1", []
    if q:
        sql += " AND (p.nama LIKE %s OR k.nomor_kamar LIKE %s OR p.no_hp LIKE %s)"
        p += [f"%{q}%"] * 3
    if status in ("aktif", "tidak aktif"):
        sql += " AND p.status_penghuni = %s"
        p.append(status)
    return db.query(sql + " ORDER BY p.id_penghuni", tuple(p))
