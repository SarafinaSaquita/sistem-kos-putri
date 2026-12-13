"""Validasi input. Dijalankan di server (server-side validation)."""
import re
from datetime import datetime

METODE = ("tunai", "transfer", "e-wallet")
EKSTENSI_BUKTI = {"jpg", "jpeg", "png", "pdf"}


def angka(teks):
    """Ubah '700000' atau '700.000' (titik ribuan) menjadi int. Format lain (mis. desimal '700.000,50') -> None."""
    t = (teks or "").strip()
    if re.fullmatch(r"\d+", t):
        return int(t)
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        return int(t.replace(".", ""))
    return None


def tanggal(teks):
    try:
        return datetime.strptime((teks or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def no_hp_valid(teks):
    return bool(re.fullmatch(r"\d{9,14}", teks or ""))


def isi_bukti_valid(berkas):
    """Cek tanda tangan (magic bytes) file: JPEG, PNG, atau PDF. Posisi stream dikembalikan ke awal."""
    kepala = berkas.stream.read(8)
    berkas.stream.seek(0)
    return kepala.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"%PDF"))


def ekstensi_ok(nama):
    return "." in nama and nama.rsplit(".", 1)[1].lower() in EKSTENSI_BUKTI
