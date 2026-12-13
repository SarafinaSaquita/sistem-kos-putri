from flask import Blueprint, render_template, request, redirect, url_for, session
from .. import db, security
from ..models import pengguna

bp = Blueprint("auth", __name__)


@bp.route("/")
def beranda():
    return redirect(url_for("dashboard.index") if security.user_aktif() else url_for("auth.login"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if security.user_aktif():
        return redirect(url_for("dashboard.index"))
    error, username = None, ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        pw = request.form.get("password", "")
        if not username or not pw:
            error = "Username dan password wajib diisi."
        else:
            u = pengguna.cari_username(username)
            cocok, upgrade = security.verifikasi_password(u["password"], pw) if u else (False, False)
            if not cocok:
                error = "Username atau password salah."
            else:
                if upgrade:  # password lama (teks biasa) diganti hash
                    pengguna.ganti_password(u["id_pengguna"], security.buat_hash(pw))
                    db.commit()
                session.clear()
                session["user"] = {"id": u["id_pengguna"], "nama": u["nama"], "role": u["role"]}
                return redirect(url_for("dashboard.index"))
    return render_template("login.html", error=error, username=username)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
