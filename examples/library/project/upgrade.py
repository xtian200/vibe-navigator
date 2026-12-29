"""借阅台账 v2。演示只在内存副本中运行。"""
from contextlib import closing
import sqlite3

from legacy import seed

STATES = (("shelf", "在架"), ("loan", "借出"), ("repair", "维修中"),
          ("unknown", "待核对"))


def version(db):
    return db.execute("PRAGMA user_version").fetchone()[0]


def clone(db):
    copy = sqlite3.connect(":memory:", isolation_level=None)
    db.backup(copy)
    copy.execute("PRAGMA foreign_keys=ON")
    return copy


def verify(db):
    keys = db.execute("PRAGMA foreign_keys").fetchone()[0]
    violations = db.execute("PRAGMA foreign_key_check").fetchall()
    integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
    if not keys or violations or integrity != "ok":
        raise ValueError("请检查外键开关、关联和表完整性。")


def upgrade(db, *, after_copy=None):
    """入参仅为本案例生成的副本，失败时整体回滚。"""
    verify(db)
    if version(db) == 2:
        return
    if version(db) != 1:
        raise ValueError("只处理本案例 v1 副本。")
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE states (code TEXT PRIMARY KEY NOT NULL, label TEXT NOT NULL)")
        db.executemany("INSERT INTO states VALUES(?,?)", STATES)
        db.execute("""CREATE TABLE catalog (
            code TEXT PRIMARY KEY NOT NULL, title TEXT NOT NULL,
            status TEXT NOT NULL REFERENCES states(code)
        )""")
        db.execute("""INSERT INTO catalog
            SELECT code,title,COALESCE(state, 'unknown') FROM copies""")
        if after_copy:
            after_copy()
        db.execute("DROP TABLE copies")
        db.execute("PRAGMA user_version=2")
        verify(db)


def mark(db, code, state):
    if version(db) not in (2, 3):
        raise ValueError("不支持该库版本。")
    verify(db)
    changed = db.execute("UPDATE catalog SET status=? WHERE code=?", (state, code))
    if changed.rowcount != 1:
        raise KeyError(code)


def overview(db):
    return db.execute("""SELECT c.code, c.title, s.label, c.status='shelf'
        FROM catalog AS c JOIN states AS s ON s.code=c.status ORDER BY c.code""").fetchall()


if __name__ == "__main__":
    with closing(seed()) as original, closing(clone(original)) as copy:
        upgrade(copy)
        mark(copy, "001", "repair")
        for code, title, label, can_borrow in overview(copy):
            print(code, title, label, "可借" if can_borrow else "不可借")
