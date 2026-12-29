"""Read only the 19 reviewed public reports. Never enumerate live project files."""
import argparse
from pathlib import Path
import json
import re

import stories

ROOT=Path(__file__).resolve().parents[1]


def build():
    cases={}
    for code,(name,goal,_) in stories.SCENARIOS.items():
        steps=[]
        for i,stage in enumerate(getattr(stories,code)(),1):
            path=ROOT/"examples"/code/"reports"/f"{i:02d}.md"
            raw=path.read_text("utf8")
            rows=[[s.strip() for s in m.split("|")[1:-1]] for m in
                  re.findall(r"^\| 0[0-6] .+$",raw,re.M)]
            assert len(rows)==7 and all(len(row)==4 for row in rows)
            actions=stage["delta"]["actions"]
            assert all(f"**{a['do']}**。{a['why']}" in raw for a in actions)
            assert not any(x in raw for x in ("127.0.0.1","generationId","projectId","工作流/答卷"))
            steps.append(dict(phase=stage["phase"],title=stage["title"],prompt=stage["prompt"],
                              learned=stage["learned"],rows=rows,actions=actions,raw=raw))
        cases[code]=dict(name=name,goal=goal,steps=steps)
    template=Path(__file__).with_name("tour.template.html").read_text("utf8")
    data=json.dumps(cases,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    assert template.count("__STORIES__")==1
    return template.replace("__STORIES__",data).encode("utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="在本仓库重建派生的 examples/tour.html")
    args=parser.parse_args()
    if not __debug__:
        parser.error("请去掉 -O。")
    file=ROOT/"examples"/"tour.html"
    raw=build()
    if args.write:
        file.write_bytes(raw)
    assert file.read_bytes()==raw,"回放页和原报告不一致"
    print("19 份报表与单文件回放一致。")
