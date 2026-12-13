"""Halaman khusus penghuni: melihat data kamar dan tagihan sendiri, serta mengirim pembayaran."""
from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from .. import db, validators as v
from ..security import role_required, user_aktif
from ..uploads import simpan_bukti
from ..models import kamar, penghuni, tagihan, pembayaran

bp = Blueprint("saya", __name__, url_prefix="/saya")
METODE_PENGHUNI = ("transfer", "e-wallet")  # tunai dibayarkan langsung ke admin


def _saya():
    return penghuni.cari_pengguna(user_aktif()["id"])


@bp.route("/")
@role_required("penghuni")
def index():
    p = _saya()
    if not p:
        return render_template("saya/index.html", p=None)
    return render_template("saya/index.html", p=p, k=kamar.cari(p["id_kamar"]),
                           daftar=tagihan.milik(p["id_penghuni"]), riwayat=pembayaran.milik(p["id_penghuni"]))


@bp.route("/bayar/<int:id_tagihan>", methods=["GET", "POST"])
@role_required("penghuni")
def bayar(id_tagihan):
    p = _saya()
    t = tagihan.cari(id_tagihan)
    if not p or not t or t["id_penghuni"] != p["id_penghuni"]:  # hanya tagihan milik sendiri
        abort(404)
    aktif = pembayaran.ada_aktif(id_tagihan)
    if t["status_tagihan"] == "lunas" or aktif:
        flash("Tagihan ini sudah lunas atau pembayarannya sedang menunggu verifikasi admin.", "err")
        return redirect(url_for("saya.index"))
    d, err = {"metode": "transfer", "tanggal": date.today().isoformat()}, {}
    if request.method == "POST":
        d = {"metode": request.form.get("metode", ""), "tanggal": request.form.get("tanggal", "")}
        jumlah = v.angka(request.form.get("jumlah"))
        tgl = v.tanggal(d["tanggal"])
        if d["metode"] not in METODE_PENGHUNI:
            err["metode"] = "Pilih transfer atau e-wallet. Pembayaran tunai diserahkan langsung ke admin."
        if not tgl:
            err["tanggal"] = "Tanggal pembayaran wajib diisi dengan format yang benar."
        elif tgl > date.today():
            err["tanggal"] = "Tanggal pembayaran tidak boleh melewati hari ini."
        if jumlah != int(t["jumlah_tagihan"]):  # BR-03
            err["jumlah"] = f"Jumlah bayar harus sama dengan jumlah tagihan (Rp {int(t['jumlah_tagihan']):,}).".replace(",", ".")
        berkas = request.files.get("bukti")
        if not (berkas and berkas.filename):  # BR-05
            err["bukti"] = "Bukti pembayaran wajib diunggah."
        elif not v.ekstensi_ok(berkas.filename):
            err["bukti"] = "Format bukti harus JPG, PNG, atau PDF."
        elif not v.isi_bukti_valid(berkas):
            err["bukti"] = "Isi file bukan JPG, PNG, atau PDF yang valid."
        if not err:
            nama, e = simpan_bukti(berkas, id_tagihan)
            pembayaran.tambah(id_tagihan, tgl, int(t["jumlah_tagihan"]), d["metode"], nama, "menunggu", None, None)
            db.commit()
            flash("Pembayaran berhasil dikirim dan menunggu verifikasi admin.", "ok")
            return redirect(url_for("saya.index"))
    return render_template("saya/bayar.html", t=t, d=d, errors=err, metode=METODE_PENGHUNI)
