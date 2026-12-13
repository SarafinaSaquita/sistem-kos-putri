import csv
import io
from flask import Blueprint, render_template, request, Response
from .. import periode
from ..security import role_required
from ..models import pembayaran, tagihan

bp = Blueprint("laporan", __name__, url_prefix="/laporan")


def _periode():
    p = request.args.get("periode", "")
    return p if periode.valid(p) else periode.bulan_ini()


@bp.route("/")
@role_required("admin", "pemilik")
def index():
    p = _periode()
    awal, akhir = periode.rentang(p)
    total, n = pembayaran.total(awal, akhir)
    rekap = tagihan.rekap_periode(awal, akhir)
    tunggakan = tagihan.tunggakan_sampai(akhir)
    return render_template("laporan/index.html", p=p, daftar=pembayaran.periode(awal, akhir), total=total, n=n,
                           metode=pembayaran.per_metode(awal, akhir), rekap=rekap, tunggakan=tunggakan,
                           total_tunggakan=sum(int(t["jumlah_tagihan"]) for t in tunggakan))


def _aman(teks):
    """Cegah CSV injection saat dibuka di Excel."""
    teks = str(teks)
    return "'" + teks if teks[:1] in ("=", "+", "-", "@") else teks


@bp.route("/ekspor")
@role_required("admin", "pemilik")
def ekspor():
    p = _periode()
    awal, akhir = periode.rentang(p)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Tanggal", "Penghuni", "Kamar", "Periode Tagihan", "Metode", "Jumlah"])
    for b in pembayaran.periode(awal, akhir):
        w.writerow([str(b["tanggal_pembayaran"])[:10], _aman(b["nama"]), b["nomor_kamar"], _aman(b["periode"]),
                    b["metode_pembayaran"], int(b["jumlah_bayar"])])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=laporan-pembayaran-{p}.csv"})
