from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from .. import db, validators as v
from ..security import role_required
from ..models import kamar

bp = Blueprint("kamar", __name__, url_prefix="/kamar")


def _validasi(form, id_lama=None):
    nomor = form.get("nomor_kamar", "").strip().upper()
    harga = v.angka(form.get("harga_sewa"))
    fas = form.get("fasilitas", "").strip()
    err = {}
    if not nomor:
        err["nomor_kamar"] = "Nomor kamar wajib diisi."
    elif len(nomor) > 10:
        err["nomor_kamar"] = "Nomor kamar maksimal 10 karakter."
    else:
        ada = kamar.cari_nomor(nomor)
        if ada and ada["id_kamar"] != id_lama:
            err["nomor_kamar"] = f"Nomor kamar {nomor} sudah digunakan."
    if harga is None or harga < 100000:
        err["harga_sewa"] = "Harga sewa harus berupa angka bulat minimal Rp 100.000, tanpa desimal (contoh: 700000 atau 700.000)."
    return {"nomor_kamar": nomor, "harga_sewa": harga if harga is not None else form.get("harga_sewa", ""),
            "fasilitas": fas}, err


@bp.route("/")
@role_required("admin", "pemilik")
def index():
    q, status = request.args.get("q", "").strip(), request.args.get("status", "")
    return render_template("kamar/index.html", daftar=kamar.cari_filter(q, status), q=q, status=status)


@bp.route("/tambah", methods=["GET", "POST"])
@role_required("admin")
def tambah():
    data, err = {"nomor_kamar": "", "harga_sewa": "", "fasilitas": ""}, {}
    if request.method == "POST":
        data, err = _validasi(request.form)
        if not err:
            kamar.tambah(data["nomor_kamar"], data["harga_sewa"], data["fasilitas"] or None)
            db.commit()
            flash(f"Kamar {data['nomor_kamar']} berhasil ditambahkan.", "ok")
            return redirect(url_for("kamar.index"))
    return render_template("kamar/form.html", k=data, errors=err, judul="Tambah Kamar", id_kamar=None)


@bp.route("/<int:id_kamar>/ubah", methods=["GET", "POST"])
@role_required("admin")
def ubah(id_kamar):
    k = kamar.cari(id_kamar)
    if not k:
        abort(404)
    data, err = {"nomor_kamar": k["nomor_kamar"], "harga_sewa": int(k["harga_sewa"]), "fasilitas": k["fasilitas"] or ""}, {}
    if request.method == "POST":
        data, err = _validasi(request.form, id_kamar)
        if not err:
            kamar.ubah(id_kamar, data["nomor_kamar"], data["harga_sewa"], data["fasilitas"] or None)
            db.commit()
            flash(f"Data kamar {data['nomor_kamar']} berhasil diperbarui.", "ok")
            return redirect(url_for("kamar.index"))
    return render_template("kamar/form.html", k=data, errors=err, judul="Ubah Kamar", id_kamar=id_kamar)


@bp.route("/<int:id_kamar>/hapus", methods=["POST"])
@role_required("admin")
def hapus(id_kamar):
    k = kamar.cari(id_kamar)
    if not k:
        abort(404)
    if kamar.jumlah_penghuni(id_kamar) > 0:  # BR-06
        flash("Kamar tidak dapat dihapus karena masih memiliki data penghuni.", "err")
    else:
        kamar.hapus(id_kamar)
        db.commit()
        flash(f"Kamar {k['nomor_kamar']} berhasil dihapus.", "ok")
    return redirect(url_for("kamar.index"))
