"""Authentication, authorization, dan proteksi CSRF."""
import secrets
from functools import wraps
from flask import session, request, redirect, url_for, abort
from werkzeug.security import check_password_hash, generate_password_hash

PREFIX_HASH = ("scrypt:", "pbkdf2:")


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def periksa_csrf():
    if request.method == "POST":
        token = session.get("_csrf", "")
        if not token or not secrets.compare_digest(token, request.form.get("_csrf", "")):
            abort(400)


def verifikasi_password(tersimpan, input_pw):
    """Return (cocok, perlu_upgrade). Password lama (teks biasa dari Modul 5) otomatis di-hash saat login."""
    if tersimpan.startswith(PREFIX_HASH):
        return check_password_hash(tersimpan, input_pw), False
    return secrets.compare_digest(tersimpan, input_pw), True


def buat_hash(pw):
    return generate_password_hash(pw, method="pbkdf2:sha256")


def user_aktif():
    return session.get("user")


def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if not user_aktif():
            return redirect(url_for("auth.login"))
        return f(*a, **k)
    return w


def role_required(*roles):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            u = user_aktif()
            if not u:
                return redirect(url_for("auth.login"))
            if u["role"] not in roles:
                abort(403)
            return f(*a, **k)
        return w
    return deco
