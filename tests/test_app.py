"""Pengujian fungsi dasar aplikasi.
Pengujian memakai SQLite sementara (in-memory) agar bisa dijalankan tanpa server MySQL.
Data awal meniru data contoh Modul 5. Pengujian dengan MySQL asli dilakukan manual (lihat LKM 2)."""
import io
import sqlite3
import tempfile
import unittest
from datetime import date

from src import create_app, db

JPG = b"\xff\xd8\xff\xe0" + b"data-gambar"  # isi file JPEG minimal untuk pengujian

SKEMA = """
CREATE TABLE pengguna (id_pengguna INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT, username TEXT UNIQUE, password TEXT, role TEXT, no_hp TEXT, email TEXT);
CREATE TABLE kamar (id_kamar INTEGER PRIMARY KEY AUTOINCREMENT, nomor_kamar TEXT UNIQUE, harga_sewa NUMERIC, status_kamar TEXT, fasilitas TEXT);
CREATE TABLE penghuni (id_penghuni INTEGER PRIMARY KEY AUTOINCREMENT, id_kamar INTEGER REFERENCES kamar(id_kamar), nama TEXT, no_hp TEXT, alamat_asal TEXT, tanggal_masuk TEXT, status_penghuni TEXT, id_pengguna INTEGER);
CREATE TABLE tagihan (id_tagihan INTEGER PRIMARY KEY AUTOINCREMENT, id_penghuni INTEGER REFERENCES penghuni(id_penghuni), periode TEXT, jumlah_tagihan NUMERIC, tanggal_tagihan TEXT, tanggal_jatuh_tempo TEXT, status_tagihan TEXT);
CREATE TABLE pembayaran (id_pembayaran INTEGER PRIMARY KEY AUTOINCREMENT, id_tagihan INTEGER REFERENCES tagihan(id_tagihan), tanggal_pembayaran TEXT, jumlah_bayar NUMERIC, metode_pembayaran TEXT, bukti_pembayaran TEXT, status_verifikasi TEXT, diverifikasi_oleh INTEGER, catatan_verifikasi TEXT, tanggal_verifikasi TEXT);
"""


class Kursor:
    def __init__(self, raw):
        self.raw, self.lastrowid = raw, None

    def execute(self, sql, params=()):
        params = tuple(p.isoformat() if isinstance(p, date) else p for p in params)
        self.raw.execute(sql.replace("%s", "?"), params)
        self.lastrowid = self.raw.lastrowid

    def fetchall(self):
        return self.raw.fetchall()

    def fetchone(self):
        return self.raw.fetchone()

    def close(self):
        pass


class Koneksi:
    def __init__(self, c):
        self.c = c

    def cursor(self):
        return Kursor(self.c.cursor())

    def commit(self):
        self.c.commit()

    def rollback(self):
        self.c.rollback()

    def close(self):
        pass


def siapkan_db():
    c = sqlite3.connect(":memory:", check_same_thread=False)
    c.row_factory = lambda cur, r: {d[0]: r[i] for i, d in enumerate(cur.description)}
    c.executescript(SKEMA)
    c.executemany("INSERT INTO pengguna (nama,username,password,role) VALUES (?,?,?,?)", [
        ("Alya Prameswari", "alya", "123456", "admin"), ("Nadya Maharani", "nadya", "123456", "pemilik"),
        ("Alesha Naurah", "alesha", "123456", "penghuni"), ("Keisha Anindya", "keisha", "123456", "penghuni"),
        ("Akun Baru", "baru", "123456", "penghuni")])
    kamar = [("A01", 700000, "Kasur, lemari, meja"), ("A02", 700000, "Kasur, lemari, meja"),
             ("A03", 750000, "Kasur, lemari, meja, kipas"), ("A04", 750000, "Kasur, lemari, meja, kipas"),
             ("A05", 800000, "Kasur, lemari, meja, AC")]
    c.executemany("INSERT INTO kamar (nomor_kamar,harga_sewa,status_kamar,fasilitas) VALUES (?,?,'terisi',?)", kamar)
    nama = ["Alesha Naurah", "Keisha Anindya", "Nadira Syafina", "Almira Khairunnisa", "Zahra Kalista"]
    for i, n in enumerate(nama, 1):
        c.execute("INSERT INTO penghuni (id_kamar,nama,no_hp,alamat_asal,tanggal_masuk,status_penghuni) VALUES (?,?,?,?,?,'aktif')",
                  (i, n, f"08123456780{i + 2}", "Malang", "2026-08-01"))
    for per, bln in (("September 2026", "09"), ("Oktober 2026", "10")):
        for i in range(1, 6):
            c.execute("INSERT INTO tagihan (id_penghuni,periode,jumlah_tagihan,tanggal_tagihan,tanggal_jatuh_tempo,status_tagihan) VALUES (?,?,?,?,?, 'lunas')",
                      (i, per, kamar[i - 1][1], f"2026-{bln}-01", f"2026-{bln}-10"))
            c.execute("INSERT INTO pembayaran (id_tagihan,tanggal_pembayaran,jumlah_bayar,metode_pembayaran,status_verifikasi) VALUES (?,?,?,'transfer','disetujui')",
                      (c.execute("SELECT MAX(id_tagihan) AS m FROM tagihan").fetchone()["m"], f"2026-{bln}-05", kamar[i - 1][1]))
    c.execute("UPDATE penghuni SET id_pengguna = 3 WHERE id_penghuni = 1")
    c.execute("UPDATE penghuni SET id_pengguna = 4 WHERE id_penghuni = 2")
    c.commit()
    return c


class DasarTest(unittest.TestCase):
    def setUp(self):
        self.raw = siapkan_db()
        db.set_factory(lambda: Koneksi(self.raw))
        self.upload = tempfile.TemporaryDirectory()
        self.app = create_app({"TESTING": True, "UPLOAD_DIR": self.upload.name, "SECRET_KEY": "uji"})
        self.c = self.app.test_client()

    def tearDown(self):
        db.set_factory(None)
        self.upload.cleanup()
        self.raw.close()

    # --- helper ---
    def token(self):
        with self.c.session_transaction() as s:
            s.setdefault("_csrf", "tokenuji")
            return s["_csrf"]

    def post(self, url, data=None, **kw):
        d = dict(data or {})
        d["_csrf"] = self.token()
        return self.c.post(url, data=d, **kw)

    def login(self, u="alya", pw="123456"):
        return self.post("/login", {"username": u, "password": pw})

    def satu(self, sql, p=()):
        return self.raw.execute(sql, p).fetchone()


class TestAuth(DasarTest):
    def test_login_benar(self):
        r = self.login()
        self.assertEqual(r.status_code, 302)
        self.assertIn("Dashboard", self.c.get("/dashboard").get_data(as_text=True))

    def test_password_lama_di_hash_saat_login(self):
        self.login()
        self.assertTrue(self.satu("SELECT password FROM pengguna WHERE username='alya'")["password"].startswith(("scrypt:", "pbkdf2:")))
        self.c.post("/logout", data={"_csrf": self.token()})
        self.assertEqual(self.login().status_code, 302)  # tetap bisa login setelah di-hash

    def test_password_salah_ditolak(self):
        r = self.login(pw="salah")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Username atau password salah.", r.get_data(as_text=True))

    def test_field_kosong_ditolak(self):
        self.assertIn("wajib diisi", self.login(u="", pw="").get_data(as_text=True))

    def test_halaman_protected_tanpa_login(self):
        for url in ("/dashboard", "/kamar/", "/penghuni/", "/tagihan/", "/pembayaran/", "/laporan/"):
            r = self.c.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn("/login", r.headers["Location"])

    def test_logout_mengakhiri_session(self):
        self.login()
        self.post("/logout")
        self.assertEqual(self.c.get("/dashboard").status_code, 302)

    def test_post_tanpa_csrf_ditolak(self):
        self.assertEqual(self.c.post("/login", data={"username": "alya", "password": "123456"}).status_code, 400)

    def test_pemilik_tidak_boleh_mengubah_data(self):
        self.login("nadya")
        self.assertEqual(self.c.get("/kamar/").status_code, 200)
        self.assertEqual(self.c.get("/kamar/tambah").status_code, 403)

    def test_penghuni_dialihkan_ke_beranda_saya(self):
        self.login("alesha")
        r = self.c.get("/dashboard")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/saya", r.headers["Location"])


class TestKamar(DasarTest):
    def setUp(self):
        super().setUp()
        self.login()

    def test_create_read(self):
        r = self.post("/kamar/tambah", {"nomor_kamar": "a06", "harga_sewa": "800.000", "fasilitas": "Kasur"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("A06", self.c.get("/kamar/").get_data(as_text=True))
        self.assertEqual(self.satu("SELECT status_kamar FROM kamar WHERE nomor_kamar='A06'")["status_kamar"], "tersedia")

    def test_duplikat_ditolak(self):
        r = self.post("/kamar/tambah", {"nomor_kamar": "A01", "harga_sewa": "700000"})
        self.assertIn("sudah digunakan", r.get_data(as_text=True))

    def test_harga_tidak_valid(self):
        for h in ("", "abc", "5000"):
            r = self.post("/kamar/tambah", {"nomor_kamar": "A09", "harga_sewa": h})
            self.assertIn("minimal Rp 100.000", r.get_data(as_text=True), h)

    def test_update(self):
        self.post("/kamar/1/ubah", {"nomor_kamar": "A01", "harga_sewa": "900000", "fasilitas": "AC"})
        self.assertEqual(int(self.satu("SELECT harga_sewa FROM kamar WHERE id_kamar=1")["harga_sewa"]), 900000)

    def test_hapus_kamar_berpenghuni_ditolak(self):
        r = self.post("/kamar/1/hapus", follow_redirects=True)
        self.assertIn("tidak dapat dihapus", r.get_data(as_text=True))
        self.assertIsNotNone(self.satu("SELECT 1 AS x FROM kamar WHERE id_kamar=1"))

    def test_delete_kamar_kosong(self):
        self.post("/kamar/tambah", {"nomor_kamar": "A06", "harga_sewa": "800000"})
        idk = self.satu("SELECT id_kamar FROM kamar WHERE nomor_kamar='A06'")["id_kamar"]
        self.post(f"/kamar/{idk}/hapus")
        self.assertIsNone(self.satu("SELECT 1 FROM kamar WHERE nomor_kamar='A06'"))


class TestPenghuni(DasarTest):
    def setUp(self):
        super().setUp()
        self.login()
        self.post("/kamar/tambah", {"nomor_kamar": "A06", "harga_sewa": "800000"})
        self.k6 = self.satu("SELECT id_kamar FROM kamar WHERE nomor_kamar='A06'")["id_kamar"]

    def data(self, **kw):
        d = {"nama": "Citra Maharani", "no_hp": "081234567899", "id_kamar": str(self.k6), "alamat_asal": "Jember",
             "tanggal_masuk": "2026-10-01", "status_penghuni": "aktif"}
        d.update(kw)
        return d

    def test_validasi(self):
        for kw, pesan in (({"nama": ""}, "Nama lengkap wajib"), ({"no_hp": "08abc"}, "9 sampai 14 digit"),
                          ({"id_kamar": ""}, "Kamar wajib"), ({"tanggal_masuk": ""}, "Tanggal masuk wajib")):
            self.assertIn(pesan, self.post("/penghuni/tambah", self.data(**kw)).get_data(as_text=True), pesan)

    def test_tambah_mengubah_status_kamar(self):
        self.assertEqual(self.post("/penghuni/tambah", self.data()).status_code, 302)
        self.assertEqual(self.satu("SELECT status_kamar FROM kamar WHERE id_kamar=?", (self.k6,))["status_kamar"], "terisi")

    def test_ubah_dan_pindah_kamar(self):
        self.post("/penghuni/tambah", self.data())
        pid = self.satu("SELECT id_penghuni FROM penghuni WHERE nama='Citra Maharani'")["id_penghuni"]
        self.post(f"/penghuni/{pid}/ubah", self.data(nama="Citra M.", status_penghuni="tidak aktif"))
        self.assertEqual(self.satu("SELECT nama FROM penghuni WHERE id_penghuni=?", (pid,))["nama"], "Citra M.")
        self.assertEqual(self.satu("SELECT status_kamar FROM kamar WHERE id_kamar=?", (self.k6,))["status_kamar"], "tersedia")

    def test_hapus_penghuni_bertagihan_ditolak(self):
        r = self.post("/penghuni/1/hapus", follow_redirects=True)
        self.assertIn("sudah memiliki tagihan", r.get_data(as_text=True))

    def test_hapus_penghuni_tanpa_tagihan(self):
        self.post("/penghuni/tambah", self.data())
        pid = self.satu("SELECT id_penghuni FROM penghuni WHERE nama='Citra Maharani'")["id_penghuni"]
        self.post(f"/penghuni/{pid}/hapus")
        self.assertIsNone(self.satu("SELECT 1 FROM penghuni WHERE id_penghuni=?", (pid,)))
        self.assertEqual(self.satu("SELECT status_kamar FROM kamar WHERE id_kamar=?", (self.k6,))["status_kamar"], "tersedia")


class TestTagihan(DasarTest):
    def setUp(self):
        super().setUp()
        self.login()

    def test_buat_tagihan(self):
        r = self.post("/tagihan/tambah", {"id_penghuni": "1", "periode": "November 2026", "jumlah": "700000", "jatuh_tempo": "2026-11-10"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.satu("SELECT status_tagihan FROM tagihan WHERE periode='November 2026'")["status_tagihan"], "belum dibayar")

    def test_periode_ganda_ditolak(self):
        r = self.post("/tagihan/tambah", {"id_penghuni": "1", "periode": "oktober 2026", "jumlah": "700000", "jatuh_tempo": "2026-10-10"})
        self.assertIn("sudah ada", r.get_data(as_text=True))

    def test_penghuni_tidak_aktif_ditolak(self):
        self.raw.execute("UPDATE penghuni SET status_penghuni='tidak aktif' WHERE id_penghuni=2")
        r = self.post("/tagihan/tambah", {"id_penghuni": "2", "periode": "Desember 2026", "jumlah": "700000", "jatuh_tempo": "2026-12-10"})
        self.assertIn("berstatus aktif", r.get_data(as_text=True))

    def test_input_tidak_valid(self):
        r = self.post("/tagihan/tambah", {"id_penghuni": "", "periode": "", "jumlah": "0", "jatuh_tempo": ""})
        t = r.get_data(as_text=True)
        for pesan in ("berstatus aktif", "Periode wajib", "lebih dari 0", "jatuh tempo wajib"):
            self.assertIn(pesan, t)


class TestPembayaran(DasarTest):
    def setUp(self):
        super().setUp()
        self.login()
        self.post("/tagihan/tambah", {"id_penghuni": "1", "periode": "November 2026", "jumlah": "700000", "jatuh_tempo": "2026-11-10"})
        self.tid = self.satu("SELECT id_tagihan FROM tagihan WHERE periode='November 2026'")["id_tagihan"]
        self.url = f"/pembayaran/bayar/{self.tid}"

    def bayar(self, metode="transfer", jumlah="700000", file=("bukti.jpg", JPG)):
        d = {"metode": metode, "jumlah": jumlah, "tanggal": "2026-10-10"}
        if file:
            d["bukti"] = (io.BytesIO(file[1]), file[0])
        return self.post(self.url, d, content_type="multipart/form-data")

    def test_jumlah_tidak_sama_ditolak(self):
        self.assertIn("harus sama dengan jumlah tagihan", self.bayar(jumlah="500000").get_data(as_text=True))

    def test_transfer_tanpa_bukti_ditolak(self):
        self.assertIn("wajib diunggah untuk transfer", self.bayar(file=None).get_data(as_text=True))

    def test_format_bukti_salah(self):
        self.assertIn("JPG, PNG, atau PDF", self.bayar(file=("virus.exe", b"x")).get_data(as_text=True))

    def test_alur_lengkap_menjadi_lunas(self):
        self.assertEqual(self.bayar().status_code, 302)
        self.assertIn("Konfirmasi Pembayaran", self.c.get(f"/pembayaran/konfirmasi/{self.tid}").get_data(as_text=True))
        r = self.post(f"/pembayaran/konfirmasi/{self.tid}")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.satu("SELECT status_tagihan FROM tagihan WHERE id_tagihan=?", (self.tid,))["status_tagihan"], "lunas")
        b = self.satu("SELECT * FROM pembayaran WHERE id_tagihan=?", (self.tid,))
        self.assertEqual((b["status_verifikasi"], int(b["jumlah_bayar"]), b["metode_pembayaran"]), ("disetujui", 700000, "transfer"))
        self.assertEqual(b["diverifikasi_oleh"], 1)  # admin yang mencatat
        self.assertIn("Lunas", self.c.get(r.headers["Location"]).get_data(as_text=True))

    def test_tunai_tanpa_bukti_diterima(self):
        self.assertEqual(self.bayar(metode="tunai", file=None).status_code, 302)

    def test_tagihan_lunas_tidak_bisa_dibayar_lagi(self):
        self.bayar()
        self.post(f"/pembayaran/konfirmasi/{self.tid}")
        r = self.c.get(self.url, follow_redirects=True)
        self.assertIn("sudah lunas", r.get_data(as_text=True))
        self.assertEqual(self.satu("SELECT COUNT(*) AS n FROM pembayaran WHERE id_tagihan=?", (self.tid,))["n"], 1)

    def test_konfirmasi_tanpa_draft_dialihkan(self):
        self.assertEqual(self.c.get(f"/pembayaran/konfirmasi/{self.tid}").status_code, 302)


class TestLaporan(DasarTest):
    def test_laporan_dan_ekspor(self):
        self.login("nadya")
        t = self.c.get("/laporan/?periode=2026-10").get_data(as_text=True)
        self.assertIn("Rp 3.700.000", t)
        csv = self.c.get("/laporan/ekspor?periode=2026-09").get_data(as_text=True)
        self.assertIn("Zahra Kalista", csv)
        self.assertIn("Belum ada pembayaran", self.c.get("/laporan/?periode=2026-11").get_data(as_text=True))

    def test_periode_tidak_valid_memakai_bulan_ini(self):
        self.login()
        self.assertEqual(self.c.get("/laporan/?periode=ngawur").status_code, 200)


class TestDashboard(DasarTest):
    def test_dashboard_admin(self):
        self.login()
        t = self.c.get("/dashboard").get_data(as_text=True)
        self.assertIn("Kamar Tersedia", t)
        self.assertIn("Semua tagihan sudah lunas.", t)


class TestPortalPenghuni(DasarTest):
    """Penghuni mengirim pembayaran, admin memverifikasi."""

    def setUp(self):
        super().setUp()
        self.login()
        for pid in ("1", "2"):
            self.post("/tagihan/tambah", {"id_penghuni": pid, "periode": "November 2026", "jumlah": "700000", "jatuh_tempo": "2026-11-10"})
        self.t1 = self.satu("SELECT id_tagihan FROM tagihan WHERE id_penghuni=1 AND periode='November 2026'")["id_tagihan"]
        self.t2 = self.satu("SELECT id_tagihan FROM tagihan WHERE id_penghuni=2 AND periode='November 2026'")["id_tagihan"]
        self.keluar()

    def keluar(self):
        self.post("/logout")

    def masuk(self, u):
        self.keluar()
        self.login(u)

    def kirim(self, tid, metode="transfer", jumlah="700000", tanggal=None, file=("bukti.jpg", JPG)):
        d = {"metode": metode, "jumlah": jumlah, "tanggal": tanggal or date.today().isoformat()}
        if file:
            d["bukti"] = (io.BytesIO(file[1]), file[0])
        return self.post(f"/saya/bayar/{tid}", d, content_type="multipart/form-data")

    def status_bayar(self, tid):
        r = self.satu("SELECT status_verifikasi FROM pembayaran WHERE id_tagihan=? ORDER BY id_pembayaran DESC", (tid,))
        return r["status_verifikasi"] if r else None

    def test_penghuni_hanya_melihat_data_sendiri(self):
        self.masuk("alesha")
        t = self.c.get("/saya/", follow_redirects=True).get_data(as_text=True)
        self.assertIn("Beranda Saya", t)
        self.assertIn("A01", t)
        self.assertNotIn("Keisha", t)
        self.assertNotIn("Zahra", t)

    def test_penghuni_tidak_boleh_membuka_halaman_pengelola(self):
        self.masuk("alesha")
        for url in ("/kamar/", "/penghuni/", "/tagihan/", "/pembayaran/", "/pembayaran/verifikasi", "/laporan/", "/kamar/tambah", "/tagihan/tambah"):
            self.assertEqual(self.c.get(url).status_code, 403, url)

    def test_akun_belum_terhubung(self):
        self.masuk("baru")
        self.assertIn("belum terhubung", self.c.get("/saya/").get_data(as_text=True))

    def test_penghuni_tidak_bisa_membayar_tagihan_orang_lain(self):
        self.masuk("alesha")
        self.assertEqual(self.c.get(f"/saya/bayar/{self.t2}").status_code, 404)
        self.assertEqual(self.kirim(self.t2).status_code, 404)

    def test_pembayaran_penghuni_menunggu_verifikasi(self):
        self.masuk("alesha")
        self.assertEqual(self.kirim(self.t1).status_code, 302)
        self.assertEqual(self.status_bayar(self.t1), "menunggu")
        self.assertEqual(self.satu("SELECT status_tagihan FROM tagihan WHERE id_tagihan=?", (self.t1,))["status_tagihan"], "belum dibayar")
        self.assertIn("Menunggu", self.c.get("/saya/").get_data(as_text=True))
        self.assertIn("sudah lunas atau", self.c.get(f"/saya/bayar/{self.t1}", follow_redirects=True).get_data(as_text=True))

    def test_validasi_pembayaran_penghuni(self):
        self.masuk("alesha")
        kasus = [({"file": None}, "wajib diunggah"), ({"metode": "tunai"}, "transfer atau e-wallet"),
                 ({"jumlah": "1000"}, "harus sama dengan jumlah tagihan"), ({"file": ("x.exe", b"x")}, "JPG, PNG, atau PDF"),
                 ({"tanggal": "2999-01-01"}, "melewati hari ini")]
        for kw, pesan in kasus:
            self.assertIn(pesan, self.kirim(self.t1, **kw).get_data(as_text=True), pesan)
        self.assertIsNone(self.status_bayar(self.t1))

    def test_isi_file_bukan_gambar_ditolak(self):
        """Pengamanan tambahan: file berekstensi .jpg tetapi isinya teks harus ditolak."""
        self.masuk("alesha")
        self.assertIn("Isi file bukan", self.kirim(self.t1, file=("bukti.jpg", b"ini hanya teks")).get_data(as_text=True))
        self.assertIsNone(self.status_bayar(self.t1))

    def test_admin_menyetujui_menjadi_lunas(self):
        self.masuk("alesha")
        self.kirim(self.t1)
        self.masuk("alya")
        self.assertIn("Alesha Naurah", self.c.get("/pembayaran/verifikasi").get_data(as_text=True))
        pid = self.satu("SELECT id_pembayaran FROM pembayaran WHERE id_tagihan=?", (self.t1,))["id_pembayaran"]
        self.assertEqual(self.post(f"/pembayaran/{pid}/setujui").status_code, 302)
        b = self.satu("SELECT * FROM pembayaran WHERE id_pembayaran=?", (pid,))
        self.assertEqual((b["status_verifikasi"], b["diverifikasi_oleh"]), ("disetujui", 1))
        self.assertEqual(self.satu("SELECT status_tagihan FROM tagihan WHERE id_tagihan=?", (self.t1,))["status_tagihan"], "lunas")
        self.masuk("alesha")
        self.assertIn("Disetujui", self.c.get("/saya/").get_data(as_text=True))

    def test_setujui_dua_kali_diblokir(self):
        self.masuk("alesha")
        self.kirim(self.t1)
        self.masuk("alya")
        pid = self.satu("SELECT id_pembayaran FROM pembayaran WHERE id_tagihan=?", (self.t1,))["id_pembayaran"]
        self.post(f"/pembayaran/{pid}/setujui")
        r = self.post(f"/pembayaran/{pid}/setujui", follow_redirects=True)
        self.assertIn("sudah diverifikasi", r.get_data(as_text=True))

    def test_tolak_wajib_alasan_lalu_bisa_kirim_ulang(self):
        self.masuk("alesha")
        self.kirim(self.t1)
        self.masuk("alya")
        pid = self.satu("SELECT id_pembayaran FROM pembayaran WHERE id_tagihan=?", (self.t1,))["id_pembayaran"]
        r = self.post(f"/pembayaran/{pid}/tolak", {"catatan": " "}, follow_redirects=True)
        self.assertIn("Alasan penolakan wajib", r.get_data(as_text=True))
        self.assertEqual(self.status_bayar(self.t1), "menunggu")
        self.post(f"/pembayaran/{pid}/tolak", {"catatan": "Bukti buram"})
        self.assertEqual(self.satu("SELECT status_verifikasi, catatan_verifikasi FROM pembayaran WHERE id_pembayaran=?", (pid,))["catatan_verifikasi"], "Bukti buram")
        self.assertEqual(self.satu("SELECT status_tagihan FROM tagihan WHERE id_tagihan=?", (self.t1,))["status_tagihan"], "belum dibayar")
        self.masuk("alesha")
        self.assertIn("Bukti buram", self.c.get("/saya/").get_data(as_text=True))
        self.assertEqual(self.kirim(self.t1).status_code, 302)  # boleh kirim ulang setelah ditolak
        self.assertEqual(self.satu("SELECT COUNT(*) AS n FROM pembayaran WHERE id_tagihan=?", (self.t1,))["n"], 2)

    def test_hanya_admin_yang_boleh_verifikasi(self):
        self.masuk("alesha")
        self.kirim(self.t1)
        pid = self.satu("SELECT id_pembayaran FROM pembayaran WHERE id_tagihan=?", (self.t1,))["id_pembayaran"]
        for u in ("alesha", "keisha", "nadya"):
            self.masuk(u)
            self.assertEqual(self.post(f"/pembayaran/{pid}/setujui").status_code, 403, u)
            self.assertEqual(self.post(f"/pembayaran/{pid}/tolak", {"catatan": "x"}).status_code, 403, u)
        self.assertEqual(self.status_bayar(self.t1), "menunggu")

    def test_admin_tidak_bisa_catat_langsung_saat_menunggu(self):
        self.masuk("alesha")
        self.kirim(self.t1)
        self.masuk("alya")
        r = self.c.get(f"/pembayaran/bayar/{self.t1}", follow_redirects=True)
        self.assertIn("menunggu verifikasi", r.get_data(as_text=True))

    def test_akses_bukti_hanya_pemilik_dan_pengelola(self):
        self.masuk("alesha")
        self.kirim(self.t1)
        nama = self.satu("SELECT bukti_pembayaran FROM pembayaran WHERE id_tagihan=?", (self.t1,))["bukti_pembayaran"]
        url = f"/pembayaran/bukti/{nama}"
        self.assertEqual(self.c.get(url).status_code, 200)
        self.masuk("keisha")
        self.assertEqual(self.c.get(url).status_code, 403)
        self.masuk("alya")
        self.assertEqual(self.c.get(url).status_code, 200)

    def test_pemilik_melihat_tetapi_tidak_mengubah(self):
        self.masuk("nadya")
        self.assertEqual(self.c.get("/pembayaran/").status_code, 200)
        self.assertEqual(self.c.get("/laporan/").status_code, 200)
        self.assertEqual(self.c.get("/pembayaran/verifikasi").status_code, 403)
        self.assertEqual(self.c.get("/tagihan/tambah").status_code, 403)

    def test_laporan_hanya_menghitung_pembayaran_disetujui(self):
        import re
        bulan = date.today().strftime("%Y-%m")
        ambil = lambda: re.search(r"Total Diterima</small><strong>(.*?)</strong>", self.c.get(f"/laporan/?periode={bulan}").get_data(as_text=True)).group(1)
        self.masuk("nadya")
        sebelum = ambil()
        self.masuk("alesha")
        self.kirim(self.t1)  # masih menunggu verifikasi
        self.masuk("nadya")
        self.assertEqual(ambil(), sebelum)
        self.masuk("alya")
        pid = self.satu("SELECT id_pembayaran FROM pembayaran WHERE id_tagihan=?", (self.t1,))["id_pembayaran"]
        self.post(f"/pembayaran/{pid}/setujui")
        self.masuk("nadya")
        self.assertNotEqual(ambil(), sebelum)  # setelah disetujui baru dihitung


class TestGantiPassword(DasarTest):
    def test_alur_ganti_password(self):
        self.login("alesha")
        kasus = [({"lama": "salah", "baru": "PasswordBaru1", "konfirmasi": "PasswordBaru1"}, "Password lama salah"),
                 ({"lama": "123456", "baru": "pendek", "konfirmasi": "pendek"}, "minimal 8 karakter"),
                 ({"lama": "123456", "baru": "PasswordBaru1", "konfirmasi": "beda"}, "tidak sama")]
        for d, pesan in kasus:
            self.assertIn(pesan, self.post("/akun/password", d).get_data(as_text=True), pesan)
        self.assertEqual(self.post("/akun/password", {"lama": "123456", "baru": "PasswordBaru1", "konfirmasi": "PasswordBaru1"}).status_code, 302)
        self.post("/logout")
        self.assertIn("salah", self.login("alesha", "123456").get_data(as_text=True))
        self.assertEqual(self.login("alesha", "PasswordBaru1").status_code, 302)

    def test_harus_login(self):
        self.assertEqual(self.c.get("/akun/password").status_code, 302)


class TestSiapkanAkun(DasarTest):
    """Logika pembuatan akun (src/skema.py) diuji pada SQLite sementara; bagian ALTER TABLE hanya untuk MySQL."""

    def jalan(self, atur_semua):
        from src import skema
        cur = Kursor(self.raw.cursor())
        hasil = skema.siapkan_akun(cur, atur_semua)
        self.raw.commit()
        return hasil

    def test_semua_penghuni_aktif_punya_akun_terhubung(self):
        self.jalan(True)
        sisa = self.satu("SELECT COUNT(*) AS n FROM penghuni WHERE status_penghuni='aktif' AND id_pengguna IS NULL")["n"]
        self.assertEqual(sisa, 0)
        usernames = [r["username"] for r in self.raw.execute("SELECT username FROM pengguna").fetchall()]
        for u in ("alesha", "keisha", "nadira", "almira", "zahra", "alya", "nadya"):
            self.assertIn(u, usernames)

    def test_login_dengan_password_awal(self):
        self.jalan(True)
        for u, pw, tujuan in (("alya", "Admin@123", "/dashboard"), ("nadya", "Pemilik@123", "/dashboard"),
                              ("alesha", "Kos@A01", "/saya"), ("keisha", "Kos@A02", "/saya"), ("nadira", "Kos@A03", "/saya"),
                              ("almira", "Kos@A04", "/saya"), ("zahra", "Kos@A05", "/saya")):
            self.c.post("/logout", data={"_csrf": self.token()})
            self.assertEqual(self.login(u, pw).status_code, 302, u)
            r = self.c.get("/dashboard", follow_redirects=True)
            self.assertEqual(r.status_code, 200, u)
            self.assertIn("Beranda Saya" if tujuan == "/saya" else "Dashboard", r.get_data(as_text=True), u)

    def test_password_lama_tidak_berlaku_setelah_diatur(self):
        self.jalan(True)
        self.assertIn("salah", self.login("alya", "123456").get_data(as_text=True))
        self.assertTrue(self.satu("SELECT password FROM pengguna WHERE username='alya'")["password"].startswith("pbkdf2:"))

    def test_tiap_penghuni_melihat_kamarnya_sendiri(self):
        self.jalan(True)
        self.login("zahra", "Kos@A05")
        t = self.c.get("/saya/").get_data(as_text=True)
        self.assertIn("A05", t)
        self.assertNotIn("A01", t)
        self.assertNotIn("Alesha", t)

    def test_ulang_tanpa_reset_tidak_mengubah_password(self):
        self.jalan(True)
        self.raw.execute("UPDATE pengguna SET password='tetap' WHERE username='zahra'")
        hasil = self.jalan(False)
        self.assertEqual(self.satu("SELECT password FROM pengguna WHERE username='zahra'")["password"], "tetap")
        self.assertTrue(all(r[3] == "(tidak diubah)" for r in hasil))

    def test_reset_mengembalikan_password_awal(self):
        self.jalan(True)
        self.raw.execute("UPDATE pengguna SET password='rusak' WHERE username='zahra'")
        self.jalan(True)
        self.assertEqual(self.login("zahra", "Kos@A05").status_code, 302)


def kartu(html, label):
    """Nilai kartu dashboard/laporan berdasarkan labelnya."""
    import re
    return re.search(r"<small>" + re.escape(label) + r"</small><strong>(.*?)</strong>", html).group(1)


class TestPencarianFilter(DasarTest):
    def setUp(self):
        super().setUp()
        self.login()
        self.raw.execute("UPDATE penghuni SET status_penghuni='tidak aktif' WHERE id_penghuni=5")
        self.raw.execute("INSERT INTO tagihan (id_penghuni,periode,jumlah_tagihan,tanggal_tagihan,tanggal_jatuh_tempo,status_tagihan) VALUES (1,'Januari 2020',700000,'2020-01-01','2020-01-10','belum dibayar')")
        self.raw.commit()

    def teks(self, url):
        return self.c.get(url).get_data(as_text=True)

    def test_cari_penghuni(self):
        t = self.teks("/penghuni/?q=zahra")
        self.assertIn("Zahra Kalista", t)
        self.assertNotIn("Keisha Anindya", t)
        self.assertIn("Keisha Anindya", self.teks("/penghuni/?q=A02"))  # cari berdasarkan nomor kamar
        self.assertIn("Tidak ada penghuni yang sesuai", self.teks("/penghuni/?q=tidakada"))

    def test_filter_status_penghuni(self):
        t = self.teks("/penghuni/?status=tidak aktif")
        self.assertIn("Zahra Kalista", t)
        self.assertNotIn("Alesha Naurah", t)

    def test_filter_kamar(self):
        self.raw.execute("UPDATE kamar SET status_kamar='tersedia' WHERE nomor_kamar='A03'")
        t = self.teks("/kamar/?status=tersedia")
        self.assertIn("A03", t)
        self.assertNotIn("A01", t)
        self.assertIn("A05", self.teks("/kamar/?q=AC"))  # cari fasilitas

    def test_filter_tagihan(self):
        self.assertIn("<td>Januari 2020</td>", self.teks("/tagihan/?status=lewat"))
        self.assertNotIn("<td>Oktober 2026</td>", self.teks("/tagihan/?status=lewat"))
        lunas = self.teks("/tagihan/?status=lunas")
        self.assertIn("<td>Oktober 2026</td>", lunas)
        self.assertNotIn("<td>Januari 2020</td>", lunas)
        self.assertIn("Keisha Anindya", self.teks("/tagihan/?periode=September 2026&q=keisha"))
        self.assertNotIn("Alesha Naurah", self.teks("/tagihan/?periode=September 2026&q=keisha"))
        self.assertIn("<td>Januari 2020</td>", self.teks("/tagihan/?status=belum dibayar"))

    def test_filter_tagihan_menunggu_verifikasi(self):
        self.raw.execute("INSERT INTO pembayaran (id_tagihan,tanggal_pembayaran,jumlah_bayar,metode_pembayaran,status_verifikasi) VALUES (51,'2026-10-01',700000,'transfer','menunggu')")
        tid = self.satu("SELECT id_tagihan FROM tagihan WHERE periode='Januari 2020'")["id_tagihan"]
        self.raw.execute("UPDATE pembayaran SET id_tagihan=? WHERE id_pembayaran=(SELECT MAX(id_pembayaran) FROM pembayaran)", (tid,))
        self.assertIn("<td>Januari 2020</td>", self.teks("/tagihan/?status=menunggu"))

    def test_filter_pembayaran(self):
        self.assertIn("Zahra Kalista", self.teks("/pembayaran/?q=zahra"))
        self.assertNotIn("Keisha", self.teks("/pembayaran/?q=zahra"))
        self.assertIn("Tidak ada pembayaran", self.teks("/pembayaran/?status=menunggu"))
        self.assertIn("Alesha Naurah", self.teks("/pembayaran/?dari=2026-10-01&sampai=2026-10-31"))
        self.assertIn("Tidak ada pembayaran", self.teks("/pembayaran/?dari=2027-01-01"))
        self.assertEqual(self.c.get("/pembayaran/?dari=ngawur").status_code, 200)  # tanggal tidak valid diabaikan

    def test_pemilik_dapat_mencari_tetapi_tidak_mengubah(self):
        self.post("/logout")
        self.login("nadya")
        self.assertIn("Zahra Kalista", self.teks("/penghuni/?q=zahra"))
        self.assertEqual(self.c.get("/tagihan/massal").status_code, 403)


class TestTagihanBulanan(DasarTest):
    def setUp(self):
        super().setUp()
        self.login()

    def buat(self, periode="Desember 2026", jt="2026-12-10"):
        return self.post("/tagihan/massal", {"periode": periode, "jatuh_tempo": jt}, follow_redirects=True)

    def test_membuat_tagihan_semua_penghuni_aktif_sesuai_harga_kamar(self):
        self.raw.execute("UPDATE penghuni SET status_penghuni='tidak aktif' WHERE id_penghuni=5")
        r = self.buat()
        self.assertIn("4 tagihan Desember 2026 berhasil dibuat", r.get_data(as_text=True))
        harga = {r["id_penghuni"]: int(r["jumlah_tagihan"]) for r in self.raw.execute("SELECT id_penghuni, jumlah_tagihan FROM tagihan WHERE periode='Desember 2026'").fetchall()}
        self.assertEqual(harga, {1: 700000, 2: 700000, 3: 750000, 4: 750000})  # nominal dari harga sewa kamar

    def test_dijalankan_dua_kali_tidak_menggandakan(self):
        self.buat()
        self.assertIn("0 tagihan Desember 2026 berhasil dibuat; 5 dilewati", self.buat().get_data(as_text=True))
        self.assertEqual(self.satu("SELECT COUNT(*) AS n FROM tagihan WHERE periode='Desember 2026'")["n"], 5)

    def test_validasi(self):
        t = self.post("/tagihan/massal", {"periode": "", "jatuh_tempo": ""}).get_data(as_text=True)
        self.assertIn("Periode wajib", t)
        self.assertIn("jatuh tempo wajib", t)

    def test_hanya_admin(self):
        self.post("/logout")
        self.login("alesha")
        self.assertEqual(self.post("/tagihan/massal", {"periode": "X", "jatuh_tempo": "2026-12-10"}).status_code, 403)


class TestDashboardDanLaporan(DasarTest):
    def setUp(self):
        super().setUp()
        self.login()

    def test_dashboard_berubah_mengikuti_data(self):
        t0 = self.c.get("/dashboard").get_data(as_text=True)
        self.assertEqual(kartu(t0, "Tagihan Belum Dibayar"), "0")
        self.post("/tagihan/tambah", {"id_penghuni": "1", "periode": "Januari 2020", "jumlah": "700000", "jatuh_tempo": "2020-01-10"})
        t1 = self.c.get("/dashboard").get_data(as_text=True)
        self.assertEqual(kartu(t1, "Tagihan Belum Dibayar"), "1")
        self.assertEqual(kartu(t1, "Lewat Jatuh Tempo"), "1")
        self.assertIn("Rp 700.000", t1)
        self.assertIn("Lewat jatuh tempo", t1)

    def test_dashboard_pembayaran_terbaru_dan_kamar_tersedia(self):
        self.raw.execute("UPDATE kamar SET status_kamar='tersedia' WHERE nomor_kamar='A03'")
        t = self.c.get("/dashboard").get_data(as_text=True)
        self.assertEqual(kartu(t, "Kamar Tersedia"), "1 dari 5")
        self.assertIn("Pembayaran Terbaru", t)
        self.assertIn("Zahra Kalista", t)

    def test_laporan_ringkasan_dan_tunggakan(self):
        self.post("/tagihan/tambah", {"id_penghuni": "2", "periode": "Okt 2026 (tambahan)", "jumlah": "500000", "jatuh_tempo": "2026-10-20"})
        t = self.c.get("/laporan/?periode=2026-10").get_data(as_text=True)
        self.assertIn("Oktober 2026", t)
        self.assertEqual(kartu(t, "Total Diterima"), "Rp 3.700.000")
        self.assertEqual(kartu(t, "Jumlah Pembayaran"), "5")
        self.assertIn("Penerimaan per Metode", t)
        self.assertIn("Transfer", t)
        self.assertIn("Tunggakan sampai akhir periode", t)
        self.assertIn("Keisha Anindya", t.split("Tunggakan sampai akhir periode")[1])
        self.assertIn("Rp 500.000", t)
        self.assertIn("window.print()", t)

    def test_laporan_hanya_pembayaran_disetujui(self):
        self.raw.execute("INSERT INTO pembayaran (id_tagihan,tanggal_pembayaran,jumlah_bayar,metode_pembayaran,status_verifikasi) VALUES (1,'2026-10-15',999000,'tunai','ditolak')")
        t = self.c.get("/laporan/?periode=2026-10").get_data(as_text=True)
        self.assertEqual(kartu(t, "Total Diterima"), "Rp 3.700.000")
        self.assertNotIn("999.000", t)


class TestEndToEnd(DasarTest):
    """Skenario utama Kegiatan 8: dari login sampai data muncul di dashboard dan laporan."""

    def test_skenario_tagihan_hingga_laporan(self):
        import re
        bulan = date.today().strftime("%Y-%m")
        masuk = lambda u: (self.post("/logout"), self.login(u))
        # 1-2. Admin login, melihat dashboard awal
        self.assertEqual(self.login().status_code, 302)
        d0 = self.c.get("/dashboard").get_data(as_text=True)
        pemasukan0 = kartu(d0, "Pemasukan " + re.search(r"Pemasukan (.*?)</small>", d0).group(1))
        l0 = kartu(self.c.get(f"/laporan/?periode={bulan}").get_data(as_text=True), "Jumlah Pembayaran")
        # 3. Admin membuat tagihan bulanan untuk semua penghuni aktif
        self.post("/tagihan/massal", {"periode": "Desember 2026", "jatuh_tempo": "2099-12-10"})
        d1 = self.c.get("/dashboard").get_data(as_text=True)
        self.assertEqual(kartu(d1, "Tagihan Belum Dibayar"), "5")
        # 4. Penghuni login dan melihat tagihannya sendiri
        masuk("alesha")
        saya = self.c.get("/saya/").get_data(as_text=True)
        self.assertIn("Desember 2026", saya)
        tid = self.satu("SELECT id_tagihan FROM tagihan WHERE id_penghuni=1 AND periode='Desember 2026'")["id_tagihan"]
        # 5. Penghuni membayar dengan bukti -> menunggu verifikasi
        r = self.post(f"/saya/bayar/{tid}", {"metode": "transfer", "jumlah": "700000", "tanggal": date.today().isoformat(),
                                             "bukti": (io.BytesIO(JPG), "bukti.jpg")}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 302)
        self.assertIn("Menunggu", self.c.get("/saya/").get_data(as_text=True))
        # 6. Admin melihat antrean verifikasi dan menyetujui
        masuk("alya")
        d2 = self.c.get("/dashboard").get_data(as_text=True)
        self.assertEqual(kartu(d2, "Menunggu Verifikasi"), "1")
        pid = self.satu("SELECT id_pembayaran FROM pembayaran WHERE id_tagihan=?", (tid,))["id_pembayaran"]
        self.assertEqual(self.post(f"/pembayaran/{pid}/setujui").status_code, 302)
        # 7. Data masuk database dan muncul pada daftar tagihan (filter lunas)
        self.assertEqual(self.satu("SELECT status_tagihan FROM tagihan WHERE id_tagihan=?", (tid,))["status_tagihan"], "lunas")
        self.assertIn("Alesha Naurah", self.c.get("/tagihan/?status=lunas&periode=Desember 2026").get_data(as_text=True))
        # 8. Dashboard berubah
        d3 = self.c.get("/dashboard").get_data(as_text=True)
        self.assertEqual(kartu(d3, "Tagihan Belum Dibayar"), "4")
        self.assertEqual(kartu(d3, "Menunggu Verifikasi"), "0")
        self.assertNotEqual(kartu(d3, "Pemasukan " + re.search(r"Pemasukan (.*?)</small>", d3).group(1)), pemasukan0)
        # 9. Data muncul pada laporan
        lap = self.c.get(f"/laporan/?periode={bulan}").get_data(as_text=True)
        self.assertEqual(int(kartu(lap, "Jumlah Pembayaran")), int(l0) + 1)
        self.assertIn("Alesha Naurah", lap)
        # 10. Pemilik dapat melihat hasilnya tetapi tidak dapat mengubah
        masuk("nadya")
        self.assertIn("Alesha Naurah", self.c.get(f"/laporan/?periode={bulan}").get_data(as_text=True))
        self.assertEqual(self.c.post(f"/pembayaran/{pid}/tolak", data={"_csrf": self.token(), "catatan": "x"}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
