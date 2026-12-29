"""借阅台账 v1。每次只用三条虚构馆藏，所有数据都在内存中。"""
import sqlite3

ROWS = [
    ("001", "本草", "shelf"),
    ("002", "长河", "loan"),
    ("003", "远山", None),
]


def seed():
    db = sqlite3.connect(":memory:", isolation_level=None)
    db.execute("""CREATE TABLE copies (
        code TEXT PRIMARY KEY NOT NULL,
        title TEXT NOT NULL,
        state TEXT CHECK (state IN ('shelf','loan'))
    )""")
    db.executemany("INSERT INTO copies VALUES (?,?,?)", ROWS)
    db.execute("PRAGMA user_version=1")
    return db


def available(db):
    return [r[0] for r in db.execute(
        "SELECT code FROM copies WHERE state='shelf' ORDER BY code")]


def flag_example(db):
    """反例。在一次性样本里给旧表加一列，旧查询根本不知道这个标记。"""
    db.execute("ALTER TABLE copies ADD COLUMN in_repair INTEGER DEFAULT 0")
    db.execute("UPDATE copies SET in_repair=1 WHERE code='001'")
    return available(db)


if __name__ == "__main__":
    conn = seed()
    try:
        print("旧查询给出的可借编号", available(conn))
        print("001 送修后，旧查询仍给出", flag_example(conn))
    finally:
        conn.close()
