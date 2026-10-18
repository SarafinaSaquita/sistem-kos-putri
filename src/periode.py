import calendar
import re
from datetime import date


def bulan_ini():
    return date.today().strftime("%Y-%m")


def valid(ym):
    return bool(re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", ym or ""))


def rentang(ym):
    y, m = map(int, ym.split("-"))
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
