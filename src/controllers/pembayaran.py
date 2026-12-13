import os
from datetime import date
from flask import (Blueprint, render_template, request, redirect, url_for, flash, abort, session,
                   current_app, send_from_directory)
from .. import db, validators as v
from ..security import role_required, login_required, user_aktif
from ..uploads import simpan_bukti
from ..models import tagihan, pembayaran, penghuni

bp = Blueprint("pembayaran", __name__, url_prefix="/pembayaran")


def _tagihan_bisa_dibayar(id_tagihan):
    t = tagihan.cari(id_tagihan)
    if not t:
        abort(404)
    aktif = pembayaran.ada_aktif(id_tagihan)
    if t["status_tagihan"] == "lunas" or (aktif and aktif["status_verifikasi"] == "disetujui"):  # BR-04
        return t, "Tagihan ini sudah lunas dan tidak dapat dibayar lagi."
    if aktif:  # BR-08
        return t, "Tagihan ini masih menunggu verifikasi pembayaran. Setujui atau tolak di halaman Verifikasi."
    return t, None


@bp.route("/")
@role_required("admin", "pemilik")
def index():
    q, status = request.args.get("q", "").strip(), request.args.get("status", "")
    awal, akhir = request.args.get("dari", ""), request.args.get("sampai", "")
    daftar = pembayaran.cari_filter(q, status, v.tanggal(awal), v.tanggal(akhir))
    return render_template("pembayaran/index.html", daftar=daftar, q=q, status=status, dari=awal, sampai=akhir)


# ---------- Verifikasi pembayaran dari penghuni (hanya admin) ----------
@bp.route("/verifikasi")
@role_required("admin")
def verifikasi():
    return render_template("pembayaran/verifikasi.html", daftar=pembayaran.menunggu())


def _ambil_menunggu(id_pembayaran):
    b = pembayaran.cari(id_pembayaran)
    if not b:
        abort(404)
    if b["status_verifikasi"] != "menunggu":
        flash("Pembayaran ini sudah diverifikasi sebelumnya.", "err")
        return None
    return b


@bp.route("/<int:id_pembayaran>/setujui", methods=["POST"])
@role_required("admin")
def setujui(id_pembayaran):
    b = _ambil_menunggu(id_pembayaran)
    if b:
        try:  # pembayaran disetujui dan tagihan lunas dalam satu transaksi
            pembayaran.verifikasi(id_pembayaran, "disetujui", user_aktif()["id"], None, date.today())
            tagihan.tandai_lunas(b["id_tagihan"])
            db.commit()
            flash(f"Pembayaran {b['nama']} ({b['periode']}) disetujui. Tagihan menjadi lunas.", "ok")
        except Exception:
            current_app.logger.exception("Gagal menyetujui pembayaran")
            db.conn().rollback()
            flash("Verifikasi gagal disimpan. Silakan coba lagi.", "err")
    return redirect(url_for("pembayaran.verifikasi"))


@bp.route("/<int:id_pembayaran>/tolak", methods=["POST"])
@role_required("admin")
def tolak(id_pembayaran):
    b = _ambil_menunggu(id_pembayaran)
    if b:
        catatan = request.form.get("catatan", "").strip()
        if not catatan:
            flash("Alasan penolakan wajib diisi agar penghuni tahu apa yang harus diperbaiki.", "err")
        else:
            pembayaran.verifikasi(id_pembayaran, "ditolak", user_aktif()["id"], catatan[:255], date.today())
            db.commit()
            flash(f"Pembayaran {b['nama']} ({b['periode']}) ditolak. Penghuni dapat mengirim ulang.", "ok")
    return redirect(url_for("pembayaran.verifikasi"))


# ---------- Admin mencatat pembayaran langsung (mis. tunai di tempat) ----------
@bp.route("/bayar/<int:id_tagihan>", methods=["GET", "POST"])
@role_required("admin")
def bayar(id_tagihan):
    t, masalah = _tagihan_bisa_dibayar(id_tagihan)
    if masalah:
        flash(masalah, "err")
        return redirect(url_for("tagihan.index"))
    draft = session.get("draft") if (session.get("draft") or {}).get("id") == id_tagihan else {}
    d = {"metode": draft.get("metode", "tunai"), "tanggal": draft.get("tanggal", date.today().isoformat()),
         "jumlah": draft.get("jumlah", int(t["jumlah_tagihan"])), "bukti": draft.get("bukti", "")}
    err = {}
    if request.method == "POST":
        d["metode"] = request.form.get("metode", "")
        d["tanggal"] = request.form.get("tanggal", "")
        d["jumlah"] = v.angka(request.form.get("jumlah"))
        if d["metode"] not in v.METODE:
            err["metode"] = "Metode pembayaran tidak valid."
        tgl = v.tanggal(d["tanggal"])
        if not tgl:
            err["tanggal"] = "Tanggal pembayaran wajib diisi dengan format yang benar."
        elif tgl > date.today():
            err["tanggal"] = "Tanggal pembayaran tidak boleh melewati hari ini."
        if d["jumlah"] != int(t["jumlah_tagihan"]):  # BR-03
            err["jumlah"] = f"Jumlah bayar harus sama dengan jumlah tagihan (Rp {int(t['jumlah_tagihan']):,}).".replace(",", ".")
        if not err:
            nama, e = simpan_bukti(request.files.get("bukti"), id_tagihan)
            if e:
                err["bukti"] = e
            elif nama:
                d["bukti"] = nama
        if d["metode"] in v.METODE and d["metode"] != "tunai" and not d["bukti"] and "bukti" not in err:  # BR-05
            err["bukti"] = f"Bukti pembayaran wajib diunggah untuk {d['metode']}."
        if not err:
            session["draft"] = {"id": id_tagihan, **d}
            return redirect(url_for("pembayaran.konfirmasi", id_tagihan=id_tagihan))
    return render_template("pembayaran/form.html", t=t, d=d, errors=err, metode=v.METODE)


@bp.route("/konfirmasi/<int:id_tagihan>", methods=["GET", "POST"])
@role_required("admin")
def konfirmasi(id_tagihan):
    draft = session.get("draft") or {}
    if draft.get("id") != id_tagihan:
        return redirect(url_for("pembayaran.bayar", id_tagihan=id_tagihan))
    t, masalah = _tagihan_bisa_dibayar(id_tagihan)
    if masalah:
        flash(masalah, "err")
        return redirect(url_for("tagihan.index"))
    if request.method == "POST":
        try:  # dua operasi dalam satu transaksi: pembayaran tersimpan dan tagihan lunas, atau batal semuanya
            id_bayar = pembayaran.tambah(id_tagihan, v.tanggal(draft["tanggal"]), draft["jumlah"], draft["metode"],
                                         draft["bukti"] or None, "disetujui", user_aktif()["id"], date.today())
            tagihan.tandai_lunas(id_tagihan)
            db.commit()
        except Exception:
            current_app.logger.exception("Gagal menyimpan pembayaran")
            db.conn().rollback()
            flash("Pembayaran gagal disimpan. Silakan coba lagi.", "err")
            return redirect(url_for("pembayaran.bayar", id_tagihan=id_tagihan))
        session.pop("draft", None)
        flash("Pembayaran berhasil disimpan dan disetujui.", "ok")
        return redirect(url_for("pembayaran.status", id_pembayaran=id_bayar))
    return render_template("pembayaran/konfirmasi.html", t=t, d=draft)


@bp.route("/status/<int:id_pembayaran>")
@role_required("admin", "pemilik")
def status(id_pembayaran):
    b = pembayaran.cari(id_pembayaran)
    if not b:
        abort(404)
    return render_template("pembayaran/status.html", b=b)


@bp.route("/bukti/<path:nama>")
@login_required
def bukti(nama):
    u = user_aktif()
    if u["role"] == "penghuni":  # penghuni hanya boleh melihat bukti miliknya sendiri
        saya = penghuni.cari_pengguna(u["id"])
        b = pembayaran.cari_bukti(nama)
        if not saya or not b or b["id_penghuni"] != saya["id_penghuni"]:
            abort(403)
    return send_from_directory(current_app.config["UPLOAD_DIR"], nama)
