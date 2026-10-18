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
