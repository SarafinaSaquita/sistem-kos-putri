"""Application factory Sistem Informasi Pengelolaan Kos Putri."""
import os
from datetime import date, datetime
from decimal import Decimal
from flask import Flask, render_template, session
from config.config import Config, ROOT
from . import db, security


def rupiah(v):
    return "Rp " + f"{int(Decimal(str(v or 0))):,}".replace(",", ".")


def tgl(v):
    if isinstance(v, str):
        v = datetime.strptime(v[:10], "%Y-%m-%d").date()
    return v.strftime("%d/%m/%Y") if v else "-"


def iso(v):
    if isinstance(v, str):
        return v[:10]
    return v.strftime("%Y-%m-%d") if v else ""


BULAN = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober",
         "November", "Desember"]


def periode_id(ym):
    y, m = str(ym)[:7].split("-")
    return f"{BULAN[int(m)]} {y}"


def create_app(config=None):
    app = Flask(__name__, template_folder="views",
                static_folder=os.path.join(ROOT, "public", "static"))
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)

    app.teardown_appcontext(db.close)
    app.before_request(security.periksa_csrf)
    app.jinja_env.filters.update(rupiah=rupiah, tgl=tgl, iso=iso, periode_id=periode_id)
    def jml_menunggu():
        from .models import pembayaran
        return pembayaran.jml_menunggu()

    app.jinja_env.globals.update(csrf_token=security.csrf_token, user=lambda: session.get("user"),
                                 jml_menunggu=jml_menunggu)

    from .controllers import auth, dashboard, kamar, penghuni, tagihan, pembayaran, laporan, saya, akun
    for m in (auth, dashboard, kamar, penghuni, tagihan, pembayaran, laporan, saya, akun):
        app.register_blueprint(m.bp)

    @app.errorhandler(403)
    def _403(_e):
        return render_template("error.html", kode=403, pesan="Anda tidak memiliki hak akses untuk halaman ini."), 403

    @app.errorhandler(404)
    def _404(_e):
        return render_template("error.html", kode=404, pesan="Halaman tidak ditemukan."), 404

    @app.errorhandler(400)
    def _400(_e):
        return render_template("error.html", kode=400, pesan="Permintaan tidak valid. Muat ulang halaman lalu coba lagi."), 400

    @app.errorhandler(413)
    def _413(_e):
        return render_template("error.html", kode=413, pesan="Ukuran file bukti maksimal 2 MB."), 413

    return app
