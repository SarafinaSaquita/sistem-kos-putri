-- Skema REFERENSI hasil rancangan Modul 5 (ERD: pengguna, kamar, penghuni, tagihan, pembayaran).
-- Aplikasi memakai database db_pengelolaan_kos yang SUDAH dibuat di HeidiSQL pada Modul 5.
-- Jalankan file ini hanya jika ingin membuat ulang database dari nol (mis. di komputer lain).
-- Untuk database Modul 5 yang sudah ada, cukup jalankan: python database/siapkan_akun.py (menambah kolom + membuat akun).
-- Nilai ENUM di bawah mengikuti data contoh Modul 5; sesuaikan bila di HeidiSQL Anda berbeda.

CREATE DATABASE IF NOT EXISTS db_pengelolaan_kos CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE db_pengelolaan_kos;

CREATE TABLE IF NOT EXISTS pengguna (
  id_pengguna INT AUTO_INCREMENT PRIMARY KEY,
  nama        VARCHAR(100) NOT NULL,
  username    VARCHAR(50)  NOT NULL UNIQUE,
  password    VARCHAR(255) NOT NULL,            -- cukup panjang untuk hash
  role        ENUM('admin','pemilik','penghuni') NOT NULL,
  no_hp       VARCHAR(15)  NULL,
  email       VARCHAR(100) NULL
);

CREATE TABLE IF NOT EXISTS kamar (
  id_kamar     INT AUTO_INCREMENT PRIMARY KEY,
  nomor_kamar  VARCHAR(10)   NOT NULL UNIQUE,
  harga_sewa   DECIMAL(12,2) NOT NULL,
  status_kamar ENUM('tersedia','terisi') NOT NULL,
  fasilitas    TEXT NULL
);

CREATE TABLE IF NOT EXISTS penghuni (
  id_penghuni     INT AUTO_INCREMENT PRIMARY KEY,
  id_kamar        INT NOT NULL,
  nama            VARCHAR(100) NOT NULL,
  no_hp           VARCHAR(15)  NOT NULL,
  alamat_asal     TEXT NULL,
  tanggal_masuk   DATE NOT NULL,
  status_penghuni ENUM('aktif','tidak aktif') NOT NULL,
  id_pengguna     INT NULL UNIQUE,                  -- akun login penghuni (ditambahkan di Modul 7)
  CONSTRAINT fk_penghuni_pengguna FOREIGN KEY (id_pengguna) REFERENCES pengguna(id_pengguna)
    ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT fk_penghuni_kamar FOREIGN KEY (id_kamar) REFERENCES kamar(id_kamar)
    ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS tagihan (
  id_tagihan          INT AUTO_INCREMENT PRIMARY KEY,
  id_penghuni         INT NOT NULL,
  periode             VARCHAR(20)   NOT NULL,
  jumlah_tagihan      DECIMAL(12,2) NOT NULL,
  tanggal_tagihan     DATE NOT NULL,
  tanggal_jatuh_tempo DATE NOT NULL,
  status_tagihan      ENUM('belum dibayar','lunas') NOT NULL,
  CONSTRAINT fk_tagihan_penghuni FOREIGN KEY (id_penghuni) REFERENCES penghuni(id_penghuni)
    ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS pembayaran (
  id_pembayaran      INT AUTO_INCREMENT PRIMARY KEY,
  id_tagihan         INT NOT NULL,
  tanggal_pembayaran DATE NOT NULL,
  jumlah_bayar       DECIMAL(12,2) NOT NULL,
  metode_pembayaran  ENUM('tunai','transfer','e-wallet') NOT NULL,
  bukti_pembayaran   VARCHAR(255) NULL,
  status_verifikasi  ENUM('menunggu','disetujui','ditolak') NOT NULL,
  diverifikasi_oleh  INT NULL,                         -- admin yang memverifikasi (relasi Pengguna memverifikasi Pembayaran)
  catatan_verifikasi VARCHAR(255) NULL,
  tanggal_verifikasi DATE NULL,
  CONSTRAINT fk_pembayaran_verifikator FOREIGN KEY (diverifikasi_oleh) REFERENCES pengguna(id_pengguna)
    ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT fk_pembayaran_tagihan FOREIGN KEY (id_tagihan) REFERENCES tagihan(id_tagihan)
    ON DELETE RESTRICT ON UPDATE CASCADE
);

-- OPSIONAL (perbaikan yang disarankan): satu tagihan hanya boleh punya satu pembayaran (cardinality 1:1 di Modul 5).
-- ALTER TABLE pembayaran ADD CONSTRAINT uq_pembayaran_tagihan UNIQUE (id_tagihan);
