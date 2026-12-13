from .. import db

SELECT = """SELECT t.*, p.nama, k.nomor_kamar,
            (SELECT b.status_verifikasi FROM pembayaran b WHERE b.id_tagihan = t.id_tagihan
             ORDER BY b.id_pembayaran DESC LIMIT 1) AS status_bayar
            FROM tagihan t
            JOIN penghuni p ON p.id_penghuni = t.id_penghuni
            JOIN kamar k ON k.id_kamar = p.id_kamar"""


def semua():
    return db.query(SELECT + " ORDER BY t.tanggal_jatuh_tempo DESC, t.id_tagihan DESC")


def belum_dibayar():
    return db.query(SELECT + " WHERE t.status_tagihan = 'belum dibayar' ORDER BY t.tanggal_jatuh_tempo")


def milik(id_penghuni):
    return db.query(SELECT + " WHERE t.id_penghuni = %s ORDER BY t.tanggal_jatuh_tempo DESC, t.id_tagihan DESC",
                    (id_penghuni,))


def cari(id_tagihan):
    return db.query(SELECT + " WHERE t.id_tagihan = %s", (id_tagihan,), one=True)


def ada(id_penghuni, periode):
    return db.query("SELECT id_tagihan FROM tagihan WHERE id_penghuni = %s AND LOWER(periode) = LOWER(%s)",
                    (id_penghuni, periode), one=True)


def tambah(id_penghuni, periode, jumlah, tgl_tagihan, jatuh_tempo):
    return db.execute("""INSERT INTO tagihan (id_penghuni, periode, jumlah_tagihan, tanggal_tagihan,
                         tanggal_jatuh_tempo, status_tagihan) VALUES (%s, %s, %s, %s, %s, 'belum dibayar')""",
                      (id_penghuni, periode, jumlah, tgl_tagihan, jatuh_tempo))


def tandai_lunas(id_tagihan):
    db.execute("UPDATE tagihan SET status_tagihan = 'lunas' WHERE id_tagihan = %s", (id_tagihan,))


def cari_filter(q="", status="", periode="", hari_ini=None):
    """Pencarian (nama penghuni / nomor kamar) dan filter status serta periode tagihan."""
    sql, p = SELECT + " WHERE 1 = 1", []
    if q:
        sql += " AND (p.nama LIKE %s OR k.nomor_kamar LIKE %s)"
        p += [f"%{q}%"] * 2
    if status == "lunas":
        sql += " AND t.status_tagihan = 'lunas'"
    elif status == "belum dibayar":
        sql += " AND t.status_tagihan = 'belum dibayar'"
    elif status == "menunggu":
        sql += " AND EXISTS (SELECT 1 FROM pembayaran b WHERE b.id_tagihan = t.id_tagihan AND b.status_verifikasi = 'menunggu')"
    elif status == "lewat" and hari_ini:
        sql += " AND t.status_tagihan = 'belum dibayar' AND t.tanggal_jatuh_tempo < %s"
        p.append(hari_ini)
    if periode:
        sql += " AND t.periode = %s"
        p.append(periode)
    return db.query(sql + " ORDER BY t.tanggal_jatuh_tempo DESC, t.id_tagihan DESC", tuple(p))


def daftar_periode():
    return [r["periode"] for r in db.query(
        "SELECT periode, MAX(tanggal_jatuh_tempo) AS m FROM tagihan GROUP BY periode ORDER BY m DESC")]


def lewat_jatuh_tempo(hari_ini):
    """Tagihan belum dibayar yang sudah melewati tanggal jatuh tempo. Return (jumlah, total_nominal)."""
    r = db.query("""SELECT COUNT(*) AS n, COALESCE(SUM(jumlah_tagihan), 0) AS total FROM tagihan
                    WHERE status_tagihan = 'belum dibayar' AND tanggal_jatuh_tempo < %s""", (hari_ini,), one=True)
    return r["n"], r["total"]


def tunggakan_sampai(tanggal):
    return db.query(SELECT + " WHERE t.status_tagihan = 'belum dibayar' AND t.tanggal_jatuh_tempo <= %s "
                    "ORDER BY t.tanggal_jatuh_tempo, t.id_tagihan", (tanggal,))


def rekap_periode(awal, akhir):
    """Tagihan yang jatuh tempo pada periode: jumlah, jumlah lunas, dan total nilai."""
    r = db.query("""SELECT COUNT(*) AS n, COALESCE(SUM(CASE WHEN status_tagihan = 'lunas' THEN 1 ELSE 0 END), 0) AS lunas,
                    COALESCE(SUM(jumlah_tagihan), 0) AS total FROM tagihan
                    WHERE tanggal_jatuh_tempo BETWEEN %s AND %s""", (awal, akhir), one=True)
    return r
