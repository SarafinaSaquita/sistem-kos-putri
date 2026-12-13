"""Konfigurasi aplikasi. Dipisahkan dari business logic (Configuration != Business Logic)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _muat_env():
    berkas = ROOT / ".env"
    if berkas.exists():
        for baris in berkas.read_text(encoding="utf-8").splitlines():
            baris = baris.strip()
            if baris and not baris.startswith("#") and "=" in baris:
                k, v = baris.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_muat_env()


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "ganti-kunci-ini")
    DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_NAME = os.environ.get("DB_NAME", "db_pengelolaan_kos")
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    UPLOAD_DIR = str(ROOT / "public" / "uploads")
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # batas unggah bukti: 2 MB
