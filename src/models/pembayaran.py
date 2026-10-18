from .. import db

SELECT = """SELECT b.*, t.periode, t.jumlah_tagihan, t.id_penghuni, p.nama, k.nomor_kamar, u.nama AS verifikator
            FROM pembayaran b
            JOIN tagihan t ON t.id_tagihan = b.id_tagihan
            JOIN penghuni p ON p.id_penghuni = t.id_penghuni
            JOIN kamar k ON k.id_kamar = p.id_kamar
            LEFT JOIN pengguna u ON u.id_pengguna = b.diverifikasi_oleh"""


def semua():
    return db.query(SELECT + " ORDER BY b.tanggal_pembayaran DESC, b.id_pembayaran DESC")


def menunggu():
    return db.query(SELECT + " WHERE b.status_verifikasi = 'menunggu' ORDER BY b.tanggal_pembayaran, b.id_pembayaran")


def jml_menunggu():
    return db.query("SELECT COUNT(*) AS n FROM pembayaran WHERE status_verifikasi = 'menunggu'", one=True)["n"]


def milik(id_penghuni):
    return db.query(SELECT + " WHERE t.id_penghuni = %s ORDER BY b.id_pembayaran DESC", (id_penghuni,))


def cari(id_pembayaran):
    return db.query(SELECT + " WHERE b.id_pembayaran = %s", (id_pembayaran,), one=True)


def cari_bukti(nama_file):
    return db.query(SELECT + " WHERE b.bukti_pembayaran = %s", (nama_file,), one=True)


def tambah(id_tagihan, tanggal, jumlah, metode, bukti, status="disetujui", oleh=None, tgl_verifikasi=None):
    """Admin mencatat langsung -> status 'disetujui'. Penghuni mengirim -> status 'menunggu'."""
    return db.execute("""INSERT INTO pembayaran (id_tagihan, tanggal_pembayaran, jumlah_bayar, metode_pembayaran,
                         bukti_pembayaran, status_verifikasi, diverifikasi_oleh, tanggal_verifikasi)
                         VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                      (id_tagihan, tanggal, jumlah, metode, bukti, status, oleh, tgl_verifikasi))


def verifikasi(id_pembayaran, status, oleh, catatan, tanggal):
    db.execute("""UPDATE pembayaran SET status_verifikasi = %s, diverifikasi_oleh = %s,
                  catatan_verifikasi = %s, tanggal_verifikasi = %s WHERE id_pembayaran = %s""",
               (status, oleh, catatan, tanggal, id_pembayaran))


def ada_aktif(id_tagihan):
    """Pembayaran yang masih berlaku (menunggu atau disetujui). Pembayaran ditolak boleh dikirim ulang."""
    return db.query("""SELECT id_pembayaran, status_verifikasi FROM pembayaran
                       WHERE id_tagihan = %s AND status_verifikasi IN ('menunggu', 'disetujui')""", (id_tagihan,), one=True)


def periode(awal, akhir):
    return db.query(SELECT + " WHERE b.tanggal_pembayaran BETWEEN %s AND %s AND b.status_verifikasi = 'disetujui' "
                    "ORDER BY b.tanggal_pembayaran, b.id_pembayaran", (awal, akhir))


def total(awal, akhir):
    r = db.query("""SELECT COALESCE(SUM(jumlah_bayar), 0) AS total, COUNT(*) AS n FROM pembayaran
                    WHERE tanggal_pembayaran BETWEEN %s AND %s AND status_verifikasi = 'disetujui'""",
                 (awal, akhir), one=True)
    return r["total"], r["n"]
