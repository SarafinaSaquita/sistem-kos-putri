# Sistem Informasi Manajemen Pengelolaan Kos Putri

Tema tampilan: burgundy (warna utama #800020, diatur pada public/static/style.css).

## Fitur
- Authentication: login, logout, session, proteksi halaman, role (admin, pemilik, penghuni), proteksi CSRF, ganti password
- Penghuni punya akun sendiri: melihat kamar dan tagihannya, mengirim pembayaran + bukti; admin menyetujui atau menolak
- CRUD Kamar dan Penghuni, pembuatan Tagihan
- Core module: **Melakukan Pembayaran** (form, konfirmasi, simpan dalam satu transaksi, status)
- Pencarian dan filter pada data kamar, penghuni, tagihan, dan pembayaran
- Pembuatan tagihan bulanan untuk semua penghuni aktif (nominal dari harga sewa kamar)
- Dashboard dari data aktual (indikator, tunggakan, pembayaran terbaru)
- Laporan pembayaran dan tunggakan per bulan: ringkasan, per metode, ekspor CSV, cetak
- Validasi input di server dan aturan bisnis (lihat tabel BR di laporan)

## Cara menjalankan (Windows + Laragon)
1. Nyalakan MySQL (Laragon: Start All). Pastikan database `db_pengelolaan_kos` dari Modul 5 ada di HeidiSQL.
2. Buka terminal di folder project, lalu:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. Sesuaikan `.env` (DB_USER, DB_PASSWORD) dengan MySQL Anda.
4. Jalankan: `python app.py` lalu buka http://127.0.0.1:5000
   Saat pertama kali dijalankan, aplikasi otomatis menambah kolom baru ke database Modul 5 (penghuni.id_pengguna,
   pembayaran.diverifikasi_oleh, catatan_verifikasi, tanggal_verifikasi), membuat akun semua penghuni aktif,
   dan mengatur akun admin/pemilik. Hasilnya dicetak di terminal. Cadangkan (export) database lewat HeidiSQL dulu.
   Untuk mengembalikan semua password ke password awal: `python database/siapkan_akun.py --reset`

## Akun awal (dibuat oleh siapkan_akun.py; segera ganti lewat menu Ganti Password)
| Role | Username | Password | Keterangan |
|---|---|---|---|
| Admin | alya | Admin@123 | mengelola semua data, memverifikasi pembayaran |
| Pemilik | nadya | Pemilik@123 | hanya melihat data dan laporan |
| Penghuni | alesha | Kos@A01 | Alesha Naurah, kamar A01 |
| Penghuni | keisha | Kos@A02 | Keisha Anindya, kamar A02 |
| Penghuni | nadira | Kos@A03 | Nadira Syafina, kamar A03 |
| Penghuni | almira | Kos@A04 | Almira Khairunnisa, kamar A04 |
| Penghuni | zahra | Kos@A05 | Zahra Kalista, kamar A05 |

Username penghuni = nama depan. Jalankan ulang skrip aman; tambahkan `--reset` untuk mengembalikan password ke awal.

## Hak akses per role
| Fitur | Admin | Pemilik | Penghuni |
|---|---|---|---|
| Dashboard, laporan, ekspor CSV | ya | ya | tidak |
| Lihat kamar, penghuni, tagihan, pembayaran (semua) | ya | ya (hanya lihat) | tidak |
| Tambah/ubah/hapus kamar dan penghuni, buat tagihan | ya | tidak | tidak |
| Catat pembayaran langsung (mis. tunai) | ya | tidak | tidak |
| Setujui/tolak pembayaran penghuni | ya | tidak | tidak |
| Lihat kamar dan tagihan sendiri, kirim pembayaran + bukti | tidak | tidak | ya (hanya miliknya) |
| Ganti password sendiri | ya | ya | ya |

## Alur pembayaran
Penghuni klik Bayar di Beranda Saya, isi metode (transfer/e-wallet), jumlah, tanggal, unggah bukti -> status **Menunggu**.
Admin membuka menu Verifikasi, memeriksa bukti, lalu **Setujui** (tagihan menjadi Lunas) atau **Tolak** (wajib alasan;
penghuni dapat mengirim ulang).

## Menjalankan pengujian otomatis
```
python -m unittest discover -s tests -t .
```
Pengujian memakai SQLite sementara sehingga tidak mengubah database Anda.

## Struktur
```
config/      konfigurasi (dibaca dari .env)
src/         models, controllers, views, security, validators
public/      static (css) dan uploads (bukti pembayaran)
database/    schema.sql (referensi dari Modul 5)
tests/       pengujian otomatis
```
Tambah Password:
from werkzeug.security import generate_password_hash
password = generate_password_hash("Dina123")
