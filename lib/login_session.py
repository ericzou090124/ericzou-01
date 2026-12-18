# -*- coding: utf-8 -*-
"""Pure login-session policy shared by the QQ login controller and tests.

No network or process operations live here.  This module only answers:
  * which user-visible stage are we in?
  * how old is this QR, independent of how it was rendered?
  * is an automatic refresh or recovery allowed right now?
"""
from __future__ import annotations

from dataclasses import dataclass, asdict


STAGE_TEXT = {
    "stopped": "登录服务未运行",
    "starting": "正在启动登录服务",
    "requesting_qr": "正在获取新二维码",
    "qr_ready": "等待手机 QQ 扫码",
    "qr_expired": "二维码已过期，正在自动更新",
    "scanned": "已扫码，请在手机上确认",
    "confirming": "手机已确认，正在验证登录",
    "logging_in": "正在登录 QQ，请稍候",
    "onebot_starting": "QQ 已登录，正在启动群文件接口",
    "ready": "登录完成",
    "attention": "登录需要处理",
}

SCANNED_PHASES = {"qrcode_scanned", "waiting_confirm"}
CONFIRMING_PHASES = {"confirming"}
LOGGING_PHASES = {"logging_in"}
PROTECTED_STAGES = {"scanned", "confirming", "logging_in", "onebot_starting", "ready"}


class QrLedger:
    """Track QR identity and birth time across renders and process restarts."""

    def __init__(self, state: dict | None = None):
        s = state or {}
        self.key = str(s.get("key") or "")
        self.first_seen = float(s.get("first_seen") or 0.0)
        self.generation = int(s.get("generation") or 0)

    def observe(self, key: str, now: float, age_hint: float = 0.0) -> dict:
        key = str(key or "")
        if not key:
            return {"key": "", "age_s": 0, "generation": self.generation, "changed": False}
        if key != self.key:
            # On the first observation after process start the official cache
            # mtime is useful: it exposes an already-old QR.  Once a key change
            # is actually observed, its lease starts now.
            birth = now - max(0.0, float(age_hint or 0.0)) if not self.key else now
            self.key, self.first_seen = key, birth
            self.generation += 1
            changed = True
        else:
            changed = False
        return {"key": self.key, "age_s": max(0, int(now - self.first_seen)),
                "generation": self.generation, "changed": changed,
                "first_seen": self.first_seen}

    def reset(self) -> None:
        self.key = ""; self.first_seen = 0.0

    def snapshot(self) -> dict:
        return {"key": self.key, "first_seen": self.first_seen, "generation": self.generation}


@dataclass
class SessionSnapshot:
    stage: str
    stage_text: str
    raw_phase: str
    stage_since: float
    stage_age_s: int
    qr_visible: bool
    qr_age_s: int
    qr_expires_in_s: int
    qr_generation: int
    refresh_allowed: bool
    core_grace_remaining_s: int
    auto_recovery_used: bool
    reason: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


class LoginFSM:
    """Map NapCat's noisy raw phases to monotonic, user-visible stages."""

    def __init__(self, *, qr_ttl: int = 90, core_grace_s: int = 28,
                 state: dict | None = None):
        s = state or {}
        self.qr_ttl = int(qr_ttl); self.core_grace_s = int(core_grace_s)
        self.stage = str(s.get("stage") or "stopped")
        self.stage_since = float(s.get("stage_since") or 0.0)
        self.raw_phase = str(s.get("raw_phase") or "")
        self.auto_recovery_used = bool(s.get("auto_recovery_used"))
        self.reason = str(s.get("reason") or "")
        self.qr_generation = int(s.get("qr_generation") or 0)
        self.refresh_failed = False
        self.attempt_started = False
        self.rollback_since = 0.0

    def reset_attempt(self, now: float) -> None:
        self.auto_recovery_used = False; self.reason = ""

    def note_recovery(self, now: float) -> None:
        self.auto_recovery_used = True

    def observe(self, sample: dict, now: float) -> SessionSnapshot:
        raw = str(sample.get("raw_phase") or "")
        qr_accepted = bool(sample.get("qr_accepted"))
        onebot = bool(sample.get("onebot_online"))
        webui_login = bool(sample.get("webui_is_login"))
        qr_key = str(sample.get("qr_key") or "")
        qr_age = max(0, int(sample.get("qr_age_s") or 0))
        qr_gen = int(sample.get("qr_generation") or 0)
        has_qr = bool(sample.get("has_qr"))
        running = bool(sample.get("running"))
        installed = bool(sample.get("installed", True))

        gen_changed = qr_gen != self.qr_generation
        if gen_changed:
            self.qr_generation = qr_gen
            # Seeing a brand-new QR means any previous failed login attempt is
            # over; the new attempt gets its own one-shot recovery budget.
            self.auto_recovery_used = False
            self.refresh_failed = False
            if self.reason == "login_rolled_back":
                # A new QR requested after an actual rollback starts a clean
                # user-driven attempt.
                self.attempt_started = False; self.rollback_since = 0.0; self.reason = ""

        if onebot:
            stage, reason = "ready", ""
        elif sample.get("recovering"):
            stage, reason = "starting", "recovering"
        elif sample.get("account_conflict"):
            stage, reason = "attention", "account_conflict"
        elif webui_login or raw == "core_ready":
            if self.auto_recovery_used:
                stage, reason = "attention", "interface_failed"
            else:
                stage, reason = "onebot_starting", ""
        elif raw in LOGGING_PHASES or (qr_accepted and raw not in SCANNED_PHASES | CONFIRMING_PHASES):
            stage, reason = "logging_in", ""
        elif raw in CONFIRMING_PHASES:
            stage, reason = "confirming", ""
        elif raw in SCANNED_PHASES or qr_accepted:
            stage, reason = "scanned", ""
        elif not installed:
            stage, reason = "attention", "not_installed"
        elif not running:
            stage, reason = "stopped", ""
        elif qr_key and qr_age >= self.qr_ttl:
            stage, reason = "qr_expired", "ttl"
        elif has_qr and qr_key:
            stage, reason = "qr_ready", ""
        elif sample.get("recovering"):
            stage, reason = "starting", "recovering"
        elif sample.get("starting"):
            stage, reason = "starting", ""
        else:
            stage, reason = "requesting_qr", ""

        if stage == "qr_expired" and self.refresh_failed:
            stage, reason = "attention", "refresh_failed"

        if stage in {"scanned", "confirming", "logging_in", "onebot_starting"}:
            self.attempt_started = True; self.rollback_since = 0.0
        elif stage == "ready":
            self.attempt_started = False; self.rollback_since = 0.0
        elif self.attempt_started and stage in {"qr_ready", "qr_expired", "requesting_qr"} and not sample.get("recovering"):
            # Raw WebUI phases can flap for one or two polls around scan
            # acceptance. Hold the protected stage briefly; if the service
            # really returned to QR mode, explain the failed confirmation
            # instead of silently showing another code and looking like a loop.
            if not self.rollback_since:
                self.rollback_since = now
            if now - self.rollback_since < 2.5:
                stage, reason = "logging_in", "checking"
            else:
                stage, reason = "attention", "login_rolled_back"

        if stage != self.stage:
            self.stage, self.stage_since = stage, now
        self.raw_phase = raw
        if stage != "attention":
            self.reason = reason
        elif reason:
            self.reason = reason

        elapsed = max(0.0, now - self.stage_since) if self.stage_since else 0.0
        grace_left = 0
        if stage == "onebot_starting":
            grace_left = max(0, int(round(self.core_grace_s - elapsed)))
            if elapsed >= self.core_grace_s:
                if not self.auto_recovery_used:
                    self.reason = "interface_stuck"
                else:
                    self.stage, self.stage_since, self.reason = "attention", now, "interface_failed"
                    stage = self.stage
        visible = stage == "qr_ready"
        expires = max(0, self.qr_ttl - qr_age) if qr_key else 0
        text = STAGE_TEXT.get(stage, stage)
        if stage == "attention" and self.reason == "login_rolled_back": text = "上次扫码未完成，请重新扫码"
        elif stage == "attention" and self.reason == "interface_failed": text = "群文件接口需要恢复"
        return SessionSnapshot(stage=stage, stage_text=text, raw_phase=raw,
                               stage_since=self.stage_since, stage_age_s=int(elapsed if stage == self.stage else 0),
                               qr_visible=visible, qr_age_s=qr_age, qr_expires_in_s=expires,
                               qr_generation=qr_gen, refresh_allowed=stage in {"qr_expired", "attention"} and self.reason in {"ttl", "refresh_failed"},
                               core_grace_remaining_s=grace_left, auto_recovery_used=self.auto_recovery_used,
                               reason=self.reason)

    def snapshot(self) -> dict:
        return {"stage": self.stage, "stage_since": self.stage_since, "raw_phase": self.raw_phase,
                "auto_recovery_used": self.auto_recovery_used, "reason": self.reason,
                "qr_generation": self.qr_generation}
