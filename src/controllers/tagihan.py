from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash
from .. import db, validators as v
from ..security import role_required
from ..models import penghuni, tagihan, kamar

bp = Blueprint("tagihan", __name__, url_prefix="/tagihan")


@bp.route("/")
@role_required("admin", "pemilik")
def index():
    return render_template("tagihan/index.html", daftar=tagihan.semua())


@bp.route("/tambah", methods=["GET", "POST"])
@role_required("admin")
def tambah():
    d, err = {"id_penghuni": "", "periode": "", "jumlah": "", "jatuh_tempo": ""}, {}
    aktif = penghuni.aktif()
    harga = {p["id_penghuni"]: int(kamar.cari(p["id_kamar"])["harga_sewa"]) for p in aktif}
    if request.method == "POST":
        d = {k: request.form.get(k, "").strip() for k in d}
        p = penghuni.cari(int(d["id_penghuni"])) if d["id_penghuni"].isdigit() else None
        jumlah = v.angka(d["jumlah"])
        if not p or p["status_penghuni"] != "aktif":  # BR-01
            err["id_penghuni"] = "Pilih penghuni yang berstatus aktif."
        if not d["periode"]:
            err["periode"] = "Periode wajib diisi, contoh: Desember 2026."
        elif p and tagihan.ada(p["id_penghuni"], d["periode"]):  # BR-02
            err["periode"] = f"Tagihan periode {d['periode']} untuk penghuni ini sudah ada."
        if not jumlah:
            err["jumlah"] = "Jumlah tagihan harus berupa angka lebih dari 0."
        if not v.tanggal(d["jatuh_tempo"]):
            err["jatuh_tempo"] = "Tanggal jatuh tempo wajib diisi."
        if not err:
            tagihan.tambah(p["id_penghuni"], d["periode"], jumlah, date.today(), v.tanggal(d["jatuh_tempo"]))
            db.commit()
            flash("Tagihan berhasil dibuat.", "ok")
            return redirect(url_for("tagihan.index"))
    return render_template("tagihan/form.html", t=d, errors=err, aktif=aktif, harga=harga)
