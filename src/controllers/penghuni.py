from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from .. import db, validators as v
from ..security import role_required
from ..models import kamar, penghuni

bp = Blueprint("penghuni", __name__, url_prefix="/penghuni")
STATUS = ("aktif", "tidak aktif")


def _validasi(form, edit=False):
    d = {"nama": form.get("nama", "").strip(), "no_hp": form.get("no_hp", "").strip(),
         "id_kamar": form.get("id_kamar", ""), "alamat_asal": form.get("alamat_asal", "").strip(),
         "tanggal_masuk": form.get("tanggal_masuk", ""), "status_penghuni": form.get("status_penghuni", "aktif")}
    err = {}
    if not d["nama"]:
        err["nama"] = "Nama lengkap wajib diisi."
    elif len(d["nama"]) > 100:
        err["nama"] = "Nama maksimal 100 karakter."
    if not v.no_hp_valid(d["no_hp"]):
        err["no_hp"] = "No. HP harus berupa angka, 9 sampai 14 digit."
    if not (d["id_kamar"].isdigit() and kamar.cari(int(d["id_kamar"]))):
        err["id_kamar"] = "Kamar wajib dipilih."
    if not v.tanggal(d["tanggal_masuk"]):
        err["tanggal_masuk"] = "Tanggal masuk wajib diisi dengan format yang benar."
    if d["status_penghuni"] not in STATUS:
        err["status_penghuni"] = "Status tidak valid."
    return d, err


def _form(d, err, judul, id_penghuni):
    return render_template("penghuni/form.html", p=d, errors=err, judul=judul, id_penghuni=id_penghuni,
                           daftar_kamar=kamar.semua(), status=STATUS)


@bp.route("/")
@role_required("admin", "pemilik")
def index():
    q, status = request.args.get("q", "").strip(), request.args.get("status", "")
    return render_template("penghuni/index.html", daftar=penghuni.cari_filter(q, status), q=q, status=status)


@bp.route("/tambah", methods=["GET", "POST"])
@role_required("admin")
def tambah():
    d, err = {"nama": "", "no_hp": "", "id_kamar": "", "alamat_asal": "", "tanggal_masuk": date.today().isoformat(),
              "status_penghuni": "aktif"}, {}
    if request.method == "POST":
        d, err = _validasi(request.form)
        if not err:
            penghuni.tambah(int(d["id_kamar"]), d["nama"], d["no_hp"], d["alamat_asal"] or None,
                            v.tanggal(d["tanggal_masuk"]), d["status_penghuni"])
            kamar.sinkron_status(int(d["id_kamar"]))
            db.commit()
            flash("Data penghuni berhasil disimpan.", "ok")
            return redirect(url_for("penghuni.index"))
    return _form(d, err, "Tambah Penghuni", None)


@bp.route("/<int:id_penghuni>/ubah", methods=["GET", "POST"])
@role_required("admin")
def ubah(id_penghuni):
    p = penghuni.cari(id_penghuni)
    if not p:
        abort(404)
    d, err = {"nama": p["nama"], "no_hp": p["no_hp"], "id_kamar": str(p["id_kamar"]),
              "alamat_asal": p["alamat_asal"] or "", "tanggal_masuk": p["tanggal_masuk"],
              "status_penghuni": p["status_penghuni"]}, {}
    if request.method == "POST":
        d, err = _validasi(request.form, True)
        if not err:
            penghuni.ubah(id_penghuni, int(d["id_kamar"]), d["nama"], d["no_hp"], d["alamat_asal"] or None,
                          v.tanggal(d["tanggal_masuk"]), d["status_penghuni"])
            for idk in {p["id_kamar"], int(d["id_kamar"])}:
                kamar.sinkron_status(idk)
            db.commit()
            flash("Data penghuni berhasil diperbarui.", "ok")
            return redirect(url_for("penghuni.index"))
    return _form(d, err, "Ubah Penghuni", id_penghuni)


@bp.route("/<int:id_penghuni>/hapus", methods=["POST"])
@role_required("admin")
def hapus(id_penghuni):
    p = penghuni.cari(id_penghuni)
    if not p:
        abort(404)
    if penghuni.jumlah_tagihan(id_penghuni) > 0:  # BR-07
        flash("Penghuni tidak dapat dihapus karena sudah memiliki tagihan. Ubah statusnya menjadi tidak aktif.", "err")
    else:
        penghuni.hapus(id_penghuni)
        kamar.sinkron_status(p["id_kamar"])
        db.commit()
        flash("Data penghuni berhasil dihapus.", "ok")
    return redirect(url_for("penghuni.index"))
