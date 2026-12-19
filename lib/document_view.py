"""Obsidian 资料笔记的格式渲染、清洗与校验。

关键原则：机器抽取文本与给人阅读的 Markdown 分离。
- PDF/图片：阅读区使用 Obsidian 原生嵌入，原版由 Obsidian 自己渲染。
- DOCX/PPTX/XLSX：读取原文件结构并生成干净的 Markdown 章节。
- 代码/纯文本：使用不会破坏内容的 fenced block。
- 抽取正文仍保存在 index body 供 AI 检索；不把 PDF 点引导线、控制字符或内部 XML
  文件名直接写进人的笔记。
"""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

RM_SCHEMA = 2
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2060\ufeff\ufffd]")
DOT_ONLY_RE = re.compile(r"^[\s.。·•…∙⋅]+$")
DOT_LEADER_RE = re.compile(r"(?:\s*[.．。·•…∙⋅]\s*){4,}")
INTERNAL_MARK_RE = re.compile(r"^\[(?:word|ppt|xl)/[^\]]+\]$|^--- 第 \d+ 页 ---$")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
CODE_LANG = {
    ".py": "python", ".json": "json", ".yaml": "yaml", ".yml": "yaml", ".csv": "csv",
    ".xml": "xml", ".html": "html", ".htm": "html", ".ipynb": "json", ".toml": "toml",
}
WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                    *(f"LPT{i}" for i in range(1, 10))}
_PROFILE_CACHE = {"path": "", "data": {}}


def style_profile() -> dict:
    """加载由 tools/train_vault_style.py 从示范集学到的版式画像。"""
    path = Path(__file__).resolve().parent.parent / "models" / "vault_style_v1.json"
    key = str(path)
    if _PROFILE_CACHE["path"] != key:
        try:
            _PROFILE_CACHE["data"] = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            _PROFILE_CACHE["data"] = {}
        _PROFILE_CACHE["path"] = key
    return _PROFILE_CACHE["data"]


def yaml_scalar(value) -> str:
    """JSON 双引号字符串是合法 YAML 标量；控制字符也会被转义，不会破坏 frontmatter。"""
    return json.dumps(str(value if value is not None else ""), ensure_ascii=False)


def yaml_list(values) -> str:
    return "[" + ", ".join(yaml_scalar(v) for v in values) + "]"


def tag_token(value: str) -> str:
    s = CONTROL_RE.sub("", str(value or "")).strip()
    s = re.sub(r"[\s#,\[\]{}]+", "_", s)
    s = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]+", "_", s).strip("_")
    return s[:48]


def safe_component(name: str, fallback: str = "untitled") -> str:
    s = CONTROL_RE.sub("", str(name or ""))
    s = re.sub(r'[\\/:*?"<>|#\[\]^`]+', "_", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    s = s[:96].rstrip(" .")
    if not s or s in (".", ".."):
        s = fallback
    if s.upper() in WINDOWS_RESERVED:
        s = "_" + s
    return s


def short_id(x: dict) -> str:
    raw = re.sub(r"[^0-9A-Za-z]+", "", str(x.get("id") or ""))
    return (raw[2:8] if len(raw) >= 8 and raw.startswith("rq") else raw[:6]) or "item"


def title_stem(x: dict) -> str:
    return safe_component(Path(str(x.get("name") or "")).stem, "未命名资料")


def clean_prose(text: str) -> str:
    """清除 PDF/Office 抽取噪声，只用于给人看的 Markdown。"""
    s = str(text or "").replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n")
    s = s.replace("\u00a0", " ").replace("\t", "  ")
    s = CONTROL_RE.sub("", s)
    out = []
    for raw in s.splitlines():
        line = raw.strip()
        if not line or INTERNAL_MARK_RE.match(line) or DOT_ONLY_RE.match(line):
            if out and out[-1] != "":
                out.append("")
            continue
        line = DOT_LEADER_RE.sub(" ", line)
        line = re.sub(r" {3,}", "  ", line).strip()
        if not line or DOT_ONLY_RE.match(line):
            continue
        out.append(line)
    cleaned = []
    for line in out:
        if line == "" and cleaned and cleaned[-1] == "":
            continue
        cleaned.append(line)
    return "\n".join(cleaned).strip()


def clean_raw(text: str) -> str:
    return CONTROL_RE.sub("", str(text or "").replace("\r\n", "\n").replace("\r", "\n")).strip()


def fence(text: str, lang: str = "text") -> str:
    body = clean_raw(text)
    longest = max((len(m.group(0)) for m in re.finditer(r"\x60+", body)), default=0)
    mark = chr(96) * max(3, longest + 1)
    return mark + (lang or "text") + "\n" + body + "\n" + mark


def _w(tag: str) -> str:
    return "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}" + tag


def docx_markdown(path: Path) -> str:
    """保留 DOCX 段落/标题/列表结构，不暴露 word/*.xml 内部文件名。"""
    try:
        with zipfile.ZipFile(path) as z:
            root = ET.fromstring(z.read("word/document.xml"))
    except Exception:
        return ""
    blocks = []
    for p in root.iter(_w("p")):
        text = "".join((t.text or "") for t in p.iter(_w("t")))
        text = clean_prose(text).replace("\n", " ")
        if not text:
            continue
        ppr = p.find(_w("pPr"))
        style, numbered = "", False
        if ppr is not None:
            ps = ppr.find(_w("pStyle"))
            if ps is not None:
                style = str(ps.attrib.get(_w("val")) or "")
            numbered = ppr.find(_w("numPr")) is not None
        m = re.search(r"(?:Heading|标题)\s*([1-6])", style, re.I)
        if m:
            blocks.append("#" * min(6, int(m.group(1)) + 1) + " " + text)
        elif numbered:
            blocks.append("- " + text)
        else:
            blocks.append(text)
    return "\n\n".join(blocks)


def pptx_markdown(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
            names.sort(key=lambda n: int(re.search(r"slide(\d+)", n).group(1)))
            out = []
            for n in names:
                page = int(re.search(r"slide(\d+)", n).group(1))
                root = ET.fromstring(z.read(n))
                texts = []
                for el in root.iter():
                    if el.tag.rsplit("}", 1)[-1] == "t" and el.text:
                        t = clean_prose(el.text).replace("\n", " ")
                        if t:
                            texts.append(t)
                if texts:
                    out += [f"## 第 {page} 页", "", "\n\n".join(texts)]
            return "\n\n".join(out)
    except Exception:
        return ""


def _xlsx_rows(z: zipfile.ZipFile, name: str, strings: list[str]) -> list[list[str]]:
    root = ET.fromstring(z.read(name))
    rows = []
    for row in root.iter():
        if row.tag.rsplit("}", 1)[-1] != "row":
            continue
        vals = []
        for c in list(row):
            if c.tag.rsplit("}", 1)[-1] != "c":
                continue
            typ = c.attrib.get("t", "")
            v = next((x.text for x in c if x.tag.rsplit("}", 1)[-1] == "v" and x.text is not None), "")
            if typ == "s":
                try:
                    v = strings[int(v)]
                except (ValueError, IndexError):
                    v = ""
            elif typ == "inlineStr":
                v = "".join(t.text or "" for t in c.iter() if t.tag.rsplit("}", 1)[-1] == "t")
            v = clean_prose(v).replace("\n", " ")
            if v:
                vals.append(str(c.attrib.get("r") or "") + "：" + v)
        if vals:
            rows.append(vals)
    return rows


def xlsx_markdown(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as z:
            strings = []
            if "xl/sharedStrings.xml" in z.namelist():
                sr = ET.fromstring(z.read("xl/sharedStrings.xml"))
                for si in sr:
                    if si.tag.rsplit("}", 1)[-1] == "si":
                        strings.append("".join(t.text or "" for t in si.iter() if t.tag.rsplit("}", 1)[-1] == "t"))
            names = [n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)]
            names.sort(key=lambda n: int(re.search(r"sheet(\d+)", n).group(1)))
            out = []
            for i, n in enumerate(names, 1):
                rows = _xlsx_rows(z, n, strings)
                if rows:
                    out += [f"## 工作表 {i}", ""]
                    out += ["- " + " ｜ ".join(r) for r in rows[:500]]
                    if len(rows) > 500:
                        out += ["", "> 仅展示前 500 行；完整原文件已保存在附件中。"]
            return "\n".join(out)
    except Exception:
        return ""


def rich_content(x: dict, asset_path: Path, raw_body: str = "") -> tuple[str, str]:
    """返回 (阅读区 Markdown, 格式类型)。"""
    ext = Path(str(x.get("name") or "")).suffix.lower()
    rel = str(x.get("asset") or "")
    if ext == ".pdf":
        return (f"![[{rel}]]\n\n"
                "> 上方为 Obsidian 自带的 PDF 原版查看器，文字版式与分页以原文件为准。"), "PDF 原生预览"
    if ext in IMAGE_EXT:
        return f"![[{rel}]]", "图片原生预览"
    if ext == ".docx":
        md = docx_markdown(asset_path)
        return (md or "> 未提取到可显示文字；请用下方附件入口打开原文档。"), "Word 文档文本"
    if ext == ".pptx":
        md = pptx_markdown(asset_path)
        return (md or "> 幻灯片中未提取到文字；请用下方附件入口打开原演示文稿。"), "幻灯片文本"
    if ext == ".xlsx":
        md = xlsx_markdown(asset_path)
        return (md or "> 工作表中未提取到文字；请用下方附件入口打开原表格。"), "工作表文本"
    if ext in (".txt", ".csv", ".py", ".json", ".yaml", ".yml", ".xml", ".html", ".htm", ".ipynb"):
        raw = asset_path.read_text(encoding="utf-8", errors="replace") if asset_path.is_file() else raw_body
        return fence(raw, CODE_LANG.get(ext, "text")), "纯文本 / 代码"
    if ext == ".md":
        raw = asset_path.read_text(encoding="utf-8", errors="replace") if asset_path.is_file() else raw_body
        raw = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", clean_raw(raw), count=1, flags=re.S).strip()
        return (raw or "> 原始 Markdown 内容为空。"), "Markdown 原文"
    if ext in (".doc", ".ppt", ".zip"):
        return ("> [!note] 原文件已完整保存\n"
                f"> 此格式（{ext}）不适合直接转成 Markdown 阅读；请用下方附件入口调用本机应用打开原文件。"), "原文件附件"
    return ("> [!note] 原文件已完整保存\n"
            f"> 当前未对此格式（{ext or '未知'}）自动排版；请用下方附件入口打开原文件。"), "原文件附件"


def find_frontmatter(text: str) -> tuple[str, str]:
    if not text.startswith("---\n"):
        return "", text
    end = text.find("\n---\n", 4)
    if end < 0:
        return "", text
    return text[4:end], text[end + 5:]


def validate_generated_note(text: str, x: dict | None = None) -> dict:
    """发布门禁：结构、占位符、控制字符、嵌入与关键 frontmatter。"""
    errs = []
    fm, body = find_frontmatter(text or "")
    if not fm:
        errs.append("缺少 frontmatter")
    profile = style_profile()
    required = ("rm_generated: true", "rm_schema: 2", "title:", "resource_id:", "subject:", "kind:")
    for token in required:
        if token not in fm:
            errs.append("frontmatter 缺 " + token)
    if "<!--" in text or "generated by resource-manager" in text:
        errs.append("出现 HTML 注释占位符")
    if CONTROL_RE.search(text):
        errs.append("出现控制/替换字符")
    if re.search(r"^\[(?:word|ppt|xl)/[^\]]+\]$", body, re.M):
        errs.append("泄露 Office 内部文件名")
    prose = []
    fenced = False
    for line in body.splitlines():
        if re.match(r"^#{3,}\x60", line):
            fenced = not fenced
            continue
        if not fenced:
            prose.append(line)
    if any(DOT_ONLY_RE.match(line) and line.strip() for line in prose):
        errs.append("出现只有点/圆点的无意义行")
    if any(DOT_LEADER_RE.search(line) for line in prose):
        errs.append("出现点引导线")
    for token in profile.get("forbidden_in_prose") or []:
        if token in body:
            errs.append("版式画像禁止的噪声 " + token)
    if x is not None:
        ext = Path(str(x.get("name") or "")).suffix.lower()
        rel = str(x.get("asset") or "")
        learned = (profile.get("formats") or {}).get(ext) or {}
        native = learned.get("native_embed") if "native_embed" in learned else ext in (".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")
        if native and rel:
            if f"![[{rel}]]" not in body:
                errs.append("缺少原生附件嵌入")
        if str(x.get("id") or "") and yaml_scalar(x.get("id")) not in fm:
            errs.append("resource_id 与目录不一致")
    return {"ok": not errs, "errors": errs}
