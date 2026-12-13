"""Menyiapkan struktur database dan akun login (admin, pemilik, semua penghuni).

Catatan: langkah yang sama sudah dijalankan otomatis saat `python app.py` pertama kali.
Skrip ini dipakai bila ingin mengatur ulang semua password ke password awal:

    python database/siapkan_akun.py --reset
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.config import Config
from src import skema

if __name__ == "__main__":
    tindakan, hasil = skema.jalankan(Config, reset="--reset" in sys.argv)
    skema.cetak(tindakan, hasil)
    print("Selesai.")
