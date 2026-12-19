"""QQ 数据源：NapCat OneBot 11 只读遍历 + 定向下载。

令牌从本机 NapCat 配置自动读取，不写入项目、不输出到日志。
接口不可用时由上层回落到 state/qq_manifest.json 离线快照。
"""
from __future__ import annotations

import glob
import json
import os
import shutil
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

CONFIG_GLOB = os.path.join(
    os.environ.get("LOCALAPPDATA", ""),
    "OmniQQ-MCP", "napcat_runtime", "shell_node", "napcat", "config", "onebot11_*.json",
)


def _endpoint_candidates() -> list[tuple[str, str]]:
    """Return every enabled local OneBot endpoint, without exposing its token.

    NapCat writes one config per QQ account.  After switching accounts, the
    first sorted file is often the old account, so choosing only the first one
    at import time causes HTTP 403 even though OneBot 3000 is working.
    """
    out: list[tuple[str, str]] = []
    for f in sorted(glob.glob(CONFIG_GLOB)):
        try:
            cfg = json.loads(Path(f).read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        for s in (cfg.get("network") or {}).get("httpServers", []):
            if not isinstance(s, dict) or not s.get("enable"):
                continue
            item = (f"http://127.0.0.1:{int(s.get('port') or 3000)}", str(s.get("token") or ""))
            if item not in out:
                out.append(item)
    if not out:
        out.append(("http://127.0.0.1:3000", ""))
    return out


def _endpoint() -> tuple[str, str]:
    """Compatibility helper for display/port discovery; requests try all configs."""
    return _endpoint_candidates()[0]


BASE, TOKEN = _endpoint()
_ACTIVE = {"base": "", "token": ""}
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(path: str, payload: dict, timeout: int = 30, retries: int = 1) -> dict:
    last = None
    global BASE, TOKEN
    for attempt in range(retries + 1):
        candidates = _endpoint_candidates()
        # Reuse the token that most recently worked, then try other account
        # configs on 403/token failure.  A wrong token is cheap and local.
        active = (_ACTIVE.get("base"), _ACTIVE.get("token"))
        if active in candidates:
            candidates.remove(active); candidates.insert(0, active)
        for base, token in candidates:
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            try:
                req = urllib.request.Request(
                    base + path, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    headers=headers,
                )
                with OPENER.open(req, timeout=timeout) as r:
                    out = json.loads(r.read().decode("utf-8"))
                if out.get("retcode", 0) not in (0, None) or out.get("status") == "failed":
                    raise RuntimeError(str(out.get("wording") or out.get("message") or out)[:160])
                BASE, TOKEN = base, token
                _ACTIVE.update(base=base, token=token)
                return out.get("data") or {}
            except urllib.error.HTTPError as e:
                last = e
                # 403/401 means this is the other account's token; try the next
                # config immediately instead of sleeping on retries.
                if e.code in (401, 403):
                    continue
            except Exception as e:
                last = e
        if attempt < retries:
            time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"{path} 失败：{last}")


def online() -> bool:
    try:
        call("/get_login_info", {}, timeout=3, retries=0)
        return True
    except Exception:
        return False


def reachable() -> bool:
    """NapCat OneBot HTTP 端口是否可达（只探活端口，不等登录态）。

    用于「未运行」与「已运行但未登录」的快速区分：完全没运行时立即返回 False，
    避免上层轮询空等十几秒让页面像卡死。
    """
    import socket
    try:
        host = BASE.split("://", 1)[-1].split(":")[0]
        port = int(BASE.split(":")[-1])
    except Exception:
        return False
    try:
        with socket.create_connection((host, port), timeout=1.5):
            return True
    except Exception:
        return False


def _safe(name: str) -> str:
    return (name or "unnamed").replace("/", "_").replace("\\", "_").strip()


def fmt_size(n) -> str:
    try:
        n = int(n)
    except Exception:
        return ""
    for unit, base in (("GB", 1024 ** 3), ("MB", 1024 ** 2), ("KB", 1024)):
        if n >= base:
            return f"{n / base:.1f} {unit}"
    return f"{n} B"


def _row(f: dict, folder: str) -> dict:
    name = _safe(f.get("file_name", ""))
    size = f.get("file_size", f.get("size", 0)) or 0
    ts = f.get("upload_time", 0)
    try:
        when = datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d") if int(ts) > 0 else ""
    except Exception:
        when = ""
    return {
        "path": f"{folder}/{name}" if folder else name,
        "name": name, "folder": folder or "(根目录)",
        "size": fmt_size(size), "size_bytes": int(size) if str(size).isdigit() else 0,
        "uploader": f.get("uploader_name", "") or "", "uploaded_at": when,
        "ext": os.path.splitext(name)[1].lower(),
        "file_id": f.get("file_id", ""), "busid": f.get("busid", 102),
    }


def walk(group_id: int, timeout: int = 30) -> tuple[list[dict], int]:
    """递归只读遍历群文件全部目录，返回 (清单, 文件夹数)。不下载任何文件内容。

    timeout 控制单次接口调用上限：刷新来源时传入较短值，避免 OneBot 在线但未登录等
    异常态下长时间阻塞（否则每次调用最长 30s × 多个群，会让刷新卡死）。
    """
    rows: list[dict] = []
    root = call("/get_group_root_files", {"group_id": group_id}, timeout=timeout)
    for f in root.get("files", []):
        rows.append(_row(f, ""))
    queue = [(d["folder_id"], _safe(d.get("folder_name", ""))) for d in root.get("folders", [])]
    visited, n = set(), 0
    while queue:
        fid, folder = queue.pop(0)
        if fid in visited:
            continue
        visited.add(fid)
        n += 1
        try:
            data = call("/get_group_files_by_folder", {"group_id": group_id, "folder_id": fid}, timeout=timeout)
        except Exception:
            continue
        for f in data.get("files", []):
            rows.append(_row(f, folder))
        for d in data.get("folders", []):
            queue.append((d["folder_id"], f"{folder}/{_safe(d.get('folder_name', ''))}"))
    return rows, n


def fetch_url(group_id: int, file_id: str, busid: int = 102) -> str:
    data = call("/get_group_file_url", {"group_id": group_id, "file_id": file_id, "busid": busid})
    return data.get("url", "")


def download_to(url: str, dest: Path, timeout: int = 240) -> Path:
    """优先用 NapCat 内置下载器缓存，再复制到目标；失败则直连 URL 下载。绝不覆盖已有文件。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    cached = ""
    try:
        data = call("/download_file", {"url": url, "thread_count": 3}, timeout=timeout, retries=0)
        cached = data.get("file") or data.get("path") or ""
    except Exception:
        cached = ""
    if cached and Path(cached).is_file():
        shutil.copy2(cached, dest)
        return dest
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with OPENER.open(req, timeout=timeout) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)
    return dest


def list_groups() -> tuple[list[dict], str]:
    """返回 (本 QQ 加入的全部群, 错误说明)。供「群聊框选」读取真实群清单。

    v3.5.0：兼容 NapCat/OneBot 不同返回形态（list / {"groups": [...]} /
    {"group_list": [...]}），并带上成员数；任何异常都返回空表 + 可读原因，
    绝不抛到界面上让弹窗白屏。
    """
    try:
        data = call("/get_group_list", {}, timeout=12, retries=0)
        if isinstance(data, dict):
            data = data.get("groups") or data.get("group_list") or data.get("list") or []
        if not isinstance(data, list):
            return [], "群列表返回格式无法识别"
        out, seen = [], set()
        for g in data:
            if not isinstance(g, dict):
                continue
            gid = str(g.get("group_id") or g.get("groupId") or "").strip()
            if not gid.isdigit() or gid in seen:
                continue
            seen.add(gid)
            out.append({
                "group_id": gid,
                "name": str(g.get("group_name") or g.get("groupName") or "").strip() or f"群{gid}",
                "member_count": int(g.get("member_count") or g.get("memberCount") or 0),
            })
        out.sort(key=lambda x: x["name"])
        return out, ""
    except Exception as e:
        return [], f"{type(e).__name__}: {str(e)[:160]}"
