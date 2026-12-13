"""Regresi Modul 9: seluruh test case TC-01 s.d. TC-23 harus PASS (termasuk tiga bug yang sudah diperbaiki)."""
import unittest

from tests.modul9_runner import jalankan


class TestModul9(unittest.TestCase):
    def test_semua_test_case_pass(self):
        gagal = [(r["id"], r["actual"]) for r in jalankan() if r["status"] != "PASS"]
        self.assertEqual(gagal, [])


if __name__ == "__main__":
    unittest.main()
