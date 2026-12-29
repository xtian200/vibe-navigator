"""A project-local publication gate. Reading a pending round only consults metadata."""
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import tempfile

from generate import assemble, project_paths
from receipt import submit, validate_record


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe(path):
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("项目工作流路径包含重定向，已停止。")
    return path


def publish(path, data, *, replace=False):
    """Publish a complete JSON file on its own volume, never partially in place."""
    safe(path)
    temp = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                       suffix=".tmp", delete=False)
    try:
        with temp:
            json.dump(data, temp, ensure_ascii=False, indent=2, allow_nan=False)
            temp.write("\n")
            temp.flush()
            os.fsync(temp.fileno())
        if replace:
            os.replace(temp.name, path)
        elif os.name == "nt":
            os.rename(temp.name, path)
        else:
            os.link(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def default_config(root):
    items = [
        ("goal", "谁会使用这个项目，希望完成什么？", "text"),
        ("success", "看到什么结果，你会认为项目达到了目标？", "text"),
        ("format", "希望以什么形式交付？", "text"),
        ("purpose", "这次做项目，主要为了什么？", "multi"),
        ("researchQuestion", "想研究或复现什么问题？", "text"),
        ("benchmark", "用什么做对照，怎样判断结果？", "text"),
        ("device", "主要希望在哪些设备或环境上使用？", "text"),
        ("retain", "关闭后需要保留用户数据吗？", "bool"),
        ("old", "需要兼容或迁移已有数据吗？", "bool"),
        ("personal", "会处理个人信息吗？", "bool"),
        ("offline", "需要在断网时使用吗？", "bool"),
        ("notes", "还有哪些偏好或限制？", "text")
    ]
    rows = [dict(id=k, label=label, type=t) for k, label, t in items]
    rows[3]["options"] = ["自己使用", "交付给他人", "研究或复现", "快速试做"]
    return dict(schema=1, projectId=secrets.token_hex(16), project=root.name,
                version="未指定", documents={}, items=rows)


def configure(project, source, create, *, metadata_only=False):
    """A supplied config is a seed for this project only. Keep the live copy local."""
    root = project.resolve(strict=True) if project else (
        project_paths(source)[0] if source else Path.cwd().resolve())
    if not root.is_dir() or not root.name:
        raise ValueError("请指定具体项目根目录。")
    forms = safe(root / "工作流" / "问卷")
    config = safe(forms / "画像配置.json")
    if metadata_only:
        # A status check with --project needs no profile, HTML, or answer data.
        return config
    if not config.exists():
        if not create:
            return None
        if (forms / "当前.json").exists():
            raise ValueError("已有问卷缺少项目配置，未另建问卷。")
        if source:
            if project_paths(source)[0] != root:
                raise ValueError("指定项目与配置中的项目目录不一致。")
            seed = json.loads(source.read_text(encoding="utf-8-sig"))
        else:
            seed = default_config(root)
        seed["root"] = "../.."
        forms.mkdir(exist_ok=True, parents=True)
        try:
            publish(config, seed)
        except FileExistsError:
            pass
    if project_paths(config)[0] != root:
        raise ValueError("问卷配置超出了本项目。")
    return config


@contextmanager
def writer(config):
    """Serialize start/new/submit without holding any lock while the user fills in."""
    with config.open("rb") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(1 << 30)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                lock.seek(1 << 30)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock, fcntl.LOCK_UN)


def snapshot(data):
    match = re.search(r'<script type="application/json" id="data">(.*?)</script>',
                      data.decode("utf-8"), re.S)
    if not match:
        raise ValueError("问卷缺少生成数据")
    model = json.loads(match[1])
    if not re.fullmatch("[0-9a-f]{32}", model["generationId"]):
        raise ValueError("问卷编号有误")
    return model


def bind(config, path, page):
    model = snapshot(page)
    state = {k: model[k] for k in ("schema", "projectId", "version", "generationId")}
    state.update(form=path.name, formDigest=digest(page), port=model["receiver"]["port"],
                 status="waiting", readable=False)
    publish(config.parent / "当前.json", state, replace=True)
    return state


def current(config, form=None):
    """Never open either the form or the answer file here."""
    path = safe(config.parent / "当前.json")
    if not path.exists():
        if form:
            raise ValueError("未登记本轮问卷。")
        return None
    state = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(state, dict)
            or state.get("schema") != 1 or not isinstance(state.get("projectId"), str)
            or not isinstance(state.get("version"), str)
            or not re.fullmatch("[0-9a-f]{32}", state["generationId"])
            or not re.fullmatch("[0-9a-f]{64}", state["formDigest"])
            or not re.fullmatch(r"00-项目画像-\d{8}-\d{6}-"+state["generationId"][:8]+r"\.html", state["form"])
            or type(state["port"]) is not int or not 0 < state["port"] < 65536):
        raise ValueError("当前问卷的项目或编号异常。")
    if form and (config.parent / form).absolute() != config.parent / state["form"]:
        raise ValueError("指定的文件不属于本项目当前轮次。")
    if state.get("status") == "waiting" and state.get("readable") is False:
        return state
    if (state.get("status") != "submitted" or state.get("readable") is not True
            or not re.fullmatch("[0-9a-f]{64}", state.get("receiptDigest", ""))
            or not isinstance(state.get("submittedAt"), str)
            or not datetime.fromisoformat(state["submittedAt"]).tzinfo):
        raise ValueError("可读标记不完整，已拒绝读取。")
    return state


def form_bytes(config, state):
    settings = json.loads(safe(config).read_text(encoding="utf-8-sig"))
    if (settings["projectId"] != state["projectId"] or settings["schema"] != state["schema"]
            or project_paths(config)[1] != config.parent):
        raise ValueError("问卷与本项目的配置不一致。")
    data = safe(config.parent / state["form"]).read_bytes()
    if digest(data) != state["formDigest"]:
        raise ValueError("问卷文件已变化，请先核对原件。")
    model = snapshot(data)
    if (any(model[k] != state[k] for k in ("schema","projectId","version","generationId"))
            or model["receiver"]["port"] != state["port"]):
        raise ValueError("问卷与当前轮次不一致。")
    return data, model


def target(config, state):
    return config.parent.parent / "答卷" / (state["generationId"] + ".json")


def read_ready(config, expected):
    """Only a published current round may pass this boundary."""
    state = current(config)
    if not state or state["generationId"] != expected:
        raise ValueError("问卷轮次已改变，未沿用旧轮次。")
    if state["status"] != "submitted" or state["readable"] is not True:
        return None
    _, model = form_bytes(config, state)
    raw = safe(target(config, state)).read_bytes()
    if digest(raw) != state["receiptDigest"]:
        raise ValueError("答卷内容与提交时不一致，已拒绝读取。")
    doc = validate_record(model, json.loads(raw))
    if doc["submittedAt"] != state["submittedAt"] or current(config) != state:
        raise ValueError("答卷与本轮提交记录不一致。")
    return doc, model


def read_for_agent(config, generation):
    """One checked boundary shared by the CLI and the report's condition mapping."""
    ready = read_ready(config, generation)
    if not ready:
        return None
    record, model = ready
    now = assemble(config, datetime.now().astimezone())
    fingerprints = {q["id"]:q["fingerprint"] for q in now["items"]}
    record["changedSinceGeneration"] = [q["id"] for q in model["items"]
        if fingerprints.get(q["id"]) != q["fingerprint"]]
    record["evidence"] = {a["id"]:record["evidence"][a["id"]] for a in record["answers"]}
    record["questionLabels"] = {q["id"]:q["label"] for q in model["items"]}
    require_current = current(config)
    if (not require_current or require_current["generationId"] != generation
            or not require_current["readable"]):
        raise ValueError("问卷轮次或可读状态已改变。")
    return record


def commit(config, generation, body):
    """Only the submission handler can inspect an unpublished candidate on retry."""
    with writer(config):
        state = current(config)
        if not state or state["generationId"] != generation:
            raise ValueError("当前轮次已改变，请使用项目里的最新问卷。")
        _, model = form_bytes(config, state)
        path = safe(target(config, state))
        saved = submit(model, body, path.parent)
        raw = path.read_bytes()
        if validate_record(model, json.loads(raw)) != saved:
            raise ValueError("保存后的答卷未通过复核。")
        if state["readable"]:
            if state["receiptDigest"] != digest(raw) or state["submittedAt"] != saved["submittedAt"]:
                raise ValueError("原答卷发生变化，停止操作。")
        else:
            state.update(status="submitted", readable=True, receiptDigest=digest(raw),
                         submittedAt=saved["submittedAt"])
            publish(config.parent / "当前.json", state, replace=True)
        return saved
