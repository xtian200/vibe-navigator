"""Shared checks for source locations and common empty-document patterns."""
from pathlib import PureWindowsPath
import re


def reserved(parts):
    names = [p.rstrip(" .").casefold() for p in parts]
    return any(p in ("工作流", ".git") or p.startswith(".env") for p in names)


def project_source(root, filename):
    """Reject generated or private material before opening any source file."""
    parts = filename.replace("\\", "/").split("/")
    if (set(parts).intersection({"", ".", ".."}) or ":" in filename
            or PureWindowsPath(filename).anchor or reserved(parts)):
        raise ValueError("禁止路径越界、读取问卷、环境文件或把生成物作为证据")
    path = root.joinpath(*parts)
    real = path.resolve(strict=True)
    if (not real.is_relative_to(root) or reserved(real.relative_to(root).parts)
            or real != path or path.is_symlink() or not real.is_file()):
        raise ValueError("证据路径不适用或存在重定向")
    return real


def external_input(path, *, config=False):
    """Auxiliary files cannot be used to open unpublished project answers."""
    resolved = path.resolve(strict=True)
    for candidate in (path.absolute(), resolved):
        parts = candidate.parts
        if config and parts[-3:] == ("工作流", "问卷", "画像配置.json"):
            parts = parts[:-3]
        if reserved(parts):
            raise ValueError("请使用独立输入文件，禁止从保留目录加载")
    return resolved


BLANK = re.compile(r"^(?:未填|待填写?|待定|暂无|待补充|待完善|todo|tbd|n/?a|unknown|"
                   r"未提供|略|占位|示例|[.\s…_?？—-]+)$", re.I)


def usable(s):
    return isinstance(s, str) and s.strip() and not BLANK.fullmatch(s.strip())


def has_content(text):
    """A separate approval line can accompany a different, substantive citation."""
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("#", chr(96)*3, "<!--")):
            continue
        value = re.sub(r"^[-*+|\s]*(\[[ xX]\])?\s*", "", line).strip("| \t")
        tail = re.split(r"[:：]", value, maxsplit=1)[-1].strip()
        if usable(tail) and re.search(r"\w", tail):
            return True
    return False


# These checks reject common metadata-only and placeholder-only material.
# They do not decide whether a statement really satisfies a given requirement.
_META = re.compile(r"^(?:审批人|批准人|审核人|签署人|负责人|作者|编写人|更新日期|"
                   r"日期|时间|版本号?|approval date|author|version|date|reviewer)"
                   r"(?:\s*[:：|]\s*|\s+)[^，。；\n]*[。]?$", re.I)
_DECISION = re.compile(r"(?:规格通过|审核通过|已批准|已确认|已签署|approved|"
                       r"审核状态|审批状态|状态|status|用户于?|审批人|负责人|"
                       r"回复|批准|确认|下列|以下|如下|本期|本版|版本|项目|需求文档|"
                       r"需求|范围|规格|方案|签署|评审|审批|验收|结论|记录|具体内容|"
                       r"待补充|待填写?|待完善|待定|暂缺|暂无|tbd|todo|"
                       r"\bv?\d+\b|[^\w]|_)+", re.I)
_FIELD = re.compile(r"^(?:需求|范围|目标|使用场景|内容|成功标准|交付|说明|状态|"
                    r"项目|名称|编号|检查项|审批|备注|用途|描述|结果|必填|非必填|"
                    r"可选|验收标准|优先级|字段|占位符|待确认|未确定|无|空|null|none)$", re.I)
_TABLE_RULE = re.compile(r"\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)+\|?\s*")


def has_body(text):
    """Look for at least one non-metadata value across the referenced fragments."""
    text = re.sub(r"<!--.*?(?:-->|\Z)", "", text, flags=re.S)
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if index + 1 < len(lines) and "|" in line and _TABLE_RULE.fullmatch(lines[index+1]):
            continue
        line = re.sub(r"^[-*+>\s]*(?:\[[ xX]\])?\s*", "", line).strip(" |*\t")
        if (not line or line.startswith(("#", chr(96)*3)) or _META.fullmatch(line)
                or _DECISION.fullmatch(line) or re.match(r"(?i)^(?:todo|tbd)\s*[:：]", line)):
            continue
        for cell in line.split("|"):
            value = re.split(r"[:：]", cell, maxsplit=1)[-1].strip(" \t*。.,，；;_~" + chr(96))
            if (usable(value) and re.search(r"\w", value)
                    and not _FIELD.fullmatch(value) and not _DECISION.fullmatch(value)):
                return True
    return False
