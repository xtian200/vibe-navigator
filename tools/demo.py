"""Build isolated learning projects and check the published snapshots with the real CLI."""
from argparse import ArgumentParser
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from copy import deepcopy
from types import SimpleNamespace

import stories

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "vibe-navigator" / "scripts"
PY = [sys.executable, "-B", "-X", "utf8"]


def call(script, project, *arguments, data=None, expected=0):
    cmd = [*PY, str(SCRIPTS / script), *arguments, "--project", str(project)]
    r = subprocess.run(cmd, capture_output=True, input=data, encoding="utf8", timeout=30)
    if r.returncode != expected:
        raise RuntimeError(f"{script} 退出码 {r.returncode}。{r.stderr}")
    return r.stdout


def intake(project, *args, expected=0):
    return json.loads(call("intake.py",project,*args,expected=expected))


def configure(project, key, nonce=""):
    info = intake(project,"prepare")
    assert info["status"] == "not_started"
    path = Path(info["config"])
    config = json.loads(path.read_bytes())
    lines = (project / "notes.md").read_text("utf8").splitlines()
    scope,_,title = stories.SCENARIOS[key]
    config.update(project=scope + (" · 合成演练 " + nonce if nonce else " · 案例练习"),
                  version=title, documents={"notes":{"path":"notes.md","anchors":[lines[3]]}})
    for item in config["items"]:
        tip = stories.PREFILL[key].get(item["id"])
        if tip:
            line,value = tip
            quote = lines[line-1]
            item["evidence"] = [dict(document="notes", quote=quote, answer=value or quote)]
    path.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding="utf8")


@contextmanager
def receiver(project, key, enabled, synthetic):
    if not enabled:
        yield None
        return
    nonce = secrets.token_hex(6) if synthetic else ""
    configure(project,key,nonce)
    proc = subprocess.Popen([*PY,str(SCRIPTS/"intake.py"),"start","--project",str(project)],
        stdout=subprocess.PIPE, encoding="utf8")
    try:
        line = proc.stdout.readline()
        if not line:
            raise RuntimeError("接收程序未就绪。")
        state = json.loads(line)
        assert state["status"] == "waiting" and state["readable"] is False
        assert intake(project,"status")["readable"] is False
        if synthetic:
            pending = intake(project,"read",state["form"],expected=2)
            assert "answers" not in pending and pending["readable"] is False
        yield SimpleNamespace(state=state,nonce=nonce)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        proc.stdout.close()


def submit_example(project,key,live,output):
    # Test mode is restricted to a fresh temporary project. No user path is accepted.
    cfg = dict(key=key,nonce=live.nonce,url=live.state["url"],
               shot=str(output/"prefill.png") if output else None)
    subprocess.run(["node",str(ROOT/"tools/form-test.cjs")],input=json.dumps(cfg),
                   encoding="utf8",check=True,timeout=45)
    state = intake(project,"status")
    assert state["readable"] is True and state["status"]=="submitted"
    assert state["form"] == live.state["form"]
    doc = intake(project,"read",state["form"])
    assert len(doc["answers"])==6 and not doc["changedSinceGeneration"]
    assert {a["id"] for a in doc["answers"]}==set(stories.PREFILL[key])|{"device"}


def materialize(project,delta):
    """Expand reviewed line selectors without changing the source text."""
    patch = deepcopy(delta)
    for group in ("checks","results","risks"):
        for item in patch.get(group,{}).values():
            refs=[]
            for span in item.pop("sources"):
                name,_,lines=span.partition(":")
                length=len((project/name).read_text(encoding="utf8").splitlines())
                a,b = tuple(map(int,lines.split("-"))) if lines else (1,length)
                assert 0<a<=b<=length,span
                refs.append([name,a,b])
            item["refs"]=refs
    return patch


def save(project,patch,n):
    reports=project/"工作流"/"历史"
    count=lambda:len(list(reports.glob("*.json")))
    req=json.dumps(patch,ensure_ascii=False)
    preview=call("report.py",project,"--input","-",data=req)
    assert count()==n-1
    saved=call("report.py",project,"--input","-","--save",data=req)
    assert saved==preview==call("report.py",project,"--save")
    assert count()==n
    lines=re.findall(r"^\| 0[0-6] .+$", saved, re.M)
    assert len(lines)==7 and saved.index(lines[-1])<saved.index("## 可选方向")
    return saved


def initial_page(src):
    first=src.replace("课前练一轮错题","把错题带到下一节课前")
    first=first.replace('<h1 id="question"></h1>', '<h2 id="question"></h2>')
    first=first.replace('<h1 id="summary">这轮练完了</h1>','<h2 id="summary">这轮练完了</h2>')
    assert hashlib.sha256(first.encode()).hexdigest()=="1860f7a599741c7430461dc9a3ce482c19b0984b4b4883bd9cc5b85f73479983"
    return first

def run(project,key,limit=None,manual=False,synthetic=False,export=None,compare=False):
    src=ROOT/"examples"/key
    snapshots=src/"reports"
    flow=getattr(stories,key)()
    if limit is not None and not 1<=limit<=len(flow):
        raise ValueError(f"{key} 的步数须为 1 到 {len(flow)}")
    output=None
    if export:
        output=export/key
        output.mkdir(parents=True,exist_ok=False)
    if manual or not synthetic and not compare:
        print("新练习目录",project,flush=True)
    before={}
    def add(names):
        for name in names:
            f=src/"project"/name
            raw=f.read_bytes()
            if name=="cards.html":
                raw=initial_page(raw.decode("utf8")).encode("utf8")
            assert not (project/name).exists()
            (project/name).write_bytes(raw)
            before[name]=raw

    add(flow[0]["add"])
    with receiver(project,key,manual or synthetic,synthetic) as form:
        for index,row in enumerate(flow[:limit],1):
            if index>1:
                add(row["add"])
            if key=="cards" and index==8:
                name="cards.html"
                assert (project/name).read_bytes()==before[name]
                before[name]=(src/"project"/name).read_bytes()
                (project/name).write_bytes(before[name])
            patch=materialize(project,row["delta"])
            if index==1:
                patch["scope"]=stories.SCENARIOS[key][0]+" · 隔离教学项目"
            saved=save(project,patch,index)
            assert all((project/path).read_bytes()==raw for path,raw in before.items())
            line=lambda i:next(x for x in saved.splitlines() if x.startswith("| "+i+" "))
            print(f"{index:02}  {row['title']}   {line(row['phase']).strip('| ')}",flush=True)
            if output:
                (output/f"{index:02}.md").write_bytes(saved.encode())
            if compare and synthetic:
                expected=(snapshots/f"{index:02}.md").read_text("utf8")
                assert saved==expected, f"{key} 第 {index} 步与仓库记录不一致"
            if index==1 and form:
                assert "待提交，答案不可读" in line("00")
                if synthetic:
                    submit_example(project,key,form,output)
                elif manual:
                    print("在浏览器打开下方地址，手动确认或修改案例画像，再提交。Ctrl+C 可停止。",flush=True)
                    print(form.state["url"],flush=True)
                    while True:
                        wait=subprocess.run([*PY,str(SCRIPTS/"intake.py"),"wait",form.state["form"],
                            "--project",str(project),"--timeout","120"],stdout=subprocess.DEVNULL)
                        if wait.returncode==0:
                            break
                        if wait.returncode!=2:
                            raise RuntimeError("当前轮校验未通过。")
            if index==2 and form:
                assert "已提交" in line("00")
                if synthetic:
                    assert "已核对 6 项" in line("00")
                    assert ("04.C3" if key=="cards" else "05.C2") in saved
            if manual:
                continue
            if key=="cards":
                if index>=4: assert "5/5" in line("03") and "未复现，功能未验证" in line("03")
                if index==7: assert "失败" in line("06")
                if index==8: assert "待复核" in line("06") and "未见实测" in line("06")
                if index==9: assert "待体验" in line("06")
            else:
                if index>=4: assert "已复现" in line("03")
                if index in (7,10): assert "5/5" in line("06") and "通过" in line("06")
                if index==8: assert "1/5" in line("06") and "未见实测" in line("06")
    files=list((project/"工作流"/"标准产物").glob("*.md"))
    if limit is None:
        assert len(files)==6
    if export:
        shutil.copyfile(next(p for p in files if p.name.startswith("01-")),output/"requirements.md")
    if not synthetic and not compare:
        print("打开",project/"工作流"/"当前进度.md")
        if not manual:
            print("当前只回放案例证据，00 未启动。要亲自提交可另运行 --form。")


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("case",choices=["cards","library","verify"])
    parser.add_argument("--step",type=int,help="仅回放到指定步")
    parser.add_argument("--form",action="store_true",help="本人填写教学项目的真实问卷")
    parser.add_argument("--browser",action="store_true",help="verify 时让 Chrome 在临时项目提交合成样本")
    parser.add_argument("--export",type=Path,help="为浏览器测试导出新证据目录，不覆盖现有目录")
    args=parser.parse_args()
    if not __debug__:
        parser.error("请去掉 Python -O 参数。")
    if args.case=="verify":
        if args.form or args.step is not None or (args.export and not args.browser):
            parser.error("verify 支持 --browser 和可选的新 --export 目录")
        if args.export:
            args.export.mkdir(parents=True,exist_ok=False)
        for key in stories.SCENARIOS:
            with tempfile.TemporaryDirectory(prefix="vn-story-") as tmp:
                run(Path(tmp).resolve(),key,synthetic=args.browser,export=args.export,compare=not args.export)
        print("两条路线通过。"+("已用合成问卷验证提交。" if args.browser else "未启动问卷和浏览器。"))
    else:
        if args.browser or args.export or (args.form and args.step==1):
            parser.error("手动练习可以指定 --step；--form 至少需两步。")
        base=ROOT/"lab"
        base.mkdir(exist_ok=True)
        run(Path(tempfile.mkdtemp(prefix=args.case+"-",dir=base)).resolve(),args.case,
            limit=args.step,manual=args.form)


if __name__=="__main__":
    main()
