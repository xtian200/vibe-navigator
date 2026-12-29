"""在一个新临时库里测 sqlite-utils 的改名行为。不会接受用户数据库路径。"""
from contextlib import closing
from importlib.metadata import version
from pathlib import Path
import json
import sqlite3
import subprocess
import sys
import tempfile

from project.legacy import seed, ROWS


def probe():
    package = version("sqlite-utils")
    if package not in {"3.38", "4.4"}:
        raise SystemExit("本组对照只核对 sqlite-utils 3.38 或 4.4。")
    with tempfile.TemporaryDirectory(prefix="vn-sql-") as temp:
        path = Path(temp) / "fixture.sqlite"
        with closing(seed()) as source, closing(sqlite3.connect(path)) as copy:
            source.backup(copy)
        result = subprocess.run([sys.executable, "-m", "sqlite_utils", "transform",
            str(path), "copies", "--rename", "state", "status"],
            capture_output=True, timeout=30)
        result.check_returncode()
        with closing(sqlite3.connect(path)) as conn:
            rows = conn.execute("SELECT code, title, status FROM copies ORDER BY code").fetchall()
            ddl = conn.execute("SELECT sql FROM sqlite_master WHERE name='copies'").fetchone()[0]
            observed = {}
            for status in ["shelf", "typo", "repair"]:
                try:
                    conn.execute("INSERT INTO copies VALUES ('004','短笛',?)", (status,))
                    observed[status] = "接受"
                except sqlite3.IntegrityError:
                    observed[status] = "拒绝"
                finally:
                    conn.rollback()
        print(json.dumps(dict(sqlite_utils=package, sqlite=sqlite3.sqlite_version,
            python=sys.version.split()[0], exit=result.returncode, rows=rows, ddl=ddl,
            inserts=observed), ensure_ascii=False))
        old = "接受" if package == "3.38" else "拒绝"
        if rows != ROWS or observed != {"shelf":"接受","typo":old,"repair":old}:
            raise SystemExit("观察结果与已记录的样本不同，请复核。")


if __name__ == "__main__":
    probe()
