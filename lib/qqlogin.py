"""QQ 登录：本页直出二维码 + 多源冗余 + 自动刷新（v3.0.0 重写）。

用户反馈的两个真实故障：
1. 「打开 NapCat 控制台」入口指向 127.0.0.1:6099/webui，NapCat 未运行时必然
   ERR_CONNECTION_REFUSED —— 这个跑不通的入口已彻底从产品里移除；
2. 二维码只能通过 NapCat 控制台拿到，本页显示「暂时没有可用二维码」。

现在的链路（全部在资源管理器自己的页面里完成，不需要打开任何 NapCat 控制台）：
  - 二维码优先取 NapCat WebUI 的 CheckLoginStatus（6099 在线时）；
  - WebUI 不通时直接读 NapCat 自己写的 cache/qrcode.png；
  - 「刷新二维码」会自动拉起未运行的 NapCat，并等待新二维码出现；
  - 二维码陈旧时本页自动向 QQ 申请新的，不再需要去 NapCat 里刷新；
  - 登录成功以 OneBot /get_login_info 为权威判据，WebUI isLogin 仅作辅助。

安全边界不变：只访问 127.0.0.1，token 从本机配置读取，会话凭证只在进程内存，
二维码内容只在本机渲染成图片，不上传、不经过任何第三方二维码服务。
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import re
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from . import config, napcat_launch, napcat_setup, qq
from .login_session import LoginFSM, QrLedger, PROTECTED_STAGES

_NAPCAT_DIR_FALLBACK = (Path(__file__).resolve().parent.parent)

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_CRED = {"token": "", "ts": 0.0}
_QR = {"text": "", "image": "", "source": "", "key": "", "ts": 0.0}
_LAST_REFRESH = {"ts": 0.0}
_LOGIN = {"ok": False, "ts": 0.0}
_ACCOUNTS = {"list": [], "ts": 0.0}
_RECOVER = {"ts": 0.0, "result": None}
_SESSION_LOCK = threading.RLock()
_QR_TTL = 90
_CORE_GRACE_S = 28
_LEDGER: QrLedger | None = None
_FSM: LoginFSM | None = None
_RECORD = {"stage": "", "reason": "", "generation": 0}
_EVENTS: list[dict] = []
_ACTION = {"recovering": False, "starting": False, "last_refresh_try": 0.0,
           "refresh_failures": 0, "last_error": "", "last_action_ts": 0.0,
           "controller_thread": None}
_SETUP_CACHE = {"data": None, "ts": 0.0}
_ALREADY_LOGGED_IN = re.compile(r"已登录|无法重复登录|already\s*logged|重复登录", re.I)
_ACCOUNT_IN_ERROR = re.compile(r"账号\s*[\(（]?\s*(\d{5,11})", re.I)

_PHASE_TEXT = {
    "waiting_qrcode": "等待手机 QQ 扫码",
    "qrcode_scanned": "已扫码，请在手机上确认登录",
    "waiting_confirm": "已扫码，请在手机上确认登录",
    "confirming": "正在确认登录",
    "logging_in": "正在登录，请稍候",
    "core_ready": "登录完成，正在启动群文件接口",
    "offline": "QQ 未登录",
}


# ---------------------------------------------------------------- 本机 WebUI 适配
def _cfg() -> tuple[str, int, str]:
    """(host, port, token)。始终强制本机 IPv4，避免 '::' 绑定导致 127.0.0.1 被拒。"""
    p = napcat_setup.webui_config()
    if not p:
        return "127.0.0.1", 6099, ""
    try:
        d = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return "127.0.0.1", 6099, ""
    return "127.0.0.1", int(d.get("port") or 6099), str(d.get("token") or "")


def webui_url() -> str:
    """仅供内部诊断使用；产品界面不再对外暴露这个控制台地址。"""
    _, port, _ = _cfg()
    return f"http://127.0.0.1:{port}/webui"


def _webui_reachable() -> bool:
    import socket
    _, port, _ = _cfg()
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.35):
            return True
    except OSError:
        return False


def _post(path: str, body: dict, bearer: str = "", timeout: float = 4) -> dict:
    _, port, _ = _cfg()
    headers = {"Content-Type": "application/json"}
    if bearer:
        headers["Authorization"] = "Bearer " + bearer
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}",
                                 data=json.dumps(body).encode("utf-8"), headers=headers)
    return json.loads(_OPENER.open(req, timeout=timeout).read().decode("utf-8", "replace"))


def _credential(force: bool = False) -> str:
    if not force and _CRED["token"] and time.time() - _CRED["ts"] < 600:
        return _CRED["token"]
    _, _, token = _cfg()
    if not token:
        raise RuntimeError("NapCat WebUI 未配置 token")
    h = hashlib.sha256((token + ".napcat").encode("utf-8")).hexdigest()
    r = _post("/api/auth/login", {"hash": h, "totpCode": ""})
    cred = str((r.get("data") or {}).get("Credential") or "")
    if r.get("code") != 0 or not cred:
        raise RuntimeError(f"WebUI 会话登录失败：{r.get('message') or r}")
    _CRED.update(token=cred, ts=time.time())
    return cred


def _api(path: str, body: dict | None = None, timeout: float = 4) -> dict:
    body = body or {}
    r = _post(path, body, _credential(), timeout)
    if r.get("code") == -1 and str(r.get("message", "")).lower() == "unauthorized":
        r = _post(path, body, _credential(force=True), timeout)
    return r


# ---------------------------------------------------------------- 二维码渲染
def _render_text(text: str) -> str:
    """把二维码内容渲染成 PNG data URL：cv2 → qrcode 库 → 空（回落到 NapCat 缓存图）。"""
    if not text:
        return ""
    try:
        import cv2
        raw = cv2.QRCodeEncoder_create().encode(text)
        if raw is not None:
            big = cv2.resize(raw, (raw.shape[1] * 10, raw.shape[0] * 10),
                             interpolation=cv2.INTER_NEAREST)
            big = cv2.copyMakeBorder(big, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
            ok, buf = cv2.imencode(".png", big)
            if ok:
                return "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("ascii")
    except Exception:
        pass
    try:
        import qrcode
        from io import BytesIO
        im = qrcode.make(text)
        bio = BytesIO()
        im.save(bio, format="PNG")
        return "data:image/png;base64," + base64.b64encode(bio.getvalue()).decode("ascii")
    except Exception:
        return ""


def _cache_qr() -> tuple[str, str, int]:
    """直接读 NapCat 写下的二维码图片。key 用 mtime+size，图片一变就能被前端识别。"""
    p = napcat_setup.qrcode_cache()
    if not p:
        return "", "", 0
    try:
        raw = p.read_bytes()
        if len(raw) < 200 or not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            return "", "", 0
        st = p.stat()
        age = max(0, int(time.time() - st.st_mtime))
        key = f"cache-{st.st_mtime_ns}-{st.st_size}"
        return ("data:image/png;base64," + base64.b64encode(raw).decode("ascii"),
                key, age)
    except OSError:
        return "", "", 0


def _qr_pick(webui: dict | None) -> tuple[str, str, str, int]:
    """返回 (image, key, source, age_s)。WebUI 渲染优先，缓存图兜底。"""
    text = str((webui or {}).get("qrcodeurl") or "")
    if text:
        img = _render_text(text)
        if img:
            return img, hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], "本机渲染", 0
    img, key, age = _cache_qr()
    if img:
        return img, key, "NapCat 二维码", age
    return "", "", "", 0


# ---------------------------------------------------------------- 登录态
def _onebot_login() -> bool:
    """OneBot /get_login_info 是权威判据；离线时短暂复用，避免每秒空等超时。"""
    ttl = 1.5 if _LOGIN.get("ok") else 2.5
    if time.time() - _LOGIN["ts"] < ttl:
        return _LOGIN["ok"]
    try:
        ok = qq.online()
    except Exception:
        ok = False
    _LOGIN.update(ok=ok, ts=time.time())
    return ok


# ---------------------------------------------------------------- 对外：状态快照
def _session_path() -> Path:
    return config.state("login_session.json")


def _events_path() -> Path:
    return config.state("login_events.jsonl")


def _init_session() -> None:
    global _LEDGER, _FSM
    if _LEDGER is not None and _FSM is not None:
        return
    saved = config.read_json(_session_path(), {}) or {}
    _LEDGER = QrLedger(saved.get("qr") or {})
    _FSM = LoginFSM(qr_ttl=_QR_TTL, core_grace_s=_CORE_GRACE_S)


def _append_event(event: dict) -> None:
    """Append a tiny local diagnostic event; never store QR text or credentials."""
    clean = {k: event.get(k) for k in ("ts", "stage", "reason", "raw_phase", "action",
                                       "onebot_online", "webui_is_login", "qr_generation", "message") if k in event}
    _EVENTS.append(clean)
    if len(_EVENTS) > 120:
        del _EVENTS[:-120]
    try:
        p = _events_path(); p.parent.mkdir(parents=True, exist_ok=True)
        if p.is_file() and p.stat().st_size > 400_000:
            rows = p.read_text(encoding="utf-8", errors="replace").splitlines()[-500:]
            with p.open("w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(rows) + "\n")
                f.write(json.dumps(clean, ensure_ascii=False, separators=(",", ":")) + "\n")
        else:
            with p.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(clean, ensure_ascii=False, separators=(",", ":")) + "\n")
    except OSError:
        pass


def _persist_session(now: float) -> None:
    try:
        config.write_json(_session_path(), {"version": 1, "updated_at": int(now),
                                            "qr": _LEDGER.snapshot()})
    except Exception:
        pass


def _qr_pick_live(webui: dict | None, webui_ok: bool = False) -> tuple[str, str, str, int]:
    """Return image/key/source/age_hint; age is finally owned by QrLedger."""
    text = str((webui or {}).get("qrcodeurl") or "")
    if text:
        _cache_img, _cache_key, cache_age = _cache_qr()
        image = _render_text(text)
        if image:
            # The official cache normally contains the same QR. Its mtime is
            # the only reliable birth hint after a process restart; subsequent
            # content changes always start a fresh lease in QrLedger.
            return image, hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], "本机渲染", cache_age
    if webui_ok:
        # WebUI 在线但在换码间隙暂未给出 URL：这是“等待新码”，不是 NapCat
        # 官方缓存里另一张旧图。回落到缓存会制造假的 generation 跳变。
        return "", "", "", 0
    img, key, age = _cache_qr()
    if img:
        return img, key, "NapCat 二维码", age
    return "", "", "", 0


def _collect_status(now: float | None = None, refresh_setup: bool = False) -> dict:
    """Read NapCat/OneBot and evaluate policy without changing external state."""
    now = float(now or time.time())
    _init_session()
    # 静态安装信息无需每 1.5 秒重读磁盘和串行探测两个端口；短缓存由后台
    # 控制器持续刷新。首次调用可能稍慢，之后状态请求保持本地即时响应。
    if _SETUP_CACHE["data"] is None or (refresh_setup and now - _SETUP_CACHE["ts"] > 8):
        _SETUP_CACHE["data"] = napcat_setup.status(); _SETUP_CACHE["ts"] = now
    setup = dict(_SETUP_CACHE["data"])
    webui_ok = _webui_reachable()
    setup["webui_online"] = bool(webui_ok)
    try:
        import socket
        with socket.create_connection(("127.0.0.1", int(setup.get("onebot_port") or 3000)), timeout=0.18):
            setup["onebot_online"] = True
    except OSError:
        setup["onebot_online"] = False
    setup["running"] = bool(webui_ok or setup["onebot_online"])
    webui = None; webui_err = ""
    if webui_ok:
        try:
            r = _api("/api/QQLogin/CheckLoginStatus", timeout=3)
            if r.get("code") == 0:
                webui = r.get("data") or {}
            else:
                webui_err = str(r.get("message") or "")[:120]
        except Exception as e:
            webui_err = type(e).__name__
    login_error = str((webui or {}).get("loginError") or "")
    already_logged_in = bool(_ALREADY_LOGGED_IN.search(login_error))
    webui_is_login = bool((webui or {}).get("isLogin"))
    # 端口都没开时不必等 /get_login_info 超时；端口已开才验证真实登录态。
    if setup.get("onebot_online"):
        onebot_online = bool(_onebot_login())
    else:
        onebot_online = False
        _LOGIN.update(ok=False, ts=time.time())
    raw_phase = str((webui or {}).get("loginPhase") or "")
    qr_accepted = bool((webui or {}).get("qrLoginAccepted"))
    # NapCat 在“电脑 QQ 已占用该账号”时仍可能继续返回一张 qrcodeurl。
    # 是否冲突只看 QQ 核心的明确报错，绝不能再要求“同时没有二维码”。
    account_conflict = bool(already_logged_in and not onebot_online)
    conflict_match = _ACCOUNT_IN_ERROR.search(login_error)
    conflict_uin = conflict_match.group(1) if conflict_match else ""

    image, key, source, age_hint = ("", "", "", 0)
    if not onebot_online and not account_conflict:
        image, key, source, age_hint = _qr_pick_live(webui, webui_ok)
    with _SESSION_LOCK:
        if not key and webui_ok and _LEDGER.key:
            # 换码请求期间保留上一代已过期的身份用于展示，不制造新 generation。
            obs = {"key": _LEDGER.key, "age_s": max(0, int(now - _LEDGER.first_seen)),
                   "generation": _LEDGER.generation, "changed": False}
        else:
            obs = _LEDGER.observe(key, now, age_hint)
        if obs.get("changed"):
            _ACTION["refresh_failures"] = 0; _ACTION["last_error"] = ""
            _persist_session(now)
            _append_event({"ts": int(now), "stage": "qr_changed", "action": "new_qr",
                           "qr_generation": obs["generation"], "message": f"新二维码已记录，缓存年龄提示 {int(age_hint)} 秒"})
        sample = {"installed": setup.get("installed", True), "running": setup.get("running"),
                  "raw_phase": raw_phase, "qr_accepted": qr_accepted, "onebot_online": onebot_online,
                  "webui_is_login": webui_is_login, "account_conflict": account_conflict,
                  "has_qr": bool(image and obs["key"]), "qr_key": obs["key"], "qr_age_s": obs["age_s"],
                  "qr_generation": obs["generation"], "recovering": _ACTION["recovering"],
                  "starting": _ACTION["starting"]}
        snap = _FSM.observe(sample, now)
        if (_RECORD["stage"], _RECORD["reason"], _RECORD["generation"]) != (snap.stage, snap.reason, snap.qr_generation):
            _RECORD.update(stage=snap.stage, reason=snap.reason, generation=snap.qr_generation)
            _append_event({"ts": int(now), "stage": snap.stage, "reason": snap.reason,
                           "raw_phase": raw_phase, "onebot_online": onebot_online,
                           "webui_is_login": webui_is_login, "qr_generation": snap.qr_generation,
                           "message": snap.stage_text})

    if _ACCOUNTS["ts"] == 0 or now - _ACCOUNTS["ts"] > 30:
        if webui is not None:
            try:
                acc = _api("/api/QQLogin/GetQuickLoginListNew", timeout=3).get("data") or []
                _ACCOUNTS["list"] = [{"uin": str(x.get("uin") or ""), "nick": str(x.get("nickName") or ""),
                                      "quick": bool(x.get("isQuickLogin"))}
                                     for x in acc if isinstance(x, dict) and x.get("uin")]
            except Exception:
                pass
            _ACCOUNTS["ts"] = now
    accounts = list(_ACCOUNTS["list"])
    quick_uin = next((a["uin"] for a in accounts if a.get("quick") and a["uin"].isdigit()), "")
    if not quick_uin:
        quick_uin = (local_quick_uins() or [""])[0]

    visible = bool(snap.qr_visible and image)
    stage = snap.stage; reason = snap.reason
    hints = {
        "stopped": "点「启动并生成二维码」即可开始；本机保存过凭证时也可在更多中选择免扫码登录。",
        "requesting_qr": "正在等待 QQ 返回一张全新的二维码，通常只需几秒。",
        "qr_expired": "旧二维码已超过有效期，不会再显示给手机扫描；后台正在申请新码。",
        "scanned": "手机已识别二维码，请在手机上点「确认登录」。此阶段不会更换二维码。",
        "confirming": "手机已确认，正在等待 QQ 完成凭证验证。请保持窗口打开。",
        "logging_in": "QQ 正在完成登录，请稍候；此时不会重启 NapCat。",
        "onebot_starting": "QQ 已登录，正在启动群文件接口。这是正常阶段，不会重新要求扫码。",
        "attention": "自动处理未成功，请根据下方提示更换二维码、恢复接口或换号。",
    }
    hint = hints.get(stage, "")
    if stage == "qr_ready":
        hint = "用手机 QQ 扫描上方二维码，并在手机上点「确认登录」。"
    if snap.reason == "account_conflict":
        hint = "当前 QQ 已在电脑 QQ 客户端登录，NapCat 不能重复登录同一账号。请换号扫码，或退出电脑 QQ 后恢复登录。"
    if snap.reason == "not_installed":
        hint = "本机尚未安装 NapCat。请先运行安装器或 tools/setup_napcat.bat。"
    if snap.reason == "interface_failed":
        hint = "QQ 已登录，但群文件接口自动恢复后仍未就绪。可不扫码重试一次，或明确选择重新换号扫码。"
    elif snap.reason == "interface_stuck":
        hint = "群文件接口启动时间超过预期，后台将只执行一次受控恢复，不会重新生成二维码。"
    if _ACTION.get("last_error"):
        hint = _ACTION["last_error"]

    is_login = bool(onebot_online or webui_is_login)
    need_recover = reason in {"interface_stuck", "interface_failed"} and not onebot_online
    can_recover = bool(quick_uin and not onebot_online)
    session = snap.as_dict()
    session.update({"last_error": _ACTION.get("last_error") or "",
                    "refresh_failures": _ACTION.get("refresh_failures", 0),
                    "controller_action": _ACTION.get("action", ""), "events": list(_EVENTS[-12:])})
    return {
        "ok": True, "napcat_installed": setup.get("installed"), "napcat_running": setup.get("running"),
        "need_start": not setup.get("running"), "webui_online": setup.get("webui_online"),
        "onebot_online": onebot_online, "is_login": is_login, "phase": raw_phase or stage,
        "phase_text": snap.stage_text, "qr_image": image if visible else "", "qr_key": key,
        "qr_source": source, "qr_age_s": obs["age_s"], "qr_expires_in_s": snap.qr_expires_in_s,
        "qr_stale": stage == "qr_expired",
        "qr_auto_refreshed": bool(_ACTION.get("action") == "refresh_qr" and now - _ACTION.get("last_action_ts", 0) < 5),
        "qr_offline_discarded": False, "qr_login_accepted": qr_accepted, "login_error": login_error,
        "already_logged_in": already_logged_in, "account_conflict": account_conflict,
        "need_recover": need_recover, "can_recover": can_recover, "quick_uin": quick_uin,
        "conflict_uin": conflict_uin,
        "recover_hint": "", "accounts": accounts, "local_uins": local_quick_uins(),
        "hint": hint, "setup": setup, "webui_error": webui_err,
        "updated_at": datetime.now().strftime("%H:%M:%S"), "session": session}


def status() -> dict:
    """Read-only status endpoint; background controller owns all automatic actions."""
    return _collect_status()


def controller_tick(now: float | None = None, status_func=None, refresh_func=None,
                    recover_func=None) -> dict:
    """One controller pass. Injectable functions make policy deterministic in tests."""
    now = float(now or time.time())
    _init_session()
    d = status_func(now) if status_func else _collect_status(now, refresh_setup=True)
    snap = d.get("session") or {}; action = ""
    stage, reason = snap.get("stage"), snap.get("reason")
    if stage == "qr_expired" and now - _ACTION.get("last_refresh_try", 0) >= 12:
        if _ACTION.get("refresh_failures", 0) < 2:
            _ACTION.update(last_refresh_try=now, action="refresh_qr", last_action_ts=now, starting=True)
            _append_event({"ts": int(now), "stage": stage, "action": "refresh_qr", "message": "二维码到期，后台申请新码"})
            try:
                r = (refresh_func or (lambda: refresh_qrcode(auto_start=True)))()
                if not r.get("ok"):
                    _ACTION["refresh_failures"] += 1; _ACTION["last_error"] = str(r.get("error") or "刷新二维码失败")
                action = "refresh_qr"
            finally:
                _ACTION["starting"] = False
        else:
            _FSM.refresh_failed = True; _FSM.reason = "refresh_failed"
            _ACTION["last_error"] = "连续两次未能取得新二维码。请点「重新开始扫码」，或改用免扫码登录。"
    elif (stage == "onebot_starting" and reason == "interface_stuck"
          and not snap.get("auto_recovery_used") and not _FSM.auto_recovery_used
          and not _ACTION.get("recovering")):
        with _SESSION_LOCK:
            _FSM.note_recovery(now)
        _ACTION.update(recovering=True, action="recover_interface", last_action_ts=now)
        _append_event({"ts": int(now), "stage": stage, "action": "recover_interface", "message": "接口启动超过宽限期，执行一次受控恢复"})
        try:
            r = (recover_func or (lambda: recover(auto=True)))()
            action = "recover_interface"
            if not r.get("ok") or not r.get("onebot_online"):
                _ACTION["last_error"] = str(r.get("error") or "群文件接口自动恢复未成功")
        finally:
            _ACTION["recovering"] = False
    return {"stage": stage, "action": action, "session": snap}


def controller_loop() -> None:
    """Daemon loop started by server.main(); status polling never triggers actions."""
    while True:
        try:
            controller_tick()
        except Exception as e:
            _ACTION["last_error"] = f"登录控制器异常：{type(e).__name__}"
            _append_event({"ts": int(time.time()), "stage": "controller_error", "message": _ACTION["last_error"]})
        time.sleep(1.0)


# ---------------------------------------------------------------- 对外：刷新 / 拉起
def _qr_identity() -> str:
    """Content identity for the code currently offered by NapCat."""
    if _webui_reachable():
        try:
            d = (_api("/api/QQLogin/CheckLoginStatus", timeout=3).get("data") or {})
            text = str(d.get("qrcodeurl") or "")
            if text:
                return "web:" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
            if d.get("isLogin"):
                return "login:%s:%s" % (str(d.get("loginPhase") or ""), int(bool(d.get("isLogin"))))
            # Gateway online but between codes: this is not a different QR.
            return ""
        except Exception:
            return ""
    # Only use the cache as identity when WebUI itself is unreachable.
    img, key, _age = _cache_qr()
    return ("cache:" + key) if img else ""


def refresh_qrcode(auto_start: bool = True, force: bool = False) -> dict:
    """Request a genuinely different QR and never reset its age by re-rendering."""
    global _LEDGER, _FSM
    _init_session(); now = time.time()
    # An accepted QR is a protected transaction. A stray frontend poll (or a
    # user tapping a stale button) must not abort the phone confirmation.
    if _FSM.stage in PROTECTED_STAGES and not force:
        msg = "已扫码，正在确认或启动登录，请勿更换二维码。" if _FSM.stage != "ready" else "登录已经完成。"
        return {"ok": False, "protected": True, "stage": _FSM.stage, "error": msg}
    if _FSM.stage == "attention" and _FSM.reason == "account_conflict" and not force:
        return {"ok": False, "conflict": True, "protected": True,
                "error": "电脑 QQ 已登录该账号，继续生成二维码无法解决冲突；请换号扫码，或退出电脑 QQ 后恢复登录。"}
    setup = napcat_setup.status(); started = False
    if not (setup.get("running") or _webui_reachable()):
        if not auto_start:
            return {"ok": False, "error": "NapCat 未运行"}
        if not setup.get("installed"):
            return {"ok": False, "error": "未检测到 NapCat，请先运行安装器或自检。", "need_install": True}
        _ACTION["starting"] = True
        try:
            r = napcat_launch.start(timeout=40, uin="")
        finally:
            _ACTION["starting"] = False
        if not r.get("ok"):
            return {"ok": False, "error": str(r.get("error") or "启动登录服务失败")[:200]}
        started = bool(r.get("started"))

    before = _qr_identity(); requested = False
    if _webui_reachable():
        try:
            _api("/api/QQLogin/RefreshQRcode", timeout=8); requested = True
        except Exception as e:
            _append_event({"ts": int(now), "stage": "refresh_qr", "action": "refresh_request",
                           "message": f"刷新接口异常：{type(e).__name__}"})
    deadline = time.time() + 12; current = ""; changed = False
    while time.time() < deadline:
        current = _qr_identity()
        if current.startswith("login:"):
            changed = True; break
        if current and current != before:
            changed = True; break
        time.sleep(0.6)
    if not changed:
        msg = "刷新请求已发送，但 QQ 尚未返回不同的二维码。旧码不会继续展示，请稍后重试。"
        _ACTION["last_error"] = msg
        _append_event({"ts": int(time.time()), "stage": "refresh_qr", "action": "refresh_failed", "message": msg})
        return {"ok": False, "requested": requested, "qr_ready": False, "qr_changed": False,
                "protected": False, "error": msg}
    _ACTION["last_error"] = ""; _ACTION["refresh_failures"] = 0; _ACTION["action"] = "refresh_qr"
    # Keep the old ledger identity until the next observation actually sees
    # the new content. Re-rendering or a briefly empty qrcodeurl must never
    # manufacture a new generation.
    _FSM.auto_recovery_used = False; _FSM.reason = ""
    _append_event({"ts": int(time.time()), "stage": "qr_changed", "action": "refresh_ok",
                   "message": "已确认 QQ 返回不同的二维码，旧码租约已替换"})
    return {"ok": True, "started": started, "requested": requested, "qr_ready": True,
            "qr_changed": True, "protected": False, "msg": "已取得全新的二维码，请使用新码扫码。"}


def local_quick_uins() -> list[str]:
    """NapCat 网关没起来时，也能从 QQNT 本机账号目录读出可快速登录的 QQ 号。

    形如 ~/Documents/Tencent Files/<QQ号>/，只取纯数字 5~11 位目录名，
    不读任何聊天数据、不碰加密数据库。
    """
    # 本工具自己的 OneBot 配置是按账号命名的，优先用它，避免登错号
    import glob
    preferred: list[str] = []
    for f in glob.glob(qq.CONFIG_GLOB):
        name = Path(f).stem.replace("onebot11_", "")
        if name.isdigit() and 5 <= len(name) <= 11:
            preferred.append(name)
    found: list[tuple[float, str]] = []
    for base in (Path.home() / "Documents" / "Tencent Files",
                 Path.home() / "文档" / "Tencent Files"):
        if not base.is_dir():
            continue
        try:
            for d in base.iterdir():
                if d.is_dir() and d.name.isdigit() and 5 <= len(d.name) <= 11:
                    found.append((d.stat().st_mtime, d.name))
        except OSError:
            continue
    rest = [name for _ts, name in sorted(found, reverse=True)
            if name not in preferred]
    return list(dict.fromkeys(preferred + rest))


def _restart_via_webui() -> bool:
    """优先用 NapCat 自带的 RestartNapCat 接口重启，比杀进程干净得多。

    该请求会在重启过程中被断开，因此连接异常也视为「已提交」，由调用方轮询恢复。
    """
    if not _webui_reachable():
        return False
    try:
        _api("/api/QQLogin/RestartNapCat", timeout=5)
    except Exception:  # noqa: BLE001 - 重启时连接被主动断开属预期
        pass
    _CRED.update(token="", ts=0.0)
    return True


def switch_account(uin: str = "") -> dict:
    """退出当前 QQ / 换号重新扫码：清自动登录 → 干净重启 NapCat → 全新二维码。

    不能走 WebUI 的 RestartNapCat：它会**继承旧的 `-q <旧QQ号>` 启动参数**，
    重启后依旧尝试登录旧账号并再次报「无法重复登录」。这里只结束 NapCat
    自己的进程树再重新拉起，不传 -q（或传用户选的 uin），才能真正回到扫码态。
    全程不删除任何 QQ 账号数据、不动 QQ 客户端。
    """
    from . import napcat_launch
    steps: list[str] = []
    uin = str(uin or "").strip()
    if _webui_reachable():
        try:
            _api("/api/QQLogin/SetQuickLoginQQ", {"uin": ""}, timeout=5)
            steps.append("已关闭「自动登录旧账号」，重启后不会自动登回原来的 QQ")
        except Exception:  # noqa: BLE001
            steps.append("自动登录开关未响应，继续强制重启")
    rr = napcat_launch.restart(uin=uin, timeout=20, require_onebot=False, force=True)
    steps += rr.get("steps") or []
    steps.append("已用" + (f"账号 {uin} " if uin.isdigit() else "「全新扫码」")
                 + "模式重新启动 NapCat（不继承旧账号参数）")

    back = False
    for _ in range(15):
        if _webui_reachable():
            back = True
            break
        time.sleep(1.0)
    if back and not uin.isdigit():
        try:
            _api("/api/QQLogin/RefreshQRcode", timeout=6)
            steps.append("已向 QQ 申请全新二维码，用新账号扫码即可")
        except Exception:  # noqa: BLE001
            steps.append("新二维码正在生成，登录页会自动显示")
    elif not back:
        steps.append("WebUI 还在启动，登录页会持续自动检测")
    _CRED.update(token="", ts=0.0)
    _ACCOUNTS.update(list=[], ts=0.0)
    _LOGIN.update(ok=False, ts=0.0)
    _QR.update(text="", image="", source="", key="", ts=0.0)
    _LAST_REFRESH["ts"] = time.time()
    _RECOVER.update(ts=0.0, result=None)
    if _LEDGER is not None:
        _LEDGER.reset()
    _FSM = LoginFSM(qr_ttl=_QR_TTL, core_grace_s=_CORE_GRACE_S)
    _ACTION.update(recovering=False, starting=False, last_refresh_try=0.0,
                   refresh_failures=0, last_error="", action="switch_account")
    _append_event({"ts": int(time.time()), "stage": "switch_account", "action": "clean_restart",
                   "message": "已切换到全新扫码会话"})
    return {"ok": True, "need_scan": True, "webui_online": _webui_reachable(),
            "onebot_online": qq.online(), "login_url": "/login", "steps": steps,
            "msg": "已退出当前 QQ 的登录态，请用另一个 QQ 扫码登录。"}


def recover(uin: str = "", auto: bool = False) -> dict:
    """Controlled one-shot interface recovery; never called during active QR login."""
    now = time.time(); _init_session(); uin = str(uin or "").strip()
    if not auto:
        if _ACTION.get("recovering"):
            return {"ok": False, "busy": True, "onebot_online": False,
                    "error": "已有一次恢复正在进行，请等待结果；不会重复重启。"}
        if _FSM.stage in {"scanned", "confirming", "logging_in"}:
            return {"ok": False, "transient": True, "protected": True, "onebot_online": False,
                    "error": "扫码确认和 QQ 登录仍在进行，此时不能重启；请保持页面打开。"}
        if _FSM.stage == "onebot_starting":
            elapsed = max(0.0, now - _FSM.stage_since)
            if elapsed < _CORE_GRACE_S:
                left = max(1, int(math.ceil(_CORE_GRACE_S - elapsed)))
                return {"ok": False, "transient": True, "onebot_online": False,
                        "retry_after_s": left,
                        "error": f"QQ 已登录，群文件接口仍在正常启动（剩余宽限约 {left} 秒）；无需重启，也不会更换二维码。"}
            _FSM.note_recovery(now)
        # 手动恢复跨过宽限期后也占用同一把“进行中”锁，避免与后台控制器并发。
        _ACTION["recovering"] = True
    if qq.online():
        if not auto: _ACTION["recovering"] = False
        return {"ok": True, "already": True, "onebot_online": True, "steps": ["群文件接口已经在线"]}
    steps = []
    # 刚扫码成功的账号与旧缓存可能同时存在；恢复前重新问一次，优先使用
    # NapCat 刚标记为 quick-login 的最新账号，避免重登回旧账号。
    if _webui_reachable():
        try:
            acc = _api("/api/QQLogin/GetQuickLoginListNew", timeout=3).get("data") or []
            fresh = [{"uin": str(x.get("uin") or ""), "nick": str(x.get("nickName") or ""),
                      "quick": bool(x.get("isQuickLogin"))} for x in acc
                     if isinstance(x, dict) and str(x.get("uin") or "").isdigit()]
            if fresh:
                _ACCOUNTS.update(list=fresh, ts=time.time())
        except Exception:
            pass
    if not uin.isdigit():
        uin = next((a["uin"] for a in _ACCOUNTS.get("list", []) if a.get("quick") and a["uin"].isdigit()), "")
    if not uin.isdigit():
        uin = next((x for x in local_quick_uins() if x.isdigit()), "")
    # This path is reached only after the core-login grace period has expired,
    # or by an explicit user click. Do exactly one clean restart with the
    # freshest saved account. Avoid WebUI RestartNapCat (inherits old -q) and
    # avoid SetQuickLogin racing a still-starting interface.
    steps.append(f"已刷新本机登录凭证列表，准备使用账号尾号 {uin[-4:] if uin else '未知'} 进行一次受控重启")
    restarted = killed = 0
    if not qq.online():
        rr = napcat_launch.restart(uin=uin if uin.isdigit() else "", timeout=35,
                                   require_onebot=True, force=True)
        steps += rr.get("steps") or []
        restarted = 1 if rr.get("restarted") else 0; killed = int(rr.get("killed") or 0)
    ok = qq.online(); _LOGIN.update(ok=ok, ts=time.time()); _ACCOUNTS["ts"] = 0.0
    result = {"ok": ok, "already": False, "auto": bool(auto), "onebot_online": bool(ok),
              "webui_online": _webui_reachable(), "uin": uin, "restarted": bool(restarted),
              "killed": killed, "steps": steps or ["群文件接口已恢复"],
              "error": "" if ok else "群文件接口仍未就绪；请在提示阶段重试换码或换号，不会自动循环重启。"}
    _append_event({"ts": int(time.time()), "stage": "recover", "action": "recover_interface",
                   "onebot_online": bool(ok), "message": "受控恢复成功" if ok else "受控恢复未成功"})
    if ok:
        _ACTION.update(last_error="", action="recover_interface")
        if _FSM is not None: _FSM.stage = "ready"
    else:
        _ACTION["last_error"] = result["error"]
        if _FSM is not None:
            _FSM.stage = "attention"; _FSM.reason = "interface_failed"; _FSM.stage_since = time.time()
    if not auto: _ACTION["recovering"] = False
    return result


def quick_login(uin: str) -> dict:
    """用 NapCat 已缓存凭证免扫码快速登录；凭证失效会自动回到二维码流程。"""
    if not uin.isdigit() or not (5 <= len(uin) <= 11):
        return {"ok": False, "error": "QQ 号格式不正确"}
    if not _webui_reachable():
        return {"ok": False, "error": "NapCat 未运行，请先点「刷新二维码」自动拉起"}
    try:
        r = _api("/api/QQLogin/SetQuickLogin", {"uin": uin}, timeout=20)
        return {"ok": r.get("code") == 0, "raw": str(r.get("message") or ""),
                "hint": "已提交快速登录，页面会自动检测登录结果；若凭证失效，请改用扫码。"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)[:160]}
