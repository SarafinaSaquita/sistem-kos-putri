from datetime import date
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
    """Semua angka dihitung dari database pada saat halaman dibuka."""
    hari = date.today()
    awal, akhir = periode.rentang(periode.bulan_ini())
    total, _n = pembayaran.total(awal, akhir)
    semua_kamar = kamar.semua()
    belum = tagihan.belum_dibayar()
    lewat_n, lewat_total = tagihan.lewat_jatuh_tempo(hari)
    return render_template(
        "dashboard.html", jml_kamar=len(semua_kamar),
        jml_tersedia=sum(1 for k in semua_kamar if k["status_kamar"] == "tersedia"),
        jml_penghuni=len(penghuni.aktif()), belum=belum, belum_total=sum(int(t["jumlah_tagihan"]) for t in belum),
        lewat_n=lewat_n, lewat_total=lewat_total, pemasukan=total, bulan=awal,
        menunggu=pembayaran.jml_menunggu(), terbaru=pembayaran.terbaru(5), hari=hari)
