"""Build one offline questionnaire from reviewed, project-relative evidence."""

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path, PureWindowsPath
import secrets
import sys
from evidence import external_input, has_body, project_source


HERE = Path(__file__).resolve().parent
TOKEN = "__INTAKE_DATA__"


def project_paths(config):
    config = external_input(config, config=True)
    settings = json.loads(config.read_text(encoding="utf-8-sig"))
    root = (config.parent / required_text(settings["root"], "项目目录")).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("目标项目不可用")
    forms, inbox = (root / "工作流" / name for name in ("问卷", "答卷"))
    if any(path.resolve() != path for path in (forms, inbox)):
        raise ValueError("工作流目录包含路径重定向，请核对项目")
    return root, forms, inbox


def required_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} 必须填写有效文本")
    return value


def unique_block(lines, quote):
    """Match entire source lines, retaining the original indentation and scope."""
    block = quote.splitlines()
    hits = [i for i, line in enumerate(lines)
            if line == block[0] and lines[i:i + len(block)] == block]
    if len(hits) != 1:
        raise ValueError("引文缺失、变动或出现多次")
    begin = hits[0]
    return begin + 1, begin + len(block)


def load_document(root, doc):
    name = required_text(doc["path"], "来源路径")
    file = project_source(root, name)
    relative = PureWindowsPath(name)
    lines = file.read_text(encoding="utf-8-sig").splitlines()
    for anchor in doc.get("anchors", []):
        unique_block(lines, required_text(anchor, "版本或确认依据"))
    title = next((s[2:].strip() for s in lines if s.startswith("# ")), file.name)
    return relative.as_posix(), lines, title


def usable(value, kind, options):
    if kind == "multi":
        return isinstance(value, list) and bool(value) and all(v in options for v in value)
    if kind == "select":
        return value in options
    if kind == "bool":
        return value in ("是", "否")
    return (isinstance(value, str) and len(value) <= 4000
            and bool(value.strip(" \t\r\n.。…—_?？-"))
            and value.strip().lower() not in {
                "", "待填", "待填写", "待定", "待补充", "暂无", "todo", "tbd",
                "n/a", "未知", "暂不确定"
            })


def make_item(question, documents, profile):
    item = {k: required_text(question[k], k) for k in ("id", "label", "type")}
    kind = item["type"]
    if kind not in ("text", "bool", "select", "multi"):
        raise ValueError(f"不支持的题型 {kind}")
    options = question.get("options")
    if kind in ("multi", "select"):
        if not isinstance(options, list) or not options:
            raise ValueError("选择题缺少选项")
        item["options"] = [required_text(v, "选项") for v in options]
    item.update(answer=None, sources=[], status="unknown")
    answers = []
    for ev in question.get("evidence", []):
        material = documents.get(ev["document"])
        if material is None:
            item["note"] = "来源不可用，或版本与确认记录发生变化。请核对。"
            continue
        path, lines, title = material
        quote = required_text(ev["quote"], "引文")
        try:
            start, end = unique_block(lines, quote)
        except ValueError:
            item["note"] = "原文发生变化、缺失或有多处匹配。请重新核对。"
            continue
        item["sources"].append(dict(path=path, title=title, start=start, end=end,
                                    quote="\n".join(lines[start-1:end])))
        if (not usable(quote, "text", None) or not has_body(quote)
                or not usable(ev.get("answer"), kind, options)):
            item["note"] = "现有材料未提供可用答案。"
        else:
            answers.append(ev["answer"])
    if answers and any(value != answers[0] for value in answers):
        item["note"] = "已登记来源给出了不同答案。请核对适用范围。"
    if "note" in item:
        item["status"] = "review"
    elif answers:
        item.update(status="found", answer=answers[0])
    # Ignore the generation time and pure line shifts. Compare actual evidence.
    stamp = {**profile, **item, "sources": [
        (s["path"], s["quote"]) for s in item["sources"]
    ]}
    item["fingerprint"] = hashlib.sha256(json.dumps(stamp, sort_keys=True).encode()).hexdigest()
    return item


def assemble(config, now):
    config = external_input(config, config=True)
    data = json.loads(config.read_text(encoding="utf-8-sig"))
    if data["schema"] != 1:
        raise ValueError("不支持该配置版本")
    profile = {k: required_text(data[k], k) for k in ("projectId", "project", "version")}
    root = (config.parent / required_text(data["root"], "项目目录")).resolve()
    documents = {}
    for name, doc in data["documents"].items():
        try:
            documents[name] = load_document(root, doc)
        except (OSError, ValueError, RuntimeError):
            documents[name] = None
    items = [make_item(q, documents, profile) for q in data["items"]]
    if not items or len({item["id"] for item in items}) != len(items):
        raise ValueError("问卷为空或题目 ID 重复")
    items.sort(key=lambda item: item["status"] != "found")
    return dict(schema=1, **profile, generatedAt=now.isoformat(timespec="seconds"),
                generationId=secrets.token_hex(16), items=items)


def generate(config, template, out_dir, answers=None, *, receiver=None, previous=None):
    now = datetime.now().astimezone()
    payload = assemble(config, now)
    if receiver:
        payload["receiver"] = receiver
    if answers is not None:
        if receiver:
            raise ValueError("正式问卷只允许带入本项目已提交、可读的上一轮答卷")
        backup = external_input(answers)
        if backup.suffix.lower() != ".json":
            raise ValueError("静态预览只接受独立的 JSON 备份，项目答卷须通过 read 核验")
        if backup.stat().st_size > 1_000_000:
            raise ValueError("答卷过大，请选择本问卷导出的 JSON")
        previous = json.loads(backup.read_text(encoding="utf-8-sig"))
    if previous is not None:
        old = previous
        if not isinstance(old, dict) or any(old.get(k) != payload[k] for k in ("schema","projectId","version")):
            raise ValueError("答卷项目、版本或格式不匹配，未生成新文件")
        if not isinstance(old.get("answers"), list) or not old["answers"]:
            raise ValueError("没有可带入的回答")
        # Carry only the expected fields, without embedding unrelated file content.
        payload["previous"] = {key:old[key] for key in ("schema","projectId","version","exportedAt")}
        payload["previous"]["answers"] = [
            {k:a[k] for k in ("id","fingerprint","value","status")} for a in old["answers"]
        ]
        payload["previousName"] = answers.name if answers else old["generationId"] + ".json"
    page = external_input(template).read_text(encoding="utf-8-sig")
    page = page.replace("__SUBMIT_ORIGIN__", "http://127.0.0.1:"+str(receiver["port"]) if receiver else "'none'")
    if page.count(TOKEN) != 1:
        raise ValueError("问卷模板必须包含且只包含一个数据占位符")
    embedded = json.dumps(payload, ensure_ascii=False).translate(
        {ord(ch): f"\\u{ord(ch):04x}" for ch in "<>&\u2028\u2029"})
    out_dir.mkdir(exist_ok=True, parents=True)
    target = out_dir / f"00-项目画像-{now:%Y%m%d-%H%M%S}-{payload['generationId'][:8]}.html"
    with target.open("x", encoding="utf-8") as file:
        file.write(page.replace(TOKEN, embedded))
    return target.resolve()


def main():
    parser = argparse.ArgumentParser(description="校验来源并生成新的离线项目画像问卷")
    parser.add_argument("--config", type=Path)
    parser.add_argument("--template", type=Path, default=HERE / "form.template.html")
    parser.add_argument("--out-dir", type=Path, help="可选的独立静态预览输出目录")
    parser.add_argument("--answers", type=Path, help="仅供静态预览测试，同项目同版本的 JSON 备份")
    args = parser.parse_args()
    try:
        if args.out_dir:
            print(generate(args.config or HERE/"project.json", args.template, args.out_dir, args.answers))
        else:
            if args.answers or args.template != HERE/"form.template.html":
                parser.error("自定义模板与外部答卷仅适用于 --out-dir 静态预览")
            from intake import main as intake_main
            return intake_main(["start"] + (["--config", str(args.config)] if args.config else []))
    except (OSError, TypeError, ValueError, KeyError) as exc:
        print(f"生成失败：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
