"""Menjalankan test case Modul 9 satu per satu dan mencatat hasil (PASS/FAIL) beserta actual result.
Jalankan:  python -m tests.modul9_runner            (hasil juga disimpan ke tests/hasil_modul9.json)"""
import io
import json
import sys
import warnings
from datetime import date

from tests.test_app import DasarTest

JPG = b"\xff\xd8\xff\xe0" + b"data-gambar"
HAS = []


def tc(id_, ts, jenis, masukan, harapan):
    def deco(f):
        HAS.append((id_, ts, jenis, masukan, harapan, f.__name__))
        return f
    return deco


class Uji(DasarTest):
    def runTest(self):
        pass

    def teks(self, url, **kw):
        return self.c.get(url, **kw).get_data(as_text=True)

    def keluar_masuk(self, u):
        self.post("/logout")
        self.login(u)

    def tagihan_nov(self, pid="1", periode="November 2026"):
        self.login()
        self.post("/tagihan/tambah", {"id_penghuni": pid, "periode": periode, "jumlah": "700000", "jatuh_tempo": "2026-11-10"})
        return self.satu("SELECT id_tagihan FROM tagihan WHERE id_penghuni=? AND periode=?", (pid, periode))["id_tagihan"]

    def kirim(self, tid, metode="transfer", jumlah="700000", isi=JPG, nama="bukti.jpg"):
        d = {"metode": metode, "jumlah": jumlah, "tanggal": date.today().isoformat()}
        if isi is not None:
            d["bukti"] = (io.BytesIO(isi), nama)
        return self.post(f"/saya/bayar/{tid}", d, content_type="multipart/form-data")

    # ---------------- TS-01 Login ----------------
    @tc("TC-01", "TS-01", "Positive", "Username alya dan password benar", "Masuk ke dashboard")
    def tc01(self):
        r = self.login()
        ok = r.status_code == 302 and "Dashboard" in self.teks("/dashboard")
        return ok, "Dashboard tampil setelah login" if ok else "Tidak berhasil masuk dashboard"

    @tc("TC-02", "TS-01", "Negative", "Username alya, password salah", "Ditolak dengan pesan error")
    def tc02(self):
        r = self.login(pw="salah")
        ok = r.status_code == 200 and "Username atau password salah." in r.get_data(as_text=True)
        return ok, "Pesan \u201cUsername atau password salah.\u201d tampil" if ok else "Login tidak ditolak dengan benar"

    @tc("TC-03", "TS-01", "Negative", "Membuka /kamar/ tanpa login", "Dialihkan ke halaman login")
    def tc03(self):
        r = self.c.get("/kamar/")
        ok = r.status_code == 302 and "/login" in r.headers["Location"]
        return ok, "Dialihkan ke /login" if ok else f"Status {r.status_code}"

    # ---------------- TS-02 Data kamar ----------------
    @tc("TC-04", "TS-02", "Positive", "Tambah kamar A06, harga 800000", "Tersimpan dengan status Tersedia")
    def tc04(self):
        self.login()
        r = self.post("/kamar/tambah", {"nomor_kamar": "A06", "harga_sewa": "800000", "fasilitas": "Kasur"})
        b = self.satu("SELECT status_kamar FROM kamar WHERE nomor_kamar='A06'")
        ok = r.status_code == 302 and b and b["status_kamar"] == "tersedia"
        return bool(ok), "Kamar A06 tersimpan, status tersedia" if ok else "Kamar tidak tersimpan"

    @tc("TC-05", "TS-02", "Boundary", "Harga sewa 99999 (batas bawah \u2212 1)", "Ditolak (minimal Rp 100.000)")
    def tc05(self):
        self.login()
        r = self.post("/kamar/tambah", {"nomor_kamar": "A07", "harga_sewa": "99999"})
        ok = "minimal Rp 100.000" in r.get_data(as_text=True) and not self.satu("SELECT 1 FROM kamar WHERE nomor_kamar='A07'")
        return ok, "Ditolak dengan pesan harga minimal" if ok else "Harga di bawah batas diterima"

    @tc("TC-06", "TS-02", "Boundary", "Harga sewa 100000 (tepat batas bawah)", "Diterima")
    def tc06(self):
        self.login()
        r = self.post("/kamar/tambah", {"nomor_kamar": "A07", "harga_sewa": "100000"})
        ok = r.status_code == 302 and bool(self.satu("SELECT 1 FROM kamar WHERE nomor_kamar='A07'"))
        return ok, "Kamar A07 tersimpan" if ok else "Harga batas bawah ditolak"

    @tc("TC-07", "TS-02", "Negative", "Nomor kamar A01 (sudah ada)", "Ditolak karena duplikat")
    def tc07(self):
        self.login()
        r = self.post("/kamar/tambah", {"nomor_kamar": "A01", "harga_sewa": "700000"})
        ok = "sudah digunakan" in r.get_data(as_text=True)
        return ok, "Pesan \u201cNomor kamar A01 sudah digunakan.\u201d" if ok else "Duplikat diterima"

    @tc("TC-08", "TS-02", "Negative", "Hapus kamar A01 yang memiliki penghuni", "Ditolak (BR-06)")
    def tc08(self):
        self.login()
        r = self.post("/kamar/1/hapus", follow_redirects=True)
        ok = "tidak dapat dihapus" in r.get_data(as_text=True) and bool(self.satu("SELECT 1 FROM kamar WHERE id_kamar=1"))
        return ok, "Ditolak, kamar A01 tetap ada" if ok else "Kamar berpenghuni terhapus"

    # ---------------- TS-03 Data penghuni ----------------
    @tc("TC-09", "TS-03", "Positive", "Tambah penghuni valid ke kamar A06", "Tersimpan; kamar A06 menjadi Terisi")
    def tc09(self):
        self.login()
        self.post("/kamar/tambah", {"nomor_kamar": "A06", "harga_sewa": "800000"})
        k = self.satu("SELECT id_kamar FROM kamar WHERE nomor_kamar='A06'")["id_kamar"]
        r = self.post("/penghuni/tambah", {"nama": "Citra Maharani", "no_hp": "081234567899", "id_kamar": str(k),
                                           "alamat_asal": "Jember", "tanggal_masuk": "2026-10-01", "status_penghuni": "aktif"})
        st = self.satu("SELECT status_kamar FROM kamar WHERE id_kamar=?", (k,))["status_kamar"]
        ok = r.status_code == 302 and st == "terisi"
        return ok, f"Penghuni tersimpan, status kamar {st}" if r.status_code == 302 else "Penghuni tidak tersimpan"

    @tc("TC-10", "TS-03", "Boundary", "No. HP 8 digit (batas minimal 9)", "Ditolak")
    def tc10(self):
        self.login()
        r = self.post("/penghuni/tambah", {"nama": "Dina", "no_hp": "08123456", "id_kamar": "1", "tanggal_masuk": "2026-10-01", "status_penghuni": "aktif"})
        ok = "9 sampai 14 digit" in r.get_data(as_text=True)
        return ok, "Pesan \u201cNo. HP harus berupa angka, 9 sampai 14 digit.\u201d" if ok else "No. HP 8 digit diterima"

    # ---------------- TS-04 Tagihan ----------------
    @tc("TC-11", "TS-04", "Positive", "Buat tagihan bulanan Desember 2026", "Satu tagihan per penghuni aktif, nominal = harga kamar")
    def tc11(self):
        self.login()
        self.post("/tagihan/massal", {"periode": "Desember 2026", "jatuh_tempo": "2026-12-10"})
        h = {r["id_penghuni"]: int(r["jumlah_tagihan"]) for r in self.raw.execute("SELECT id_penghuni, jumlah_tagihan FROM tagihan WHERE periode='Desember 2026'").fetchall()}
        ok = h == {1: 700000, 2: 700000, 3: 750000, 4: 750000, 5: 800000}
        return ok, "5 tagihan dibuat dengan nominal sesuai harga kamar" if ok else f"Hasil: {h}"

    @tc("TC-12", "TS-04", "Negative", "Tagihan periode Oktober 2026 untuk penghuni 1 (sudah ada)", "Ditolak (BR-02)")
    def tc12(self):
        self.login()
        r = self.post("/tagihan/tambah", {"id_penghuni": "1", "periode": "oktober 2026", "jumlah": "700000", "jatuh_tempo": "2026-10-10"})
        ok = "sudah ada" in r.get_data(as_text=True)
        return ok, "Pesan \u201cTagihan periode ... sudah ada.\u201d" if ok else "Tagihan ganda diterima"

    # ---------------- TS-05 Pembayaran dan verifikasi ----------------
    @tc("TC-13", "TS-05", "Positive", "Penghuni kirim pembayaran: transfer, Rp 700.000, bukti JPG", "Status Menunggu; tagihan belum lunas")
    def tc13(self):
        tid = self.tagihan_nov()
        self.keluar_masuk("alesha")
        r = self.kirim(tid)
        b = self.satu("SELECT status_verifikasi FROM pembayaran WHERE id_tagihan=?", (tid,))
        t = self.satu("SELECT status_tagihan FROM tagihan WHERE id_tagihan=?", (tid,))["status_tagihan"]
        ok = r.status_code == 302 and b and b["status_verifikasi"] == "menunggu" and t == "belum dibayar"
        return bool(ok), "Pembayaran menunggu verifikasi, tagihan belum lunas" if ok else "Alur pembayaran penghuni gagal"

    @tc("TC-14", "TS-05", "Negative", "Jumlah bayar 500000 untuk tagihan 700000", "Ditolak (BR-03)")
    def tc14(self):
        tid = self.tagihan_nov()
        self.keluar_masuk("alesha")
        ok = "harus sama dengan jumlah tagihan" in self.kirim(tid, jumlah="500000").get_data(as_text=True)
        return ok, "Pesan jumlah harus sama dengan tagihan" if ok else "Jumlah berbeda diterima"

    @tc("TC-15", "TS-05", "Negative", "Transfer tanpa mengunggah bukti", "Ditolak (BR-05)")
    def tc15(self):
        tid = self.tagihan_nov()
        self.keluar_masuk("alesha")
        ok = "wajib diunggah" in self.kirim(tid, isi=None).get_data(as_text=True)
        return ok, "Pesan bukti wajib diunggah" if ok else "Pembayaran tanpa bukti diterima"

    @tc("TC-16", "TS-05", "Positive", "Admin menyetujui pembayaran penghuni", "Pembayaran disetujui, tagihan Lunas, admin tercatat")
    def tc16(self):
        tid = self.tagihan_nov()
        self.keluar_masuk("alesha")
        self.kirim(tid)
        self.keluar_masuk("alya")
        pid = self.satu("SELECT id_pembayaran FROM pembayaran WHERE id_tagihan=?", (tid,))["id_pembayaran"]
        self.post(f"/pembayaran/{pid}/setujui")
        b = self.satu("SELECT status_verifikasi, diverifikasi_oleh FROM pembayaran WHERE id_pembayaran=?", (pid,))
        t = self.satu("SELECT status_tagihan FROM tagihan WHERE id_tagihan=?", (tid,))["status_tagihan"]
        ok = b["status_verifikasi"] == "disetujui" and b["diverifikasi_oleh"] == 1 and t == "lunas"
        return ok, "Disetujui oleh admin, tagihan lunas" if ok else f"Status {b['status_verifikasi']} / tagihan {t}"

    @tc("TC-17", "TS-08", "Negative", "Penghuni membuka halaman pengelola dan tagihan penghuni lain", "Ditolak (403 / 404)")
    def tc17(self):
        tid = self.tagihan_nov(pid="2")
        self.keluar_masuk("alesha")
        kode = [self.c.get(u).status_code for u in ("/kamar/", "/penghuni/", "/laporan/", "/pembayaran/verifikasi")]
        lain = self.c.get(f"/saya/bayar/{tid}").status_code
        ok = kode == [403] * 4 and lain == 404
        return ok, f"Halaman pengelola {kode}, tagihan orang lain {lain}" if not ok else "Semua ditolak (403 dan 404)"

    # ---------------- TS-06, TS-07 Dashboard dan laporan ----------------
    @tc("TC-18", "TS-06", "Positive", "Membuat satu tagihan lewat jatuh tempo lalu membuka dashboard", "Tagihan Belum Dibayar dan Lewat Jatuh Tempo = 1")
    def tc18(self):
        import re
        self.login()
        self.post("/tagihan/tambah", {"id_penghuni": "1", "periode": "Januari 2020", "jumlah": "700000", "jatuh_tempo": "2020-01-10"})
        t = self.teks("/dashboard")
        ambil = lambda lab: re.search(r"<small>" + lab + r"</small><strong>(.*?)</strong>", t).group(1)
        n = self.satu("SELECT COUNT(*) AS n FROM tagihan WHERE status_tagihan='belum dibayar'")["n"]
        ok = ambil("Tagihan Belum Dibayar") == str(n) == ambil("Lewat Jatuh Tempo") == "1"
        return ok, "Dashboard menampilkan 1 sesuai database" if ok else "Angka dashboard tidak sesuai database"

    @tc("TC-19", "TS-07", "Positive", "Pembayaran menunggu verifikasi lalu laporan bulan berjalan", "Pembayaran menunggu tidak dihitung; setelah disetujui dihitung")
    def tc19(self):
        import re
        bln = date.today().strftime("%Y-%m")
        total = lambda: re.search(r"Total Diterima</small><strong>(.*?)</strong>", self.teks(f"/laporan/?periode={bln}")).group(1)
        tid = self.tagihan_nov()
        awal = total()
        self.keluar_masuk("alesha")
        self.kirim(tid)
        self.keluar_masuk("alya")
        saat = total()
        pid = self.satu("SELECT id_pembayaran FROM pembayaran WHERE id_tagihan=?", (tid,))["id_pembayaran"]
        self.post(f"/pembayaran/{pid}/setujui")
        akhir = total()
        ok = awal == saat and akhir != awal
        return ok, f"Awal {awal}, menunggu {saat}, disetujui {akhir}"

    # ---------------- TS-09 End-to-end ----------------
    @tc("TC-20", "TS-09", "Positive", "Tagihan bulanan \u2192 penghuni bayar \u2192 admin setujui \u2192 dashboard \u2192 laporan", "Seluruh alur berjalan dan data muncul di dashboard dan laporan")
    def tc20(self):
        import re
        bln = date.today().strftime("%Y-%m")
        self.login()
        self.post("/tagihan/massal", {"periode": "Desember 2026", "jatuh_tempo": "2099-12-10"})
        tid = self.satu("SELECT id_tagihan FROM tagihan WHERE id_penghuni=1 AND periode='Desember 2026'")["id_tagihan"]
        self.keluar_masuk("alesha")
        self.kirim(tid)
        self.keluar_masuk("alya")
        pid = self.satu("SELECT id_pembayaran FROM pembayaran WHERE id_tagihan=?", (tid,))["id_pembayaran"]
        self.post(f"/pembayaran/{pid}/setujui")
        dash = self.teks("/dashboard")
        belum = re.search(r"<small>Tagihan Belum Dibayar</small><strong>(.*?)</strong>", dash).group(1)
        lap = self.teks(f"/laporan/?periode={bln}")
        ok = belum == "4" and "Alesha Naurah" in lap and "Alesha Naurah" in self.teks("/tagihan/?status=lunas&periode=Desember 2026")
        return ok, "Alur lengkap berjalan; dashboard dan laporan terbarui" if ok else f"Belum dibayar={belum}"

    # ---------------- Test case yang menemukan bug ----------------
    @tc("TC-21", "TS-02", "Negative", "Harga sewa ditulis dengan desimal: 700.000,50", "Ditolak karena format tidak valid")
    def tc21(self):
        self.login()
        r = self.post("/kamar/tambah", {"nomor_kamar": "A08", "harga_sewa": "700.000,50"})
        row = self.satu("SELECT harga_sewa FROM kamar WHERE nomor_kamar='A08'")
        if row:
            return False, f"Diterima dan tersimpan sebagai Rp {int(row['harga_sewa']):,}".replace(",", ".")
        return r.status_code == 200, "Ditolak dengan pesan format harga"

    @tc("TC-22", "TS-05", "Negative", "Admin mencatat pembayaran tunai bertanggal 01-01-2999", "Ditolak karena tanggal melewati hari ini")
    def tc22(self):
        tid = self.tagihan_nov()
        r = self.post(f"/pembayaran/bayar/{tid}", {"metode": "tunai", "jumlah": "700000", "tanggal": "2999-01-01"},
                      content_type="multipart/form-data")
        if r.status_code == 302:
            return False, "Diterima dan dilanjutkan ke halaman konfirmasi"
        return "tidak boleh melewati hari ini" in r.get_data(as_text=True), "Ditolak dengan pesan tanggal"

    @tc("TC-23", "TS-04", "Boundary", "Periode 20 karakter (batas kolom) dan 21 karakter", "20 karakter diterima, 21 karakter ditolak")
    def tc23(self):
        self.login()
        d = lambda p: {"id_penghuni": "1", "periode": p, "jumlah": "700000", "jatuh_tempo": "2027-01-10"}
        r20 = self.post("/tagihan/tambah", d("Januari 2027 Reguler"))
        r21 = self.post("/tagihan/tambah", d("Januari 2027 Reguler!"))
        if r21.status_code == 302:
            return False, "Periode 21 karakter diterima (melebihi batas VARCHAR(20))"
        return r20.status_code == 302 and "maksimal 20" in r21.get_data(as_text=True), "20 diterima, 21 ditolak"


def jalankan():
    warnings.simplefilter("ignore")
    hasil = []
    for id_, ts, jenis, masukan, harapan, nama in HAS:
        t = Uji()
        t.setUp()
        try:
            ok, aktual = getattr(t, nama)()
        except Exception as e:  # kesalahan tak terduga dianggap FAIL
            ok, aktual = False, f"Error: {type(e).__name__}: {e}"
        finally:
            t.tearDown()
        hasil.append({"id": id_, "ts": ts, "jenis": jenis, "input": masukan, "expected": harapan,
                      "actual": aktual, "status": "PASS" if ok else "FAIL"})
    return hasil


if __name__ == "__main__":
    h = jalankan()
    for r in h:
        print(f"{r['id']} [{r['jenis']:<8}] {r['status']}  {r['actual']}")
    print(f"\nPASS: {sum(r['status']=='PASS' for r in h)}  FAIL: {sum(r['status']=='FAIL' for r in h)}")
    out = sys.argv[1] if len(sys.argv) > 1 else "tests/hasil_modul9.json"
    json.dump(h, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
