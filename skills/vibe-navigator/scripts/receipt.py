"""Validate one questionnaire submission and publish its immutable local receipt."""

import json
import os
import re
import tempfile
from copy import deepcopy
from datetime import datetime
from pathlib import Path

from generate import usable


_CONTEXT = ("schema", "projectId", "version", "generationId")
_RESEARCH = {"researchQuestion", "benchmark"}
_ANSWER_KEYS = {"id", "fingerprint", "value", "status"}
_STATUSES = ("已确认", "已修正", "本次填写")


def _valid(question, value):
    if not usable(value, question["type"], question.get("options")):
        return False
    if isinstance(value, list):
        return len(set(value)) == len(value)
    if question["type"] == "text":
        # A browser's textarea limit counts UTF-16 code units.
        try:
            return (value.strip().lower() not in {"na", "n a"}
                    and re.search(r"[^\s.。…—_?？-]", value) is not None
                    and len(value.encode("utf-16-le")) <= 8000)
        except UnicodeEncodeError:
            return False
    return True


def _previous(model, items):
    """The form imports one compatible set of answers, or none at all."""
    previous = model.get("previous")
    if (not isinstance(previous, dict)
            or type(previous.get("schema")) is not int
            or any(previous.get(k) != model[k] for k in ("schema", "projectId", "version"))
            or not isinstance(previous.get("answers"), list)
            or not isinstance(previous.get("exportedAt"), str)):
        return {}
    try:
        datetime.fromisoformat(previous["exportedAt"].replace("Z", "+00:00"))
    except ValueError:
        return {}
    accepted = {}
    for row in previous["answers"]:
        if not isinstance(row, dict):
            return {}
        key = row.get("id")
        if (not isinstance(key, str) or key not in items or key in accepted
                or row.get("status") not in _STATUSES
                or not isinstance(row.get("fingerprint"), str)
                or not _valid(items[key], row.get("value"))):
            return {}
        accepted[key] = {k: row[k] for k in _ANSWER_KEYS}
    return accepted


def _prefill(question, prior):
    """Only answers shown in the confirmation area can be confirmed or edited."""
    if prior is not None:
        if (prior["fingerprint"] != question["fingerprint"]
                or question["status"] == "review"
                or question["answer"] is not None and question["answer"] != prior["value"]):
            return None
        return prior["value"]
    return question["answer"] if question["status"] == "found" else None


def _validate(model, body, items, prefills):
    if not isinstance(body, dict) or set(body).difference(_CONTEXT, {"answers", "deferred"}):
        raise ValueError("答卷格式不正确，请使用当前问卷重新提交。")
    if type(body.get("schema")) is not int or any(body.get(k) != model[k] for k in _CONTEXT):
        raise ValueError("答卷与本次项目、版本或问卷编号不符，请核对问卷。")
    rows, deferred = body.get("answers"), body.get("deferred", [])
    if not isinstance(rows, list) or not isinstance(deferred, list):
        raise ValueError("回答和暂缓项须为列表。")
    if not rows:
        raise ValueError("尚无有效回答，请确认或填写至少一项再提交。")
    answers = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != _ANSWER_KEYS:
            raise ValueError("回答字段不完整或含额外信息，请重新提交。")
        key = row["id"]
        if not isinstance(key, str) or key not in items or key in answers:
            raise ValueError("题目不在本次问卷内，或同一题出现多次。")
        question, value = items[key], row["value"]
        if row["fingerprint"] != question["fingerprint"]:
            raise ValueError(f"“{question['label']}”的依据已变化，请重新核对。")
        if not _valid(question, value):
            raise ValueError(f"“{question['label']}”含空值、占位文字或无效选项，请修正或留空。")
        expected = ("本次填写" if prefills[key] is None else
                    "已确认" if prefills[key] == value else "已修正")
        if row["status"] != expected:
            raise ValueError(f"“{question['label']}”的回答状态与本轮预填依据不符，请重新核对。")
        answers[key] = dict(row)

    paused = set()
    for key in deferred:
        if (not isinstance(key, str) or prefills.get(key) is None
                or key in answers or key in paused):
            raise ValueError("暂缓项无效、重复或已经回答，请检查。")
        paused.add(key)
    inactive = set()
    if "研究或复现" not in answers.get("purpose", {}).get("value", []):
        inactive = _RESEARCH.intersection(items)
        if inactive.intersection(answers) or inactive.intersection(paused):
            raise ValueError("研究题需要先选择或确认“研究或复现”用途，请核对后提交。")
    return {
        "answers": [answers[k] for k in items if k in answers],
        "deferred": [k for k in items if k in paused],
        "unanswered": [k for k in items if k not in answers and k not in paused and k not in inactive],
        "inactive": [k for k in items if k in inactive],
    }


def _build(model, body, timestamp):
    generation = model["generationId"]
    if not isinstance(generation, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", generation):
        raise ValueError("本轮问卷编号无效，请重新生成。")
    items = {q["id"]: q for q in model["items"]}
    previous = _previous(model, items)
    prefills = {k: _prefill(q, previous.get(k)) for k, q in items.items()}
    result = _validate(model, body, items, prefills)
    receipt = {k: model[k] for k in _CONTEXT}
    receipt.update(status="submitted", readable=True,
                   project=model["project"], generatedAt=model.get("generatedAt"),
                   submittedAt=timestamp, exportedAt=timestamp, **result)
    supplied = {a["id"]: a["value"] for a in result["answers"]}
    # Evidence comes exclusively from the server's generation snapshot. Null
    # means comparison is unavailable, never an implicit "no" or an answer.
    receipt["evidence"] = {
        q["id"]: {
            "label": q["label"], "sourceStatus": q["status"], "sources": q["sources"],
            "documentAnswer": q["answer"], "prefill": prefills[q["id"]], "note": q.get("note"),
            "previous": ({
                **previous[q["id"]], "file": model.get("previousName"),
                "exportedAt": model["previous"]["exportedAt"],
            } if q["id"] in previous else None),
            "differsFromPrefill": (
                supplied[q["id"]] != prefills[q["id"]]
                if q["id"] in supplied and prefills[q["id"]] is not None else None
            ),
        }
        for q in model["items"]
    }
    return deepcopy(receipt)


def validate_record(model: dict, record: dict) -> dict:
    """Check the entire stored record against its original form snapshot."""
    try:
        timestamp = record["submittedAt"]
        dt = datetime.fromisoformat(timestamp)
        if dt.tzinfo is None or dt.isoformat(timespec="seconds") != timestamp:
            raise ValueError("答卷提交时间无效。")
        body = {k: record[k] for k in (*_CONTEXT, "answers", "deferred")}
        expected = _build(model, body, timestamp)
        # JSON comparison keeps booleans distinct from integers, even deep in sources.
        if (json.dumps(record, sort_keys=True, allow_nan=False)
                != json.dumps(expected, sort_keys=True, allow_nan=False)):
            raise ValueError("答卷与本轮问卷的依据、回答或状态不一致，请核对原文件。")
    except (KeyError, TypeError, RecursionError, OverflowError) as exc:
        raise ValueError("答卷缺少必要内容或格式无效，请核对原文件。") from exc
    return record


def submit(model: dict, body: dict, base: Path) -> dict:
    """Store a complete response once. Identical retries return the original receipt."""
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    receipt = _build(model, body, timestamp)
    generation = receipt["generationId"]
    base = Path(base)
    base.mkdir(parents=True, exist_ok=True)
    target = base / f"{generation}.json"
    tmp = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=base,
                                      suffix=".tmp", delete=False)
    try:
        with tmp:
            json.dump(receipt, tmp, ensure_ascii=False, indent=2, allow_nan=False)
            tmp.write("\n")
            tmp.flush()
            os.fsync(tmp.fileno())
        try:
            # Windows rename and POSIX link both install without replacement.
            if os.name == "nt":
                os.rename(tmp.name, target)
            else:
                os.link(tmp.name, target)
        except FileExistsError:
            if target.is_symlink() or not target.is_file():
                raise ValueError("当前答卷路径异常，未覆盖原文件。")
            saved = validate_record(model, json.loads(target.read_text(encoding="utf-8")))
            if any(saved[k] != receipt[k] for k in ("answers", "deferred")):
                raise ValueError("本轮已提交其他答案，原答卷已保留。如需修改，请重新生成问卷。")
            return saved
        return receipt
    finally:
        Path(tmp.name).unlink(missing_ok=True)
