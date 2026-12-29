"""v3 加入“遗失”，沿用单一状态列和已有的显示及借阅规则。"""
from contextlib import closing

from legacy import seed
from upgrade import clone, mark, overview, upgrade, verify, version


def extend(db):
    verify(db)
    if version(db) == 3:
        return
    if version(db) != 2:
        raise ValueError("扩展只接受本案例 v2 副本。")
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO states(code,label) VALUES('lost', '遗失')")
        db.execute("PRAGMA user_version=3")
        verify(db)


if __name__ == "__main__":
    with closing(seed()) as original, closing(clone(original)) as copy:
        upgrade(copy)
        mark(copy, "001", "repair")
        extend(copy)
        mark(copy, "002", "lost")
        for code, title, label, can_borrow in overview(copy):
            print(code, title, label, "可借" if can_borrow else "不可借")
