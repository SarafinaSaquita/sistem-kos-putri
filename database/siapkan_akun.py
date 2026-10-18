"""Menyiapkan akun login untuk admin, pemilik, dan SEMUA penghuni pada database Modul 5.

Yang dilakukan skrip ini:
1. Menambah kolom baru bila belum ada:
   - penghuni.id_pengguna      -> menghubungkan penghuni dengan akun loginnya
   - pembayaran.diverifikasi_oleh, catatan_verifikasi, tanggal_verifikasi -> pencatatan verifikasi oleh admin
   - memastikan status_verifikasi memiliki nilai 'menunggu', 'disetujui', 'ditolak'
2. Membuat akun untuk setiap penghuni aktif (username = nama depan, password awal = Kos@<nomor kamar>)
   dan menghubungkannya ke data penghuni.
3. Mengatur akun admin (alya) dan pemilik (nadya).

Jalankan dari folder project:   python database/siapkan_akun.py
Jalankan ulang aman (tidak mengubah password yang sudah ada). Tambahkan --reset untuk mengembalikan semua
password akun ini ke password awal.
"""
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pymysql
from werkzeug.security import generate_password_hash
from config.config import Config

ADMIN = ("alya", "Alya Prameswari", "admin", "Admin@123")
PEMILIK = ("nadya", "Nadya Maharani", "pemilik", "Pemilik@123")


def kolom_ada(cur, tabel, kolom):
    cur.execute("""SELECT COUNT(*) AS n FROM information_schema.COLUMNS
                   WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s""", (Config.DB_NAME, tabel, kolom))
    return cur.fetchone()["n"] > 0


def migrasi(cur):
    """Return True jika ini migrasi pertama (kolom id_pengguna baru ditambahkan)."""
    pertama = not kolom_ada(cur, "penghuni", "id_pengguna")
    if pertama:
        cur.execute("""ALTER TABLE penghuni
                       ADD COLUMN id_pengguna INT NULL,
                       ADD UNIQUE KEY uq_penghuni_pengguna (id_pengguna),
                       ADD CONSTRAINT fk_penghuni_pengguna FOREIGN KEY (id_pengguna)
                           REFERENCES pengguna(id_pengguna) ON DELETE SET NULL ON UPDATE CASCADE""")
    if not kolom_ada(cur, "pembayaran", "diverifikasi_oleh"):
        cur.execute("""ALTER TABLE pembayaran
                       ADD COLUMN diverifikasi_oleh INT NULL,
                       ADD CONSTRAINT fk_pembayaran_verifikator FOREIGN KEY (diverifikasi_oleh)
                           REFERENCES pengguna(id_pengguna) ON DELETE SET NULL ON UPDATE CASCADE""")
    if not kolom_ada(cur, "pembayaran", "catatan_verifikasi"):
        cur.execute("ALTER TABLE pembayaran ADD COLUMN catatan_verifikasi VARCHAR(255) NULL")
    if not kolom_ada(cur, "pembayaran", "tanggal_verifikasi"):
        cur.execute("ALTER TABLE pembayaran ADD COLUMN tanggal_verifikasi DATE NULL")
    cur.execute("""SELECT COLUMN_TYPE AS tipe FROM information_schema.COLUMNS
                   WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'pembayaran' AND COLUMN_NAME = 'status_verifikasi'""",
                (Config.DB_NAME,))
    tipe = cur.fetchone()["tipe"]
    if not all(f"'{s}'" in tipe for s in ("menunggu", "disetujui", "ditolak")):
        cur.execute("ALTER TABLE pembayaran MODIFY status_verifikasi ENUM('menunggu','disetujui','ditolak') NOT NULL")
    return pertama


def username_dari_nama(cur, nama):
    dasar = unicodedata.normalize("NFKD", nama.split()[0]).encode("ascii", "ignore").decode().lower() or "penghuni"
    u, i = dasar, 2
    while True:
        cur.execute("SELECT 1 FROM pengguna WHERE username = %s", (u,))
        if not cur.fetchone():
            return u
        u, i = f"{dasar}{i}", i + 1


def akun(cur, username, nama, role, password, atur_password):
    """Buat akun bila belum ada; atur password hanya jika akun baru atau atur_password=True."""
    cur.execute("SELECT id_pengguna FROM pengguna WHERE username = %s", (username,))
    r = cur.fetchone()
    if r:
        if atur_password:
            cur.execute("UPDATE pengguna SET password = %s, role = %s WHERE id_pengguna = %s",
                        (generate_password_hash(password), role, r["id_pengguna"]))
        return r["id_pengguna"], atur_password
    cur.execute("INSERT INTO pengguna (nama, username, password, role) VALUES (%s, %s, %s, %s)",
                (nama, username, generate_password_hash(password), role))
    return cur.lastrowid, True


def main():
    reset = "--reset" in sys.argv
    conn = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER, password=Config.DB_PASSWORD,
                           database=Config.DB_NAME, charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor)
    hasil = []
    try:
        with conn.cursor() as cur:
            pertama = migrasi(cur)
            atur = pertama or reset
            for username, nama, role, pw in (ADMIN, PEMILIK):
                id_p, diatur = akun(cur, username, nama, role, pw, atur)
                hasil.append((role, nama, username, pw if diatur else "(tidak diubah)", "-"))
                if role == "admin":
                    id_admin = id_p
            cur.execute("""UPDATE pembayaran SET diverifikasi_oleh = %s, tanggal_verifikasi = tanggal_pembayaran
                           WHERE status_verifikasi = 'disetujui' AND diverifikasi_oleh IS NULL""", (id_admin,))
            cur.execute("""SELECT p.id_penghuni, p.nama, p.id_pengguna, k.nomor_kamar FROM penghuni p
                           JOIN kamar k ON k.id_kamar = p.id_kamar WHERE p.status_penghuni = 'aktif'
                           ORDER BY p.id_penghuni""")
            for p in cur.fetchall():
                pw = f"Kos@{p['nomor_kamar']}"
                id_p, username, baru = p["id_pengguna"], None, False
                if id_p:
                    cur.execute("SELECT username FROM pengguna WHERE id_pengguna = %s", (id_p,))
                    username = cur.fetchone()["username"]
                else:  # pakai akun lama (Modul 5) dengan nama sama jika ada dan belum terhubung
                    cur.execute("""SELECT u.id_pengguna, u.username FROM pengguna u
                                   WHERE LOWER(u.nama) = LOWER(%s) AND u.role = 'penghuni'
                                   AND u.id_pengguna NOT IN (SELECT id_pengguna FROM penghuni WHERE id_pengguna IS NOT NULL)""",
                                (p["nama"],))
                    lama = cur.fetchone()
                    if lama:
                        id_p, username, baru = lama["id_pengguna"], lama["username"], True
                    else:
                        username = username_dari_nama(cur, p["nama"])
                        id_p, _ = akun(cur, username, p["nama"], "penghuni", pw, True)
                    cur.execute("UPDATE penghuni SET id_pengguna = %s WHERE id_penghuni = %s", (id_p, p["id_penghuni"]))
                diatur = baru or reset
                if diatur:
                    cur.execute("UPDATE pengguna SET password = %s WHERE id_pengguna = %s",
                                (generate_password_hash(pw), id_p))
                hasil.append(("penghuni", p["nama"], username, pw if (diatur or p["id_pengguna"] is None) else "(tidak diubah)", p["nomor_kamar"]))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    print(f"{'ROLE':<9} {'NAMA':<22} {'USERNAME':<10} {'PASSWORD':<16} KAMAR")
    for r in hasil:
        print(f"{r[0]:<9} {r[1]:<22} {r[2]:<10} {r[3]:<16} {r[4]}")
    print("\nSelesai. Segera ganti password lewat menu Ganti Password setelah login pertama.")


if __name__ == "__main__":
    main()
