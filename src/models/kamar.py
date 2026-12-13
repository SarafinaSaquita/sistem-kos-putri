from .. import db


def semua():
    return db.query("SELECT * FROM kamar ORDER BY nomor_kamar")


def cari(id_kamar):
    return db.query("SELECT * FROM kamar WHERE id_kamar = %s", (id_kamar,), one=True)


def cari_nomor(nomor):
    return db.query("SELECT * FROM kamar WHERE nomor_kamar = %s", (nomor,), one=True)


def tambah(nomor, harga, fasilitas):
    return db.execute("INSERT INTO kamar (nomor_kamar, harga_sewa, status_kamar, fasilitas) VALUES (%s, %s, 'tersedia', %s)",
                      (nomor, harga, fasilitas))


def ubah(id_kamar, nomor, harga, fasilitas):
    db.execute("UPDATE kamar SET nomor_kamar = %s, harga_sewa = %s, fasilitas = %s WHERE id_kamar = %s",
               (nomor, harga, fasilitas, id_kamar))


def hapus(id_kamar):
    db.execute("DELETE FROM kamar WHERE id_kamar = %s", (id_kamar,))


def jumlah_penghuni(id_kamar):
    return db.query("SELECT COUNT(*) AS n FROM penghuni WHERE id_kamar = %s", (id_kamar,), one=True)["n"]


def sinkron_status(id_kamar):
    """Kamar 'terisi' bila masih ada penghuni aktif, selain itu 'tersedia'."""
    n = db.query("SELECT COUNT(*) AS n FROM penghuni WHERE id_kamar = %s AND status_penghuni = 'aktif'",
                 (id_kamar,), one=True)["n"]
    db.execute("UPDATE kamar SET status_kamar = %s WHERE id_kamar = %s", ("terisi" if n else "tersedia", id_kamar))


def cari_filter(q="", status=""):
    sql, p = "SELECT * FROM kamar WHERE 1 = 1", []
    if q:
        sql += " AND (nomor_kamar LIKE %s OR fasilitas LIKE %s)"
        p += [f"%{q}%", f"%{q}%"]
    if status in ("tersedia", "terisi"):
        sql += " AND status_kamar = %s"
        p.append(status)
    return db.query(sql + " ORDER BY nomor_kamar", tuple(p))
