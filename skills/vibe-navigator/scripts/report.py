"""Full reports from reviewed, project-local evidence. Never runs external tools."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from contextlib import nullcontext
from evidence import external_input, has_body, has_content, project_source, usable
from round_state import current, digest, publish, read_for_agent, safe, writer

RULES = (Path(__file__).resolve().parents[1]/"references/stages.md").read_text(encoding="utf-8")
STAGES = dict(re.findall(r"^## (\d\d) (.+)$", RULES, re.M))
LABEL = dict(re.findall(r"^\| (\d\d\.C?\d+) \| ([^|]+?) \|", RULES, re.M))
COVER = {"已批准","已核实"}
CHECK = COVER | {"部分","待确认","待判定","待复核","缺证","不适用","冲突"}
RISK = {"适用待验证","条件待核","机制相似","本地已复现","已处理待复测","范围内通过","不适用"}
RESULT = {
    "03":{"安装失败","启动失败","部分复现","已复现","无适用候选","未尝试"},
    "05":{"已实现","部分实现","未实现"},
    "06":{"通过","失败","部分通过","阻塞","未测","待体验"},
}
UNKNOWN = {"01":"决定待核","02":"未见结论","03":"未验证","04":"方案待核","05":"实现未知","06":"未见实测"}
GROUPS = ("checks","risks","results")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def excerpt(root, source):
    require(isinstance(source,list) and len(source)==3,"来源需为 [项目相对路径,起行,止行]")
    filename,a,b=source
    require(usable(filename) and type(a) is int and type(b) is int and 0<a<=b,"来源路径或行号无效")
    path=project_source(root,filename)
    lines=path.read_text(encoding="utf-8-sig").splitlines()
    require(b<=len(lines),"引文行号超出原文")
    quote="\n".join(lines[a-1:b])
    require(has_content(quote),f"{filename} L{a}–{b} 缺少可用内容")
    return quote


def validate(key,row,group):
    require(isinstance(row,dict) and usable(row.get("note")) and usable(key),"判断需有具体内容")
    status=row.get("state")
    allowed={"state","note","refs","stamps"}
    if group=="checks":
        require(key in LABEL and status in CHECK,"检查项或结论未知 "+key)
        require(".C" in key or status not in ("不适用","待判定"),"核心项不可自行排除")
        require(not (key.startswith("01.") and status=="已核实"),"需求决定需已批准或待确认")
        require(not (key.startswith(("03.","05.","06.")) and status=="已批准"),
                "批准记录不能证明真实执行")
    elif group=="risks":
        allowed.update({"upstream","test"})
        require(status in RISK and usable(row.get("test")),"风险需有适用判断和验证方法")
        if "upstream" in row:
            require(re.fullmatch(r"https://[^\s]+",row["upstream"]),"上游链接需可追踪")
    else:
        require(key in RESULT and status in RESULT[key],"实际结果无效 "+key)
    require(not set(row)-allowed,"记录中存在未知字段 "+key)
    require(isinstance(row.get("refs"),list) and row["refs"],"判断必须有本地来源 "+key)


def check_execution(key, status, quotes):
    """Check observations separately from expected counts and target exit codes."""
    plan = re.compile(r"\b(?:expected|planned|not run)\b|预期|预计|计划|应当|待执行|未执行|未实测|\[ \]", re.I)
    measured = re.compile(r"执行\s*[:：]?\s*[1-9]\d*|\b[1-9]\d* passed|"
                          r"(?:退出码|结束码|exit code)\s*[:：]?\s*\d+|"
                          r"(?:实际(?:执行|结果|输出)|实测结果|actual(?: result)?)"
                          r"\s*[:：]?\s*(?!待填|待定|未知|暂无|未填|todo|tbd)\w+", re.I)
    zero = re.compile(r"no tests (?:found|ran|collected)|collected 0 items|"
                      r"(?:共|执行|发现|运行)\s*[:：]?\s*0\s*(?:项|个|条|用例)|"
                      r"零用例|均为\s*0\s*条|\b0 tests? (?:run|executed)|\bran 0 tests?\b", re.I)
    positive = re.compile(r"执行\s*[:：]?\s*[1-9]\d*\s*(?:项|个|条|用例)|\b[1-9]\d* passed", re.I)
    observed=[]
    planned=False
    for q in quotes:
        for fragment in re.split(r"[\n。；;，,]|(?=\bactual\b|实际(?:执行|结果|输出)|实测结果)", q, flags=re.I):
            if plan.search(fragment):
                planned=True
            elif fragment.strip():
                observed.append(fragment.strip())
    require(not planned or any(measured.search(f) for f in observed),key+" 仅有预期或计划不能证明执行")
    if status in ("通过","范围内通过") or key=="06.2":
        require(not any(zero.search(f) for f in observed) or any(positive.search(f) for f in observed),
                "未执行用例，不能计为已验证")


def check_popularity(quotes):
    """Require evidence for the metrics, not a minimum star count."""
    text="\n".join(quotes).casefold()
    if re.search(r"无入围|未入围|零入围|无适用候选|未找到.{0,12}候选|"
                 r"(?:零|0)\s*(?:个)?(?:结果|命中|候选)|no (?:matches|candidates|results)",text):
        require(not re.search(r"(?:网络|检索|搜索|连接|查询).{0,5}(?:失败|异常|不可用|超时)|"
                              r"无法(?:访问|连接|检索)|rate limit|timed? out|限流|未检索",text),
                "02.3 检索受阻，不能据此登记零入围")
        return
    number=r"\d+(?:,\d{3})*(?:\.\d+)?\s*(?:k|m|万|千)?"
    star=r"(?:stars?|stargazers_count|星标数?|星数?|★|⭐)"
    fork=r"(?:forks?(?:_count)?|分叉数?|派生数?)"
    def metric(label):
        sep=r"""[\s"'=：:|*]*(?:有|为|约|个)?\s*"""
        return re.search(label+sep+number+"|"+number+sep+label,text)
    table=(re.search(star+r"\s*[/|]\s*"+fork,text)
           and re.search(number+r"\s*[/|]\s*"+number,text))
    require(table or metric(star) and metric(fork),"02.3 需引用 Stars 和 Forks 数量，缺项可保留为部分")
    require(re.search(r"(?<!\d)20\d\d[-./年]\d{1,2}[-./月]\d{1,2}(?!\d)",text)
            and re.search(r"维护|发布|发版|修复|归档|合并|提交|更新|维护者|release|commit|"
                          r"archived|pushed_at|merged|maintain",text),
            "02.3 需引用热度核查日期和维护情况")


def checked_quotes(root,key,row,group):
    """Recheck older history under the same rules that apply to new evidence."""
    quotes=[excerpt(root,r) for r in row["refs"]]
    require(any(has_body(q) for q in quotes), key+" 缺少实际正文，审批、日期或占位不能单独作为证据")
    if key=="02.3" and group=="checks" and row["state"] in COVER:
        check_popularity(quotes)
    if row["state"]=="已批准":
        require(any(re.search(r"已批准|已确认|规格通过|审核通过|已签署|\bapproved\b",line,re.I)
                    and not re.search(r"未批准|未确认|尚未|待批准|未通过|未签署|未获|"
                        r"not (?:yet )?approved|若已|假设已|是否已|如已|\[ \]|[?？]|"
                        r"模板|示例|已撤回|已撤销|已作废|已废弃|待确认|审批中",line,re.I)
                    for q in quotes for line in q.splitlines()),
                key+" 缺少明确批准依据，请先标待确认")
    needs_run=(group=="results" and row["state"] not in ("无适用候选","未尝试","未测","待体验")
               or group=="checks" and key in {"03.3","05.1","05.2","06.2","06.3"}
               and row["state"]=="已核实"
               or group=="risks" and row["state"] in {"本地已复现","范围内通过"})
    if needs_run:
        check_execution(key,row["state"],quotes)
    return quotes


def check_delta(root,patch):
    require(isinstance(patch,dict) and not set(patch)-set(GROUPS)-{"scope","actions","change"},
            "输入字段有误")
    if "scope" in patch:
        require(usable(patch["scope"]),"必须标明核查范围")
    for group in GROUPS:
        rows=patch.get(group,{})
        require(isinstance(rows,dict),"检查结果应按编号组织")
        for key,row in rows.items():
            if row is None:
                continue
            validate(key,row,group)
            quotes=checked_quotes(root,key,row,group)
            row["stamps"]=[digest(q.encode()) for q in quotes]
    if patch.get("change") is not None:
        c=patch["change"]
        require(isinstance(c,dict) and usable(c.get("title")) and usable(c.get("why"))
                and isinstance(c.get("affected"),list) and c["affected"]
                and all(k in LABEL for k in c["affected"]),"变更需指出影响及原因")
    require(isinstance(patch.get("actions",[]),list),"方向需为列表")
    for a in patch.get("actions",[]):
        require(isinstance(a,dict) and usable(a.get("do")) and usable(a.get("why")),
                "每个方向需有具体行动和理由")


def merge(state,patch):
    for key,val in patch.items():
        if key in GROUPS:
            for ident,item in val.items():
                if item is None:
                    state[key].pop(ident,None)
                else:
                    state[key][ident]=item
        elif val is None:
            state.pop(key,None)
        else:
            state[key]=val


def replay(history):
    state={g:{} for g in GROUPS}
    seq=0
    for path in sorted(history.glob("*.json")):
        seq+=1
        require(path.name==f"{seq:08d}.json","历史编号不连续，请核对记录")
        event=json.loads(safe(path).read_text(encoding="utf-8"))
        require(event["seq"]==seq and event["schema"]==1,"历史记录版本有误")
        merge(state,event["delta"])
    return state,seq


def delta(before,patch):
    changed={}
    for k,v in patch.items():
        if k in GROUPS:
            v={i:row for i,row in v.items() if row!=before[k].get(i)}
            if not v:
                continue
        if before.get(k)!=v:
            changed[k]=v
    return changed


def review(root,state):
    excerpts, stale={}, []
    for group in GROUPS:
        for key,row in state[group].items():
            validate(key,row,group)
            try:
                quotes=checked_quotes(root,key,row,group)
                if row["stamps"]!=[digest(q.encode()) for q in quotes]:
                    raise ValueError("引文变化")
                excerpts[group,key]=quotes
            except (ValueError,OSError):
                row["state"]="待复核"
                stale.append(key)
    return excerpts,stale


def marker(root):
    try:
        config=safe(root/"工作流"/"问卷"/"画像配置.json")
        state=current(config)
        if not state:
            return {"status":"未启动"}
        if not state["readable"]:
            return {"status":"待提交，答案不可读","id":state["generationId"]}
        record=read_for_agent(config,state["generationId"])
        if not record:
            return {"status":"待提交，答案不可读","id":state["generationId"]}
        stale=set(record["changedSinceGeneration"])
        values={a["id"]:a["value"] for a in record["answers"] if a["id"] not in stale}
        triggers=set()
        if "研究或复现" in values.get("purpose",[]):
            triggers.update(("01.C1","06.C3"))
        if values.get("old")=="是":
            triggers.update(("01.C2","04.C1","05.C2","06.C1"))
        if values.get("retain")=="是":
            triggers.add("04.C1")
        if values.get("offline")=="是":
            triggers.update(("01.C3","04.C3"))
        if values.get("personal")=="是":
            triggers.add("01.C3")
        changed=len(record["answers"])-len(values)
        status=f"已提交，已核对 {len(values)} 项"
        if changed:
            status+=f"，{changed} 项待复核"
        return {"status":status,"id":state["generationId"],"triggers":sorted(triggers),
                "deferred":len(record["deferred"]),"unanswered":len(record["unanswered"]),
                "inactive":len(record["inactive"])}
    except (ValueError,TypeError,KeyError,OSError,AttributeError,RecursionError):
        return {"status":"问卷或答卷校验异常，未采用"}


def apply_profile(state):
    # Apply verified, positive triggers to this view only. Never persist answer text.
    conflicts=[]
    for key in state["profile"].get("triggers",[]):
        previous=state["checks"].get(key)
        if previous and previous["state"]=="不适用":
            previous["state"]="冲突"
            conflicts.append(key)
        elif previous is None or previous["state"]=="待判定":
            state["checks"][key]={"state":"缺证","from_profile":True,
                "note":"本轮已提交回答触发，仍须核对实际材料。","refs":[]}
    return conflicts


def apply_attempt(state):
    """A recorded installation/startup failure always needs an explanation."""
    result=state["results"].get("03",{})
    if result.get("state") not in {"安装失败","启动失败"}:
        return
    blocker=state["checks"].get("03.C1",{})
    if blocker.get("state")=="不适用":
        blocker["state"]="冲突"
    elif not blocker or blocker["state"]=="待判定":
        state["checks"]["03.C1"]={"state":"缺证","refs":result["refs"],
            "note":"本次复现受阻，需记录报错、范围、已尝试的处理和仍未知的原因。"}


def refs(row):
    if row.get("from_profile"):
        return "00 项目画像，已通过提交校验"
    return "、".join(f"{p} L{a}–{b}" for p,a,b in row["refs"])


def outcome(stage,state,passed):
    result=state["results"].get(stage)
    if not result:
        if stage in ("01","04") and passed:
            return "材料齐备，决定状态见明细"
        if stage in ("01","04") and all(state["checks"].get(stage+"."+str(i),{}).get("state")=="已批准"
                                          for i in range(1,5)):
            return "核心已批准，见条件项"
        if stage=="02" and passed:
            return "调研记录齐备"
        return UNKNOWN[stage]
    status=result["state"]
    if status in ("已复现","已实现","通过") and not passed:
        return "局部有记录，整体待核"
    if status in ("安装失败","启动失败"):
        return status+"，未复现，功能未验证"
    return status


def summarize(state):
    checks=state["checks"]
    rows,missing,pending,details=[],[],[],[]
    no_candidate=state["results"].get("03",{}).get("state")=="无适用候选"
    attempted=any(checks.get(k,{}).get("state") in COVER|{"部分","冲突","待复核"}
                  for k in ("03.3","03.C1","03.C2","03.C3"))
    skipped=(no_candidate and not attempted
             and all(checks.get("02."+str(i),{}).get("state") in COVER for i in range(1,5)))
    for stage,name in STAGES.items():
        if stage=="03" and skipped:
            rows.append("| 03 复现与差距 | 不适用 | — | 有调研依据，无适用候选 |")
            continue
        required,done,issues,unknown=[],[],[],[]
        for key,label in LABEL.items():
            if key[:2]!=stage:
                continue
            row=checks.get(key,{})
            status=row.get("state","待判定" if ".C" in key else "缺证")
            if status=="不适用":
                continue
            if status=="待判定":
                unknown.append(label)
                continue
            required.append(key)
            if status in COVER:
                done.append(key)
            else:
                issues.append(label+"（"+status+"）")
        if issues:
            missing.append(f"- {stage} "+"、".join(issues))
        if unknown:
            pending.append(f"- {stage} "+"、".join(unknown))
        if any(checks.get(k,{}).get("state") in ("冲突","待复核") for k in required):
            material="待复核"
        elif not issues:
            material="条件待核" if unknown else "齐备"
        elif done or any(checks.get(k,{}).get("state") in {"待确认","部分"} for k in required):
            material="部分"
        else:
            material="未见有效证据"
        actual=outcome(stage,state,not issues and not unknown)
        if actual=="无适用候选" and not skipped:
            if attempted:
                material="待复核"
                actual="无候选与试跑记录冲突，待复核"
            else:
                actual="不适用依据不足，未验证"
        rows.append(f"| {stage} {name} | {material} | {len(done)}/{len(required)} | {actual} |")
    for group in ("results","checks"):
        for key,row in sorted(state[group].items()):
            if row["state"]=="待复核":
                details.append(f"- {key} 待复核，旧结论暂不采用。{refs(row)}")
            else:
                details.append(f"- {key} {row['state']} · {row['note']}（{refs(row)}）")
    return rows,missing,pending,details


def report(state):
    rows,missing,pending,details=summarize(state)
    lines=["# 项目进度","",state["scope"],"",
           "| 阶段 | 材料 | 必要项 | 结果或状态 |","|---|---|---|---|",
           "| 00 项目画像 | "+state["profile"]["status"]+" | — | 独立证据可继续核验 |",*rows,"",
           "必要项一栏为已核实项数 / 当前适用项数。尚未判定的条件另列。"]
    profile=state["profile"]
    if "triggers" in profile:
        lines+=["",f"画像本轮暂缓 {profile['deferred']} 项，未答 {profile['unanswered']} 项，未触发 {profile['inactive']} 项。"]
        if profile["triggers"]:
            lines+=["","画像触发的条件检查 · "+"、".join(k+" "+LABEL[k] for k in profile["triggers"])]
        if state.get("conflicts"):
            lines+=["","画像与原有排除依据冲突 · "+"、".join(state["conflicts"])+"。两边均保留，待复核。"]
    c=state.get("change")
    if c:
        lines+=["","## 本次变更 · "+c["title"],"",c["why"],""]
        for key in c["affected"]:
            row=state["checks"].get(key)
            status=row["state"] if row else ("待判定" if ".C" in key else "缺证")
            lines.append(f"- {key} {LABEL[key]} · {status}")
    for title,items in [("必要项缺口",missing),("条件待判定",pending)]:
        if items:
            lines+=["","## "+title,"",*items]
    if state["risks"]:
        lines+=["","## 工程风险与验证",""]
        for title,row in state["risks"].items():
            lines.append(f"- **{title}** · {row['state']}")
            if row["state"]!="待复核":
                lines.append("  - "+row["note"])
                lines.append("  - 验证建议 · "+row["test"])
            lines.append("  - 本地依据 · "+refs(row))
            if "upstream" in row:
                lines.append("  - [上游依据]("+row["upstream"]+")")
    if details:
        lines+=["","## 判断依据","",*details]
    lines+=["","## 可选方向",""]
    if state.get("actions"):
        if state["stale"]:
            lines+=["部分依据有变化，以下方向须结合新证据复核。",""]
        lines += [f"- **{a['do'].rstrip('。')}**。{a['why']}" for a in state["actions"]]
    else:
        if missing:
            lines+=["- 可先定位上述必要缺项的原始材料，避免把尚未找到的成果当作未完成。"]
        if pending:
            lines+=["- 可先核实与本次交付相关的待定条件，避免漏查或引入无关要求。"]
        if not missing and not pending:
            lines+=["- 可对照当前交付物核查执行结果，材料齐备本身不能证明验收通过。"]
    return "\n".join(lines)+"\n"


def copies(state,excerpts):
    for stage,name in STAGES.items():
        selected={}
        for key,row in sorted(state["checks"].items()):
            if key[:2]!=stage or row["state"] in ("缺证","待复核","待判定","不适用"):
                continue
            for loc,quote in zip(row["refs"],excerpts["checks",key]):
                selected.setdefault(tuple(loc),(quote,[]))[1].append(key+" "+row["state"])
        if selected:
            lines=[f"# {stage} {name} · 原文整理副本","",state["scope"],"",
                   "标签仅描述证据状态。引文按来源保留，批准仅限原决定范围。以当前进度报告核对有效性。"]
            for (path,a,b),(quote,tags) in selected.items():
                lines+=["","## "+"、".join(tags),"",f"{path} L{a}–{b}",""]
                lines.extend("    "+line for line in quote.split("\n"))
            yield f"{stage}-{name}.md","\n".join(lines)+"\n"


def render_file(path,content):
    safe(path)
    raw=content.encode()
    stamp=f"<!-- vibe-navigator {digest(raw)} -->\n".encode()
    if path.exists():
        old=path.read_bytes()
        if old==stamp+raw:
            return
        head,_,body=old.partition(b"\n")
        if head!=f"<!-- vibe-navigator {digest(body)} -->".encode():
            print("保留已有文件，需人工核对差异："+str(path),file=sys.stderr)
            return
    temp=tempfile.NamedTemporaryFile(dir=path.parent,delete=False)
    try:
        with temp:
            temp.write(stamp+raw)
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp.name,path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def run(root,patch,save):
    root=root.resolve(strict=True)
    require(root.is_dir() and len(STAGES)==6 and len(LABEL)==42,"项目或检查规则不可用")
    base=safe(root/"工作流")
    history=safe(base/"历史")
    documents=safe(base/"标准产物")
    check_delta(root,patch)
    if save:
        history.mkdir(parents=True,exist_ok=True)
        safe(history/".lock").touch(exist_ok=True)
    with writer(history/".lock") if save else nullcontext():
        previous,seq=replay(history)
        patch.setdefault("scope",previous.get("scope",root.name))
        if seq and patch["scope"]!=previous["scope"]:
            # A fresh scope gets only explicitly reviewed evidence from the old one.
            for group in GROUPS:
                for key in previous[group]:
                    patch.setdefault(group,{}).setdefault(key,None)
            patch.setdefault("actions",[])
            patch.setdefault("change",None)
        elif patch.get("change") and patch["change"]!=previous.get("change"):
            for key in patch["change"]["affected"]:
                if key in previous["checks"] and key not in patch.get("checks",{}):
                    patch.setdefault("checks",{})[key]=dict(previous["checks"][key], state="待复核")
                if key[:2] in previous["results"]:
                    patch.setdefault("results",{}).setdefault(key[:2],None)
            patch.setdefault("actions",[])
        patch["profile"]=marker(root)
        changed=delta(previous,patch)
        merge(previous,changed)
        state=json.loads(json.dumps(previous,ensure_ascii=False))
        excerpts,stale=review(root,state)
        state["conflicts"]=apply_profile(state)
        apply_attempt(state)
        state["stale"]=sorted(stale)
        if previous.get("stale")!=state["stale"]:
            changed["stale"]=state["stale"]
        report_text=report(state)
        if save:
            if changed:
                publish(history/f"{seq+1:08d}.json",dict(schema=1,seq=seq+1,
                    checkedAt=datetime.now().astimezone().isoformat(timespec="seconds"),delta=changed))
            render_file(base/"当前进度.md",report_text)
            valid_copies=dict(copies(state,excerpts))
            for name,content in valid_copies.items():
                documents.mkdir(exist_ok=True)
                render_file(documents/name,content)
            for stage,name in STAGES.items():
                old=safe(documents/f"{stage}-{name}.md")
                if old.name not in valid_copies and old.is_file():
                    body=old.read_text(encoding="utf-8").partition("\n")[2]
                    if not body.startswith("> 历史摘录"):
                        render_file(old,"> 历史摘录 · 本阶段已无有效引用，以下内容不可用于当前判断。\n\n"+body)
    return report_text


def main():
    p=argparse.ArgumentParser(description="核验 Agent 登记的本地证据，回放历史并生成全量进度报表")
    p.add_argument("--project",required=True,type=Path)
    p.add_argument("--input",help="本次变化 JSON 路径，- 代表标准输入")
    p.add_argument("--save",action="store_true",help="保存有效变化、整理副本与当前报表")
    args=p.parse_args()
    patch={}
    if args.input:
        if args.input=="-":
            raw=sys.stdin.read()
        else:
            source=external_input(Path(args.input))
            raw=source.read_text(encoding="utf-8-sig")
        patch=json.loads(raw)
    print(run(args.project,patch,args.save),end="")


if __name__=="__main__":
    try:
        main()
    except (ValueError,TypeError,OSError,KeyError,AttributeError) as exc:
        sys.exit(f"未生成可靠报告，请核对输入和现有文件。{exc}")
