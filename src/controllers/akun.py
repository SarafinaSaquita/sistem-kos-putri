from flask import Blueprint, render_template, request, redirect, url_for, flash
from .. import db, security
from ..security import login_required, user_aktif
from ..models import pengguna

bp = Blueprint("akun", __name__, url_prefix="/akun")


@bp.route("/password", methods=["GET", "POST"])
@login_required
def password():
    err = {}
    if request.method == "POST":
        lama, baru, konf = (request.form.get(k, "") for k in ("lama", "baru", "konfirmasi"))
        u = pengguna.cari(user_aktif()["id"])
        cocok, _ = security.verifikasi_password(u["password"], lama)
        if not cocok:
            err["lama"] = "Password lama salah."
        if len(baru) < 8:
            err["baru"] = "Password baru minimal 8 karakter."
        elif baru == lama:
            err["baru"] = "Password baru harus berbeda dari password lama."
        if baru != konf:
            err["konfirmasi"] = "Konfirmasi password tidak sama."
        if not err:
            pengguna.ganti_password(u["id_pengguna"], security.buat_hash(baru))
            db.commit()
            flash("Password berhasil diganti.", "ok")
            return redirect(url_for("auth.beranda"))
    return render_template("akun/password.html", errors=err)
