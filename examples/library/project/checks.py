"""python checks.py [v2|v3]。每项从独立样本开始。"""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import unittest

from legacy import available, flag_example, ROWS, seed
from upgrade import clone, mark, overview, upgrade, verify, version


def rows(db):
    return db.execute("SELECT * FROM copies ORDER BY code").fetchall()


def stop():
    raise InterruptedError("在复制后中断")


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        self.original = seed()
        self.addCleanup(self.original.close)
        self.db = clone(self.original)
        self.addCleanup(self.db.close)

    def tearDown(self):
        self.assertEqual(rows(self.original), ROWS)
        self.assertEqual(version(self.original), 1)

    def test_01_old_flag_exposes_repair(self):
        self.assertEqual(flag_example(self.db), ["001"])

    def test_02_preserve_codes_and_null(self):
        upgrade(self.db)
        self.assertEqual(overview(self.db), [
            ("001","本草","在架",1), ("002","长河","借出",0), ("003","远山","待核对",0)])
        verify(self.db)

    def test_03_repair_excluded(self):
        upgrade(self.db)
        mark(self.db, "001", "repair")
        self.assertEqual(overview(self.db)[0], ("001", "本草", "维修中", 0))

    def test_04_reject_undefined_states(self):
        upgrade(self.db)
        before = overview(self.db)
        for state in ("typo", None, "lost"):
            with self.subTest(state=state), self.assertRaises(sqlite3.IntegrityError):
                mark(self.db, "001", state)
        self.assertEqual(before, overview(self.db))

    def test_05_old_query_stops(self):
        upgrade(self.db)
        with self.assertRaisesRegex(sqlite3.OperationalError, "no such table"):
            available(self.db)
        self.assertEqual(available(self.original), ["001"])

    def test_06_rollback_then_retry(self):
        with self.assertRaises(InterruptedError):
            upgrade(self.db, after_copy=stop)
        self.assertEqual(version(self.db), 1)
        self.assertEqual(rows(self.db), ROWS)
        upgrade(self.db)
        self.assertEqual(len(overview(self.db)), 3)

    def test_07_upgrade_twice(self):
        upgrade(self.db)
        mark(self.db,"001","repair")
        before = overview(self.db)
        upgrade(self.db)
        self.assertEqual(before, overview(self.db))

    def test_08_foreign_keys_required(self):
        upgrade(self.db)
        self.db.execute("PRAGMA foreign_keys=OFF")
        with self.assertRaises(ValueError):
            mark(self.db, "001", "typo")


if __name__ == "__main__":
    default = "v3" if Path(__file__).with_name("extra_checks.py").exists() else "v2"
    target = sys.argv[1] if len(sys.argv)>1 else default
    if target not in {"v2", "v3"}:
        raise SystemExit("用法：python checks.py [v2|v3]")
    tests = unittest.defaultTestLoader.loadTestsFromTestCase(UpgradeTests)
    if target == "v3":
        from extra_checks import ExtensionTests
        tests.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(ExtensionTests))
    outcome = unittest.TextTestRunner(verbosity=2).run(tests)
    count = 8 if target=="v2" else 10
    if not outcome.wasSuccessful() or outcome.testsRun!=count or outcome.skipped:
        raise SystemExit(1)
