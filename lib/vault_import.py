"""Obsidian 导入中心：全量清单、只读计划、确认后的后台任务。

本模块把“选什么、从哪里来、导入哪个库、现在进行到哪一步”变成显式数据。
它不根据当前页面、前 N 条或离线状态替用户补选，也不把未选择的本机文件混入任务。

安全边界与旧下载通道一致：
- 清单和计划只读；
- 任务必须带 confirm=true，并绑定服务端签发且未过期的计划；
- 本机副本只接受 localimport.scan 已按白名单、文件名、扩展名校验的路径；
- 每个成功条目立即原子保存目录与索引，再写入任务历史；
- QQ 下载继续复用 download._process_one 的重试、扩展名与正文抽取流水线。
"""
from __future__ import annotations

import copy
import secrets
import threading
import time
from datetime import datetime
from pathlib import Path

from . import catalog, config, download, extract, index, localimport, qq, vault

CHANNELS = ("auto", "local", "qq")
CHANNEL_LABEL = {
    "auto": "智能（本机副本优先，否则 QQ 下载）",
    "local": "仅本机已另存副本",
    "qq": "仅 QQ 在线下载",
    "vault": "用目标库现有原文件修复",
}
PLAN_TTL_S = 15 * 60
HISTORY_LIMIT = 30


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _norm_path(path: Path | str) -> str:
    try:
        return str(Path(path).resolve()).casefold()
    except (OSError, ValueError):
        return str(path).casefold()


def _source_brief(source: dict | None) -> dict:
    source = source or {}
    return {
        "mode": str(source.get("mode") or "init"),
        "online": bool(source.get("online")),
        "qq_online": bool(source.get("qq_online")),
        "updated_at": str(source.get("updated_at") or ""),
        "errors": [str(e)[:160] for e in (source.get("errors") or [])[:3]],
    }


def _qq_brief(state: dict | None) -> dict:
    state = state or {}
    session = state.get("session") or {}
    return {
        "is_login": bool(state.get("is_login")),
        "onebot_online": bool(state.get("onebot_online")),
        "account_conflict": bool(state.get("account_conflict")),
        "napcat_running": bool(state.get("napcat_running")),
        "stage": str(session.get("stage") or state.get("phase") or ""),
        "phase_text": str(state.get("phase_text") or ""),
        "updated_at": str(state.get("updated_at") or ""),
    }


def _probe_item(root: Path, x: dict) -> dict:
    """按目标库的真实文件判定健康度，不盲信目录里的 downloaded 布尔值。"""
    rel = str(x.get("asset") or vault.asset_rel(x))
    dest = root / rel
    try:
        asset_ok = dest.is_file() and dest.stat().st_size > 0
    except OSError:
        asset_ok = False
    note_rel = str(x.get("note") or vault.note_rel(x))
    note_ok = (root / note_rel).is_file()
    body_ok = index.body_path(x["id"]).is_file()
    healthy = bool(x.get("downloaded") and asset_ok and note_ok and body_ok)
    return {"asset_ok": asset_ok, "note_ok": note_ok, "body_ok": body_ok,
            "healthy": healthy, "asset_rel": rel}


def inventory(cat: dict, source: dict | None = None, qq_state: dict | None = None) -> dict:
    """返回目录里全部已抓取条目的导入视角（只读）。"""
    root = vault.v()
    source_b = _source_brief(source)
    qq_b = _qq_brief(qq_state)
    qq_ready_global = bool(source_b["mode"] == "live" and source_b["qq_online"])
    scan = localimport.scan(cat)
    local_by_id = {str(f["id"]): f for f in (scan.get("files") or []) if f.get("id") and f.get("path")}
    items: list[dict] = []
    summary = {k: 0 for k in ("total", "imported", "repair", "missing", "ready", "unavailable",
                              "local_ready", "qq_ready", "selectable")}
    for x in catalog.items(cat):
        iid = str(x.get("id") or "")
        probe = _probe_item(root, x)
        local = local_by_id.get(iid)
        channels: list[str] = []
        if probe["healthy"]:
            status = "imported"
            reason = "already_imported"
        elif probe["asset_ok"]:
            status = "repair"
            reason = "repair_from_vault_asset"
            channels = ["vault"]
        else:
            if local:
                channels.append("local")
            if qq_ready_global and x.get("file_id") and not x.get("qq_unavailable"):
                channels.append("qq")
            if x.get("downloaded"):
                status = "missing"
                reason = "asset_missing" if channels else "asset_missing_no_channel"
            elif channels:
                status = "ready"
                reason = "ready"
            else:
                status = "unavailable"
                reason = "qq_file_unavailable" if x.get("qq_unavailable") else "no_available_channel"
        ext = str(x.get("ext") or Path(str(x.get("name") or "")).suffix).lower()
        size_bytes = int((local or {}).get("size_bytes") or x.get("size_bytes") or 0)
        item = {
            "id": iid, "name": str(x.get("name") or ""), "ext": ext,
            "size_bytes": size_bytes, "size": qq.fmt_size(size_bytes) if size_bytes else str(x.get("size") or ""),
            "source": str(x.get("source") or ""), "group": str(x.get("group") or ""),
            "domain": str(x.get("domain") or ""), "subject": str(x.get("subject") or ""),
            "kind": str(x.get("kind") or ""), "uploaded_at": str(x.get("uploaded_at") or ""),
            "downloaded_flag": bool(x.get("downloaded")), "status": status,
            "channels": channels, "selectable": status != "imported" and bool(channels),
            "reason_code": reason, "asset_ok": probe["asset_ok"], "note_ok": probe["note_ok"],
            "body_ok": probe["body_ok"], "local_ready": "local" in channels,
            "qq_ready": "qq" in channels, "qq_unavailable": bool(x.get("qq_unavailable")),
        }
        items.append(item)
        summary["total"] += 1
        summary[status] += 1
        summary["local_ready"] += int(item["local_ready"])
        summary["qq_ready"] += int(item["qq_ready"])
        summary["selectable"] += int(item["selectable"])
    items.sort(key=lambda i: (i["status"] == "imported", i["name"].casefold(), i["id"]))
    try:
        target = vault.status(cat)
    except Exception as e:  # noqa: BLE001 - 清单仍应可用于诊断库错误
        target = {"ok": False, "path": str(root), "name": root.name, "error": str(e)[:160]}
    return {
        "ok": True, "generated_at": _now(), "source": source_b, "qq": qq_b,
        "target": target, "cap": int(config.CFG.get("max_download_per_batch", 30)),
        "local_scan": {"dirs": scan.get("dirs") or [], "matched": scan.get("matched", 0),
                       "pending": scan.get("pending", 0), "unmatched": scan.get("unmatched", 0)},
        "items": items, "summary": summary,
        "policy": {"implicit_selection": False, "auto_widen": False, "confirm_required": True},
    }


def normalize_channel(value: str | None) -> str:
    channel = str(value or "auto").strip().lower()
    return channel if channel in CHANNELS else "auto"


class ImportService:
    """计划签发与单任务执行。任务历史只落本机 state，不进入 Git。"""

    def __init__(self, finalizer=None):
        self.lock = threading.RLock()
        self.plans: dict[str, dict] = {}
        self.jobs: dict[str, dict] = {}
        self.threads: dict[str, threading.Thread] = {}
        self.active_job = ""
        self.finalizer = finalizer
        self._load_history()

    def set_finalizer(self, finalizer) -> None:
        self.finalizer = finalizer

    def _history_path(self) -> Path:
        return config.state("import_jobs.json")

    def _load_history(self) -> None:
        data = config.read_json(self._history_path(), {}) or {}
        rows = data.get("jobs") if isinstance(data, dict) else []
        for raw in rows or []:
            if not isinstance(raw, dict) or not raw.get("id"):
                continue
            job = copy.deepcopy(raw)
            if job.get("state") in ("queued", "running"):
                job["state"] = "interrupted"
                job["error"] = "服务在任务结束前退出；已完成条目已保存，可重新选择未成功项继续。"
                job["finished_at"] = job.get("finished_at") or _now()
            self.jobs[str(job["id"])] = job

    def _persist_locked(self) -> None:
        rows = sorted(self.jobs.values(), key=lambda j: (j.get("created_at") or "", j.get("id") or ""), reverse=True)
        finished = [j for j in rows if j.get("state") not in ("queued", "running")]
        active = [j for j in rows if j.get("state") in ("queued", "running")]
        keep = active + finished[:HISTORY_LIMIT]
        config.write_json(self._history_path(), {"version": 1, "updated_at": _now(),
                                                "jobs": [copy.deepcopy(j) for j in keep]})

    def _prune_plans_locked(self) -> None:
        now = time.time()
        for pid in [k for k, p in self.plans.items() if now - float(p.get("created_ts") or 0) > PLAN_TTL_S]:
            self.plans.pop(pid, None)

    def create_plan(self, cat: dict, ids: list[str], channel: str = "auto",
                    source: dict | None = None, qq_state: dict | None = None) -> dict:
        """只读计划：只接受显式 ids；不补选、不放宽、不写目录或库。"""
        inv = inventory(cat, source, qq_state)
        by_id = {i["id"]: i for i in inv["items"]}
        ordered: list[str] = []
        seen: set[str] = set()
        for raw in ids or []:
            iid = str(raw or "").strip()
            if iid and iid not in seen:
                seen.add(iid)
                ordered.append(iid)
        channel = normalize_channel(channel)
        tasks, blocked, skipped = [], [], []
        total_bytes, import_count, repair_count = 0, 0, 0
        local_count, qq_count = 0, 0
        for iid in ordered:
            item = by_id.get(iid)
            if not item:
                blocked.append({"id": iid, "reason_code": "not_in_catalog"})
                continue
            status, ready = item["status"], item["channels"]
            if status == "imported":
                skipped.append({"id": iid, "reason_code": "already_imported"})
                continue
            if status == "repair":
                tasks.append({"id": iid, "action": "repair", "steps": ["vault"]})
                repair_count += 1
                total_bytes += int(item["size_bytes"] or 0)
                continue
            if channel == "local":
                steps = ["local"] if "local" in ready else []
            elif channel == "qq":
                steps = ["qq"] if "qq" in ready else []
            else:
                steps = [c for c in ("local", "qq") if c in ready]
            if not steps:
                code = ("qq_offline_no_local" if channel == "qq" and not inv["source"]["online"] else
                        "local_copy_missing" if channel == "local" else
                        "qq_offline_no_local" if not inv["source"]["online"] else
                        (item.get("reason_code") if item.get("reason_code") in ("qq_file_unavailable", "no_available_channel")
                         else "no_available_channel"))
                blocked.append({"id": iid, "reason_code": code})
                continue
            tasks.append({"id": iid, "action": "import", "steps": steps})
            import_count += 1
            total_bytes += int(item["size_bytes"] or 0)
            local_count += int("local" in steps)
            qq_count += int("qq" in steps)
        plan_id = "plan_" + secrets.token_urlsafe(12)
        target = inv["target"]
        plan = {
            "ok": True, "plan_id": plan_id, "created_at": _now(), "created_ts": time.time(),
            "expires_in_s": PLAN_TTL_S, "channel": channel, "channel_label": CHANNEL_LABEL[channel],
            "target": {"path": str(target.get("path") or vault.v()), "name": str(target.get("name") or vault.v().name)},
            "source": inv["source"], "qq": inv["qq"], "tasks": tasks,
            "blocked": blocked, "skipped": skipped,
            "summary": {"selected": len(ordered), "planned": len(tasks), "import": import_count,
                        "repair": repair_count, "blocked": len(blocked), "skipped": len(skipped),
                        "total_bytes": total_bytes, "local_first_or_only": local_count, "qq_capable": qq_count},
        }
        with self.lock:
            self._prune_plans_locked()
            self.plans[plan_id] = plan
        public = copy.deepcopy(plan)
        public.pop("created_ts", None)
        return public

    def start_job(self, cat: dict, plan_id: str, confirm: bool, options: dict | None = None,
                  source: dict | None = None) -> dict:
        if not confirm:
            return {"ok": False, "error": "开始导入前必须显式确认（confirm=true）"}
        options = dict(options or {})
        with self.lock:
            self._prune_plans_locked()
            plan = self.plans.get(str(plan_id or ""))
            if not plan:
                return {"ok": False, "error": "导入计划不存在或已过期，请核对选择后重新生成计划"}
            if self.active_job and self.jobs.get(self.active_job, {}).get("state") in ("queued", "running"):
                return {"ok": False, "error": "已有导入任务正在运行；请等待完成或先取消", "active_job": self.active_job}
            planned_target = _norm_path(plan["target"]["path"])
            if planned_target != _norm_path(vault.v()):
                return {"ok": False, "error": "目标库在确认前发生了变化，请重新生成计划"}
            if not plan.get("tasks"):
                return {"ok": False, "error": "计划里没有可导入的条目；请处理被阻止的原因或改选其他文件",
                        "plan_id": plan_id}
            job_id = "imp_" + datetime.now().strftime("%Y%m%d_%H%M%S_") + secrets.token_hex(3)
            brief = _source_brief(source)
            job = {
                "id": job_id, "state": "queued", "created_at": _now(), "started_at": "", "finished_at": "",
                "plan_id": plan_id, "channel": plan["channel"], "channel_label": plan["channel_label"],
                "target": copy.deepcopy(plan["target"]), "options": {"open_after": bool(options.get("open_after", True))},
                "source": brief, "tasks": copy.deepcopy(plan["tasks"]), "results": [],
                "progress": {"total": len(plan["tasks"]), "done": 0, "succeeded": 0, "failed": 0,
                             "skipped": 0, "percent": 0},
                "current": None, "cancel_requested": False, "error": "", "finish": None,
            }
            self.plans.pop(str(plan_id), None)
            self.jobs[job_id] = job
            self.active_job = job_id
            self._persist_locked()
            public = copy.deepcopy(job)
            thread = threading.Thread(target=self._run_job, args=(job_id, cat), daemon=True,
                                      name=f"vault-import-{job_id[-8:]}")
            self.threads[job_id] = thread
            thread.start()
        return {"ok": True, "job": public}

    def get_job(self, job_id: str) -> dict:
        with self.lock:
            job = self.jobs.get(str(job_id or ""))
            if not job:
                return {"ok": False, "error": "导入任务不存在"}
            return {"ok": True, "job": copy.deepcopy(job)}

    def list_jobs(self, limit: int = 12) -> dict:
        with self.lock:
            rows = sorted(self.jobs.values(), key=lambda j: (j.get("created_at") or "", j.get("id") or ""), reverse=True)
            return {"ok": True, "jobs": [copy.deepcopy(j) for j in rows[:max(1, int(limit))]],
                    "active_job": self.active_job if self.active_job in self.jobs else ""}

    def cancel(self, job_id: str) -> dict:
        with self.lock:
            job = self.jobs.get(str(job_id or ""))
            if not job:
                return {"ok": False, "error": "导入任务不存在"}
            if job.get("state") not in ("queued", "running"):
                return {"ok": False, "error": "任务已经结束，无需取消"}
            job["cancel_requested"] = True
            job["error"] = "已请求取消：当前文件完成后停止，未处理项不会执行。"
            self._persist_locked()
            return {"ok": True, "job": copy.deepcopy(job)}

    def wait(self, job_id: str, timeout: float = 30.0) -> dict:
        """测试与 CLI 辅助：等待执行线程退出，不改变任务语义。"""
        with self.lock:
            thread = self.threads.get(str(job_id or ""))
        if thread:
            thread.join(timeout=timeout)
        return self.get_job(job_id)

    def _execute_task(self, cat: dict, task: dict) -> dict:
        iid = str(task.get("id") or "")
        x = catalog.by_id(cat, iid)
        if not x:
            return {"id": iid, "name": "", "ok": False, "error": "目录中已不存在该条目", "code": "not_in_catalog"}
        action, steps = task.get("action") or "import", list(task.get("steps") or [])
        if action == "repair" or steps == ["vault"]:
            return self._repair_from_asset(x)
        attempts: list[dict] = []
        qq_uuid_invalid = False
        last: dict = {"id": iid, "name": x.get("name", ""), "ok": False, "error": "没有可用通道"}
        for channel in steps:
            if channel == "local":
                found = next((f for f in localimport.scan(cat).get("files", []) if str(f.get("id")) == iid), None)
                if not found:
                    res = {"ok": False, "error": "计划中的本机副本已不可用"}
                else:
                    res, _ok = localimport._one(x, Path(str(found["path"])))  # noqa: SLF001 - 复用已验证的复制+抽取流水线
            elif channel == "qq":
                if not qq.online():
                    res = {"ok": False, "error": "QQ 当前离线，严格在线通道未执行"}
                else:
                    res, _ok, _x = download._process_one(x)  # noqa: SLF001 - 复用重试+抽取流水线
            else:
                res = {"ok": False, "error": f"未知通道 {channel}"}
            attempts.append({"channel": channel, "ok": bool(res.get("ok")), "error": str(res.get("error") or "")})
            if channel == "qq" and not res.get("ok"):
                err = str(res.get("error") or "")
                if "fileUUID not found" in err or "file uuid not found" in err.lower():
                    qq_uuid_invalid = True
                    x["qq_unavailable"] = True
                    x["qq_error"] = err[:180]
            last = dict(res)
            if res.get("ok"):
                last.update({"channel": channel, "action": action, "attempts": attempts})
                return last
        last = dict(last)
        last.update({"id": iid, "name": x.get("name", ""), "ok": False, "action": action,
                     "attempts": attempts, "code": "all_channels_failed",
                     "error": "；".join(f"{a['channel']}: {a['error']}" for a in attempts if a.get("error")) or str(last.get("error") or "导入失败")})
        if qq_uuid_invalid:
            last["code"] = "qq_file_unavailable"
            last["error"] += "（QQ 返回该文件 UUID 已失效；需群内重新分享、刷新来源拿到新 file_id，或改用本机副本）"
        return last

    def _repair_from_asset(self, x: dict) -> dict:
        iid, name = str(x.get("id") or ""), str(x.get("name") or "")
        root = vault.v()
        rel = str(x.get("asset") or vault.asset_rel(x))
        dest = root / rel
        if not dest.is_file() or dest.stat().st_size <= 0:
            return {"id": iid, "name": name, "ok": False, "action": "repair", "channel": "vault",
                    "error": "目标库中的原文件在修复前消失，请重新选择来源", "code": "asset_disappeared"}
        try:
            body, status = extract.extract(dest, int(config.CFG.get("max_chars_per_file", 60000)))
            index.body_path(iid).write_text(body, encoding="utf-8")
            x.update({"downloaded": True, "asset": rel, "summary": extract.summarize(body),
                      "extract_status": status, "body_chars": len(body),
                      "size_bytes": dest.stat().st_size, "size": qq.fmt_size(dest.stat().st_size),
                      "import_mode": "vault_asset_repair"})
            x["note"] = vault.write_note(x, body)
            return {"id": iid, "name": name, "ok": True, "action": "repair", "channel": "vault",
                    "asset": rel, "note": x["note"], "status": status}
        except Exception as e:  # noqa: BLE001
            return {"id": iid, "name": name, "ok": False, "action": "repair", "channel": "vault",
                    "error": f"{type(e).__name__}: {str(e)[:160]}", "code": "repair_failed"}

    def _run_job(self, job_id: str, cat: dict) -> None:
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                return
            job["state"] = "running"
            job["started_at"] = _now()
            self._persist_locked()
        try:
            while True:
                with self.lock:
                    job = self.jobs[job_id]
                    if job.get("cancel_requested"):
                        break
                    done = len(job["results"])
                    tasks = job["tasks"]
                    if done >= len(tasks):
                        break
                    task = tasks[done]
                    xname = str((catalog.by_id(cat, str(task.get("id") or "")) or {}).get("name") or "")
                    job["current"] = {"id": task.get("id"), "name": xname, "action": task.get("action"),
                                      "steps": task.get("steps") or [], "index": done + 1}
                    self._persist_locked()
                result = self._execute_task(cat, task)
                ok = bool(result.get("ok"))
                if ok:
                    catalog.save(cat)
                    index.sync(cat)
                elif result.get("code") == "qq_file_unavailable":
                    catalog.save(cat)
                with self.lock:
                    job = self.jobs[job_id]
                    job["results"].append(result)
                    prog = job["progress"]
                    prog["done"] = len(job["results"])
                    prog["succeeded"] = sum(1 for r in job["results"] if r.get("ok"))
                    prog["failed"] = sum(1 for r in job["results"] if not r.get("ok"))
                    prog["skipped"] = sum(1 for r in job["results"] if r.get("skipped"))
                    prog["percent"] = int(round(prog["done"] * 100 / max(1, prog["total"])))
                    job["current"] = None
                    self._persist_locked()
            self._finish_job(job_id, cat)
        except Exception as e:  # noqa: BLE001 - 后台线程必须收尾并释放活动锁
            with self.lock:
                job = self.jobs.get(job_id)
                if job:
                    job["state"] = "failed"
                    job["error"] = f"导入任务异常：{type(e).__name__}: {str(e)[:200]}"
                    job["finished_at"] = _now()
                    job["current"] = None
                    self._persist_locked()
                    if self.active_job == job_id:
                        self.active_job = ""

    def _finish_job(self, job_id: str, cat: dict) -> None:
        with self.lock:
            job = self.jobs[job_id]
            results = list(job["results"])
            cancelled = bool(job.get("cancel_requested"))
            ok_results = [r for r in results if r.get("ok")]
            failed_results = [r for r in results if not r.get("ok")]
            total = len(job["tasks"])
        finish, finalize_error = None, ""
        if ok_results and self.finalizer:
            actual = ok_results + failed_results
            r = {"ok": True, "mode": "import_center", "results": actual,
                 "requested": total, "attempted": len(results), "succeeded": len(ok_results),
                 "imported": len(ok_results), "skipped_over_cap": 0, "job_id": job_id,
                 "_skip_broad_refresh": True}
            try:
                finalized = self.finalizer(cat, r, {"open_after": bool((job.get("options") or {}).get("open_after", True)),
                                                      "job_id": job_id}, job.get("channel_label") or "导入中心") or r
                finish = {k: finalized.get(k) for k in ("imported", "attempted", "breakdown", "notes_refreshed",
                                                        "outlines", "report", "open", "opened", "vault", "counts")
                          if k in finalized}
            except Exception as e:  # noqa: BLE001
                finalize_error = f"{type(e).__name__}: {str(e)[:180]}"
        with self.lock:
            job = self.jobs[job_id]
            if cancelled:
                state = "cancelled"
                if not job.get("error"):
                    job["error"] = "已按要求取消，未处理项保持未导入。"
            elif len(ok_results) == total and total > 0:
                state = "completed"
            elif ok_results:
                state = "partial"
            else:
                state = "failed"
            job["state"] = state
            job["finished_at"] = _now()
            job["current"] = None
            job["finish"] = finish
            if finalize_error:
                job["finalize_error"] = finalize_error
                job["error"] = (job.get("error") + "；" if job.get("error") else "") + "收尾失败：" + finalize_error
            self._persist_locked()
            if self.active_job == job_id:
                self.active_job = ""
