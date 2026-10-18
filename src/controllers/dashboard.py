from flask import Blueprint, render_template, redirect, url_for
from .. import periode
from ..security import role_required, user_aktif, login_required
from ..models import kamar, penghuni, tagihan, pembayaran

bp = Blueprint("dashboard", __name__)


@bp.route("/dashboard")
@login_required
def index():
    if user_aktif()["role"] == "penghuni":
        return redirect(url_for("saya.index"))
    return _tampil()


@role_required("admin", "pemilik")
def _tampil():
    awal, akhir = periode.rentang(periode.bulan_ini())
    total, _n = pembayaran.total(awal, akhir)
    return render_template("dashboard.html", jml_kamar=len(kamar.semua()), jml_penghuni=len(penghuni.aktif()),
                           belum=tagihan.belum_dibayar(), pemasukan=total, bulan=awal,
                           menunggu=pembayaran.jml_menunggu())
