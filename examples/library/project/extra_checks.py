"""第三版新增验收，只在加入遗失状态之后提供。"""
from contextlib import closing
import sqlite3
import unittest

from legacy import ROWS, seed
from upgrade import clone, mark, overview, upgrade, verify, version


def rows(db):
    return db.execute("SELECT * FROM copies ORDER BY code").fetchall()


class ExtensionTests(unittest.TestCase):
    def test_09_lost_only_after_extension(self):
        from extend import extend
        with closing(seed()) as original, closing(clone(original)) as db:
            upgrade(db)
            mark(db, "001", "repair")
            extend(db)
            mark(db, "002", "lost")
            self.assertEqual(overview(db), [
                ("001","本草","维修中",0), ("002","长河","遗失",0), ("003","远山","待核对",0)])
            self.assertEqual(version(db), 3)
            self.assertEqual(ROWS, rows(original))

    def test_10_preserve_table_and_constraints(self):
        from extend import extend
        with closing(seed()) as original, closing(clone(original)) as db:
            upgrade(db)
            before = db.execute("PRAGMA table_info(catalog)").fetchall()
            extend(db)
            extend(db)
            self.assertEqual(db.execute("PRAGMA table_info(catalog)").fetchall(), before)
            self.assertEqual(db.execute("SELECT count(*) FROM states").fetchone()[0], 5)
            self.assertEqual(overview(db)[0][-1], 1)
            with self.assertRaises(sqlite3.IntegrityError):
                mark(db, "003", "typo")
            verify(db)
