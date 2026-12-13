"""Penyimpanan file bukti pembayaran."""
import os
import uuid
from flask import current_app
from werkzeug.utils import secure_filename
from . import validators as v


def simpan_bukti(berkas, id_tagihan):
    """Return (nama_file_tersimpan, pesan_error)."""
    if not berkas or not berkas.filename:
        return None, None
    if not v.ekstensi_ok(berkas.filename):
        return None, "Format bukti harus JPG, PNG, atau PDF."
    if not v.isi_bukti_valid(berkas):
        return None, "Isi file bukan JPG, PNG, atau PDF yang valid."
    nama = f"bukti_{id_tagihan}_{uuid.uuid4().hex[:8]}_{secure_filename(berkas.filename)}"
    berkas.save(os.path.join(current_app.config["UPLOAD_DIR"], nama))
    return nama, None
