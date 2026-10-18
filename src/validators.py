"""Validasi input. Dijalankan di server (server-side validation)."""
import re
from datetime import datetime

METODE = ("tunai", "transfer", "e-wallet")
EKSTENSI_BUKTI = {"jpg", "jpeg", "png", "pdf"}


def angka(teks):
    """Ubah '700.000' / '700000' menjadi int, atau None jika bukan angka."""
    t = (teks or "").replace(".", "").replace(",", "").strip()
    return int(t) if t.isdigit() else None


def tanggal(teks):
    try:
        return datetime.strptime((teks or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def no_hp_valid(teks):
    return bool(re.fullmatch(r"\d{9,14}", teks or ""))


def ekstensi_ok(nama):
    return "." in nama and nama.rsplit(".", 1)[1].lower() in EKSTENSI_BUKTI
