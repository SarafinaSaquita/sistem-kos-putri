"""Penyiapan struktur database dan akun login.
Dipakai oleh app.py (otomatis saat `python app.py` dijalankan) dan database/siapkan_akun.py.
Semua langkah aman diulang (idempotent)."""
import unicodedata

from werkzeug.security import generate_password_hash

ADMIN = ("alya", "Alya Prameswari", "admin", "Admin@123")
PEMILIK = ("nadya", "Nadya Maharani", "pemilik", "Pemilik@123")


def _hash(pw):
    return generate_password_hash(pw, method="pbkdf2:sha256")


def kolom_ada(cur, db, tabel, kolom):
    cur.execute("""SELECT COUNT(*) AS n FROM information_schema.COLUMNS
                   WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s""", (db, tabel, kolom))
    return cur.fetchone()["n"] > 0


def migrasi(cur, db):
    """Menambah kolom yang dibutuhkan Modul 7. Return daftar tindakan yang dilakukan."""
    t = []
    if not kolom_ada(cur, db, "penghuni", "id_pengguna"):
        cur.execute("""ALTER TABLE penghuni
                       ADD COLUMN id_pengguna INT NULL,
                       ADD UNIQUE KEY uq_penghuni_pengguna (id_pengguna),
                       ADD CONSTRAINT fk_penghuni_pengguna FOREIGN KEY (id_pengguna)
                           REFERENCES pengguna(id_pengguna) ON DELETE SET NULL ON UPDATE CASCADE""")
        t.append("menambah kolom penghuni.id_pengguna")
    if not kolom_ada(cur, db, "pembayaran", "diverifikasi_oleh"):
        cur.execute("""ALTER TABLE pembayaran
                       ADD COLUMN diverifikasi_oleh INT NULL,
                       ADD CONSTRAINT fk_pembayaran_verifikator FOREIGN KEY (diverifikasi_oleh)
                           REFERENCES pengguna(id_pengguna) ON DELETE SET NULL ON UPDATE CASCADE""")
        t.append("menambah kolom pembayaran.diverifikasi_oleh")
    if not kolom_ada(cur, db, "pembayaran", "catatan_verifikasi"):
        cur.execute("ALTER TABLE pembayaran ADD COLUMN catatan_verifikasi VARCHAR(255) NULL")
        t.append("menambah kolom pembayaran.catatan_verifikasi")
    if not kolom_ada(cur, db, "pembayaran", "tanggal_verifikasi"):
        cur.execute("ALTER TABLE pembayaran ADD COLUMN tanggal_verifikasi DATE NULL")
        t.append("menambah kolom pembayaran.tanggal_verifikasi")
    cur.execute("""SELECT COLUMN_TYPE AS tipe FROM information_schema.COLUMNS
                   WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'pembayaran' AND COLUMN_NAME = 'status_verifikasi'""", (db,))
    tipe = cur.fetchone()["tipe"]
    if not all(f"'{s}'" in tipe for s in ("menunggu", "disetujui", "ditolak")):
        cur.execute("ALTER TABLE pembayaran MODIFY status_verifikasi ENUM('menunggu','disetujui','ditolak') NOT NULL")
        t.append("melengkapi nilai ENUM status_verifikasi")
    return t


def username_dari_nama(cur, nama):
    dasar = unicodedata.normalize("NFKD", nama.split()[0]).encode("ascii", "ignore").decode().lower() or "penghuni"
    u, i = dasar, 2
    while True:
        cur.execute("SELECT 1 FROM pengguna WHERE username = %s", (u,))
        if not cur.fetchone():
            return u
        u, i = f"{dasar}{i}", i + 1


def _akun(cur, username, nama, role, password, atur):
    """Buat akun bila belum ada. Password diatur hanya jika akun baru atau atur=True. Return (id, password_diatur)."""
    cur.execute("SELECT id_pengguna FROM pengguna WHERE username = %s", (username,))
    r = cur.fetchone()
    if r:
        if atur:
            cur.execute("UPDATE pengguna SET password = %s, role = %s WHERE id_pengguna = %s",
                        (_hash(password), role, r["id_pengguna"]))
        return r["id_pengguna"], atur
    cur.execute("INSERT INTO pengguna (nama, username, password, role) VALUES (%s, %s, %s, %s)",
                (nama, username, _hash(password), role))
    return cur.lastrowid, True


def ada_akun_terhubung(cur):
    cur.execute("SELECT COUNT(*) AS n FROM penghuni WHERE id_pengguna IS NOT NULL")
    return cur.fetchone()["n"] > 0


def siapkan_akun(cur, atur_semua):
    """Buat akun admin, pemilik, dan semua penghuni aktif lalu hubungkan. Return baris ringkasan."""
    hasil, id_admin = [], None
    for username, nama, role, pw in (ADMIN, PEMILIK):
        id_p, diatur = _akun(cur, username, nama, role, pw, atur_semua)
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
        id_p = p["id_pengguna"]
        if id_p:
            cur.execute("SELECT username FROM pengguna WHERE id_pengguna = %s", (id_p,))
            username, diatur = cur.fetchone()["username"], atur_semua
            if diatur:
                cur.execute("UPDATE pengguna SET password = %s WHERE id_pengguna = %s", (_hash(pw), id_p))
        else:  # pakai akun lama Modul 5 bila namanya sama dan belum terhubung; jika tidak ada, buat baru
            cur.execute("""SELECT u.id_pengguna, u.username FROM pengguna u
                           WHERE LOWER(u.nama) = LOWER(%s) AND u.role = 'penghuni'
                           AND u.id_pengguna NOT IN (SELECT id_pengguna FROM penghuni WHERE id_pengguna IS NOT NULL)""",
                        (p["nama"],))
            lama = cur.fetchone()
            if lama:
                id_p, username, diatur = lama["id_pengguna"], lama["username"], True
                cur.execute("UPDATE pengguna SET password = %s WHERE id_pengguna = %s", (_hash(pw), id_p))
            else:
                username = username_dari_nama(cur, p["nama"])
                id_p, diatur = _akun(cur, username, p["nama"], "penghuni", pw, True)
            cur.execute("UPDATE penghuni SET id_pengguna = %s WHERE id_penghuni = %s", (id_p, p["id_penghuni"]))
        hasil.append(("penghuni", p["nama"], username, pw if diatur else "(tidak diubah)", p["nomor_kamar"]))
    return hasil


def jalankan(cfg, reset=False, hanya_jika_belum_ada_akun=False):
    """Return (daftar_tindakan, hasil_akun_atau_None)."""
    import pymysql
    conn = pymysql.connect(host=cfg.DB_HOST, port=cfg.DB_PORT, user=cfg.DB_USER, password=cfg.DB_PASSWORD,
                           database=cfg.DB_NAME, charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor)
    try:
        cur = conn.cursor()
        tindakan = migrasi(cur, cfg.DB_NAME)
        baru = not ada_akun_terhubung(cur)
        hasil = None
        if not (hanya_jika_belum_ada_akun and not baru):
            hasil = siapkan_akun(cur, atur_semua=reset or baru)
        conn.commit()
        return tindakan, hasil
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def cetak(tindakan, hasil):
    for t in tindakan:
        print(f"[DATABASE] {t}")
    if hasil:
        print(f"\n{'ROLE':<9} {'NAMA':<22} {'USERNAME':<10} {'PASSWORD':<16} KAMAR")
        for r in hasil:
            print(f"{r[0]:<9} {r[1]:<22} {r[2]:<10} {r[3]:<16} {r[4]}")
        print("\nSegera ganti password lewat menu Ganti Password setelah login pertama.\n")


def mulai_aplikasi():
    """Dipanggil saat `python app.py`: memperbaiki struktur database dan membuat akun bila belum ada."""
    from config.config import Config
    try:
        tindakan, hasil = jalankan(Config, hanya_jika_belum_ada_akun=True)
        print(f"[DATABASE] terhubung ke {Config.DB_NAME} di {Config.DB_HOST}:{Config.DB_PORT}")
        cetak(tindakan, hasil)
        if not tindakan and not hasil:
            print("[DATABASE] struktur dan akun sudah lengkap.")
    except Exception as e:
        print("\n[DATABASE] GAGAL menyiapkan database. Salin pesan berikut dan kirim ke pembimbing/asisten:")
        print(f"           {type(e).__name__}: {e}\n")
