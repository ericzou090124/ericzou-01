"""v4 导入中心隔离测试。

所有目录、目录数据、任务历史和测试文件都在临时目录内；不访问 QQ、不打开 Obsidian，
不修改真实配置/注册表/用户资料库。QQ 成功与失败路径用最小替身只验证任务编排。
"""
from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib import catalog, config, download, extract, index, localimport, qq, vault, vault_import


def item(iid: str, name: str, *, downloaded: bool = False, file_id: str = "fid") -> dict:
    return {
        "id": iid, "name": name, "ext": Path(name).suffix.lower(), "size_bytes": 16,
        "size": "16 B", "source": "QQ群", "group": "测试群", "group_id": 1,
        "domain": "测试领域", "subject": "测试学科", "kind": "测试类型",
        "tags": ["测试"], "uploaded_at": "2026-01-01", "uploader": "tester",
        "path": "/" + name, "file_id": file_id, "busid": 102,
        "downloaded": downloaded, "asset": "", "note": "", "summary": "", "body_chars": 0,
    }


class VaultImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="rm-import-center-")
        self.root = Path(self.tmp.name)
        self.vault = self.root / "vault"
        self.inbox = self.root / "inbox"
        self.vault.mkdir()
        self.inbox.mkdir()
        self.orig = {
            "CFG": copy.deepcopy(config.CFG), "STATE": config.STATE, "ROOT": config.ROOT,
            "CONFIG_PATH": config.CONFIG_PATH,
        }
        config.CFG["vault"] = str(self.vault)
        config.CFG["vault_name"] = self.vault.name
        config.CFG["local_import_dirs"] = [str(self.inbox)]
        config.CFG["max_download_per_batch"] = 30
        config.CFG["allowed_ext"] = [".txt", ".md", ".pdf"]
        config.STATE = self.root / "state"
        config.STATE.mkdir()
        self.dirs_patch = mock.patch.object(localimport, "dirs", return_value=[self.inbox.resolve()])
        self.dirs_patch.start()
        self.cat = {"version": 3, "updated_at": "", "items": [
            item("rq-local1", "local-note.txt"),
            item("rq-remote1", "remote-only.txt"),
            item("rq-miss01", "missing-but-saved.txt", downloaded=True),
            item("rq-repair", "repair-from-vault.txt", downloaded=True),
        ]}
        (self.inbox / "local-note.txt").write_text("本机副本正文 alpha", encoding="utf-8")
        (self.inbox / "missing-but-saved.txt").write_text("修复缺失资产 beta", encoding="utf-8")
        repair = self.cat["items"][3]
        rel = vault.asset_rel(repair)
        dest = self.vault / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text("只重建笔记与正文索引 gamma", encoding="utf-8")
        repair["asset"] = rel
        self.online = {"mode": "live", "online": True, "qq_online": True, "updated_at": "t0", "errors": []}
        self.offline = {"mode": "snapshot", "online": False, "qq_online": False, "updated_at": "t0", "errors": ["offline"]}
        self.login = {"is_login": True, "onebot_online": True, "session": {"stage": "ready"}}
        self.service = vault_import.ImportService(finalizer=self._finalizer)

    def tearDown(self):
        self.dirs_patch.stop()
        config.CFG.clear()
        config.CFG.update(self.orig["CFG"])
        config.STATE = self.orig["STATE"]
        config.ROOT = self.orig["ROOT"]
        config.CONFIG_PATH = self.orig["CONFIG_PATH"]
        self.tmp.cleanup()

    @staticmethod
    def _finalizer(cat, r, body, source):
        vault.deploy_plugin()
        r["outlines"] = vault.build_outlines(cat)
        r["report"] = vault.write_import_report(cat, r.get("results") or [], {"source": source})
        r["vault"] = vault.status(cat)
        r["open"] = {"ok": True, "opened": False, "method": "skipped"}
        r["opened"] = False
        return r

    def test_inventory_is_truthful_and_read_only(self):
        before = copy.deepcopy(self.cat)
        inv = vault_import.inventory(self.cat, self.online, self.login)
        by = {i["id"]: i for i in inv["items"]}
        self.assertEqual(inv["summary"], {
            "total": 4, "imported": 0, "repair": 1, "missing": 1, "ready": 2,
            "unavailable": 0, "local_ready": 2, "qq_ready": 3, "selectable": 4,
        })
        self.assertEqual(by["rq-local1"]["channels"], ["local", "qq"])
        self.assertEqual(by["rq-remote1"]["channels"], ["qq"])
        self.assertEqual(by["rq-miss01"]["status"], "missing")
        self.assertTrue(by["rq-miss01"]["downloaded_flag"])
        self.assertEqual(by["rq-repair"]["status"], "repair")
        self.assertEqual(by["rq-repair"]["channels"], ["vault"])
        self.assertEqual(self.cat, before)
        self.assertEqual(list(self.vault.rglob("*.md")), [])
        st = vault.status(self.cat)
        self.assertEqual((st["downloaded"], st["recorded_downloaded"], st["missing_assets"]), (1, 2, 1))

    def test_offline_inventory_and_plan_never_widen(self):
        inv = vault_import.inventory(self.cat, self.offline, {"is_login": False})
        by = {i["id"]: i for i in inv["items"]}
        self.assertEqual(by["rq-local1"]["channels"], ["local"])
        self.assertEqual(by["rq-remote1"]["status"], "unavailable")
        plan = self.service.create_plan(self.cat, ["rq-remote1"], "auto", self.offline, {})
        self.assertEqual(plan["summary"]["planned"], 0)
        self.assertEqual(plan["blocked"][0]["reason_code"], "qq_offline_no_local")
        plan2 = self.service.create_plan(self.cat, ["rq-local1"], "auto", self.offline, {})
        self.assertEqual([t["id"] for t in plan2["tasks"]], ["rq-local1"])
        self.assertEqual(plan2["tasks"][0]["steps"], ["local"])
        self.assertFalse(self.service.start_job(self.cat, plan2["plan_id"], False, {}, self.offline)["ok"])

    def test_local_job_writes_real_ignored_files_and_persists_history(self):
        plan = self.service.create_plan(self.cat, ["rq-local1"], "local", self.offline, {})
        started = self.service.start_job(self.cat, plan["plan_id"], True, {"open_after": False}, self.offline)
        self.assertTrue(started["ok"])
        done = self.service.wait(started["job"]["id"], 15)["job"]
        self.assertEqual(done["state"], "completed", done)
        self.assertEqual(done["progress"]["succeeded"], 1)
        self.assertEqual(done["results"][0]["channel"], "local")
        x = catalog.by_id(self.cat, "rq-local1")
        self.assertTrue(x["downloaded"])
        self.assertTrue((self.vault / x["asset"]).is_file())
        self.assertTrue((self.vault / x["note"]).is_file())
        self.assertIn("alpha", index.body_path(x["id"]).read_text(encoding="utf-8"))
        self.assertTrue((self.vault / done["finish"]["report"]).is_file())
        self.assertTrue((config.STATE / "import_jobs.json").is_file())
        inv = vault_import.inventory(self.cat, self.offline, {})
        self.assertEqual({i["id"]: i for i in inv["items"]}["rq-local1"]["status"], "imported")
        loaded = vault_import.ImportService(finalizer=self._finalizer)
        self.assertEqual(loaded.get_job(done["id"])["job"]["state"], "completed")

    def test_repair_and_missing_asset_recovery(self):
        plan = self.service.create_plan(self.cat, ["rq-repair", "rq-miss01"], "auto", self.offline, {})
        tasks = {t["id"]: t for t in plan["tasks"]}
        self.assertEqual(tasks["rq-repair"]["steps"], ["vault"])
        self.assertEqual(tasks["rq-miss01"]["steps"], ["local"])
        started = self.service.start_job(self.cat, plan["plan_id"], True, {"open_after": False}, self.offline)
        done = self.service.wait(started["job"]["id"], 15)["job"]
        self.assertEqual(done["state"], "completed", done)
        results = {r["id"]: r for r in done["results"]}
        self.assertEqual(results["rq-repair"]["channel"], "vault")
        self.assertEqual(results["rq-miss01"]["channel"], "local")
        for iid in ("rq-repair", "rq-miss01"):
            x = catalog.by_id(self.cat, iid)
            self.assertTrue((self.vault / x["asset"]).is_file(), iid)
            self.assertTrue((self.vault / x["note"]).is_file(), iid)
            self.assertTrue(index.body_path(iid).is_file(), iid)

    def test_auto_falls_back_to_qq_only_for_selected_item(self):
        path = self.inbox / "local-note.txt"
        plan = self.service.create_plan(self.cat, ["rq-local1"], "auto", self.online, self.login)
        self.assertEqual(plan["tasks"][0]["steps"], ["local", "qq"])
        path.unlink()  # 计划后本机副本消失：只对该项按计划回退 QQ
        calls = []

        def fake_qq(x):
            calls.append(x["id"])
            rel = vault.asset_rel(x)
            dest = config.vault() / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text("QQ 替身正文 delta", encoding="utf-8")
            body, status = extract.extract(dest, 60000)
            index.body_path(x["id"]).write_text(body, encoding="utf-8")
            x.update({"downloaded": True, "asset": rel, "summary": extract.summarize(body),
                      "extract_status": status, "body_chars": len(body), "size_bytes": dest.stat().st_size,
                      "size": qq.fmt_size(dest.stat().st_size)})
            x["note"] = vault.write_note(x, body)
            return ({"id": x["id"], "name": x["name"], "ok": True, "asset": rel, "note": x["note"]}, True, x)

        with mock.patch.object(qq, "online", return_value=True), mock.patch.object(download, "_process_one", side_effect=fake_qq):
            started = self.service.start_job(self.cat, plan["plan_id"], True, {"open_after": False}, self.online)
            done = self.service.wait(started["job"]["id"], 15)["job"]
        self.assertEqual(done["state"], "completed", done)
        self.assertEqual(calls, ["rq-local1"])
        res = done["results"][0]
        self.assertEqual(res["channel"], "qq")
        self.assertEqual([(a["channel"], a["ok"]) for a in res["attempts"]], [("local", False), ("qq", True)])
        self.assertFalse(catalog.by_id(self.cat, "rq-remote1")["downloaded"])

    def test_partial_failure_reports_reason_and_target_change_invalidates_plan(self):
        plan = self.service.create_plan(self.cat, ["rq-local1", "rq-remote1"], "auto", self.online, self.login)
        tasks = {t["id"]: t for t in plan["tasks"]}
        self.assertEqual(tasks["rq-local1"]["steps"], ["local", "qq"])
        self.assertEqual(tasks["rq-remote1"]["steps"], ["qq"])
        with mock.patch.object(qq, "online", return_value=False):
            started = self.service.start_job(self.cat, plan["plan_id"], True, {"open_after": False}, self.online)
            done = self.service.wait(started["job"]["id"], 15)["job"]
        self.assertEqual(done["state"], "partial", done)
        results = {r["id"]: r for r in done["results"]}
        self.assertTrue(results["rq-local1"]["ok"])
        self.assertEqual(results["rq-local1"]["channel"], "local")
        self.assertFalse(results["rq-remote1"]["ok"])
        self.assertIn("QQ 当前离线", results["rq-remote1"]["error"])
        plan2 = self.service.create_plan(self.cat, ["rq-remote1"], "auto", self.online, self.login)
        other = self.root / "other"
        other.mkdir()
        config.CFG["vault"] = str(other)
        try:
            blocked = self.service.start_job(self.cat, plan2["plan_id"], True, {}, self.online)
        finally:
            config.CFG["vault"] = str(self.vault)
        self.assertFalse(blocked["ok"])
        self.assertIn("目标库", blocked["error"])

    def test_cancel_stops_after_current_item(self):
        plan = self.service.create_plan(self.cat, ["rq-remote1", "rq-local1"], "qq", self.online, self.login)
        entered, release = threading.Event(), threading.Event()

        def slow_qq(x):
            entered.set()
            release.wait(5)
            rel = vault.asset_rel(x)
            dest = config.vault() / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text("取消测试", encoding="utf-8")
            x.update({"downloaded": True, "asset": rel, "size_bytes": dest.stat().st_size})
            return ({"id": x["id"], "name": x["name"], "ok": True}, True, x)

        with mock.patch.object(qq, "online", return_value=True), mock.patch.object(download, "_process_one", side_effect=slow_qq):
            started = self.service.start_job(self.cat, plan["plan_id"], True, {"open_after": False}, self.online)
            self.assertTrue(entered.wait(5))
            asked = self.service.cancel(started["job"]["id"])
            self.assertTrue(asked["ok"])
            release.set()
            done = self.service.wait(started["job"]["id"], 15)["job"]
        self.assertEqual(done["state"], "cancelled", done)
        self.assertEqual(len(done["results"]), 1)
        self.assertTrue(done["results"][0]["ok"])
        self.assertFalse(catalog.by_id(self.cat, "rq-local1")["downloaded"])
        self.assertEqual(done["progress"]["done"], 1)

    def test_invalid_qq_uuid_is_learned_as_unavailable_until_file_id_changes(self):
        plan = self.service.create_plan(self.cat, ["rq-remote1"], "qq", self.online, self.login)

        def broken_qq(x):
            return ({"id": x["id"], "name": x["name"], "ok": False,
                     "error": "RuntimeError: /get_group_file_url 失败：real fileUUID not found!"}, False, x)

        with mock.patch.object(qq, "online", return_value=True), mock.patch.object(download, "_process_one", side_effect=broken_qq):
            started = self.service.start_job(self.cat, plan["plan_id"], True, {"open_after": False}, self.online)
            done = self.service.wait(started["job"]["id"], 15)["job"]
        self.assertEqual(done["state"], "failed")
        self.assertEqual(done["results"][0]["code"], "qq_file_unavailable")
        self.assertIn("UUID 已失效", done["results"][0]["error"])
        x = catalog.by_id(self.cat, "rq-remote1")
        self.assertTrue(x["qq_unavailable"])
        inv = vault_import.inventory(self.cat, self.online, self.login)
        row = {i["id"]: i for i in inv["items"]}["rq-remote1"]
        self.assertFalse(row["qq_ready"])
        self.assertEqual(row["status"], "unavailable")
        self.assertEqual(row["reason_code"], "qq_file_unavailable")

        base = {"id": "rq-remote1", "source": "QQ群", "group": "测试群", "group_id": 1, "path": "/remote-only.txt",
                "name": "remote-only.txt", "folder": "", "ext": ".txt", "size_bytes": 16,
                "size": "16 B", "uploader": "", "uploaded_at": "", "file_id": "fid", "busid": 102}
        catalog.upsert_manifest(self.cat, [base], config.CFG)
        self.assertTrue(catalog.by_id(self.cat, "rq-remote1").get("qq_unavailable"))
        catalog.upsert_manifest(self.cat, [{**base, "file_id": "fresh-fid"}], config.CFG)
        self.assertFalse(catalog.by_id(self.cat, "rq-remote1").get("qq_unavailable"))

    def test_http_center_routes_and_explicit_confirmation(self):
        import server

        server.CAT = self.cat
        server.SOURCE_STATUS = dict(self.offline)
        server.IMPORT_SERVICE = self.service
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        base = "http://127.0.0.1:" + str(srv.server_address[1])

        def call(path, body=None):
            data = None if body is None else json.dumps(body).encode("utf-8")
            req = urllib.request.Request(base + path, data=data,
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    return resp.status, json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                try:
                    return e.code, json.loads(e.read().decode("utf-8"))
                finally:
                    e.close()

        try:
            with mock.patch.object(server.qqlogin, "status", return_value=self.login):
                status, inv = call("/api/vault/import/catalog")
                self.assertEqual(status, 200)
                self.assertEqual(inv["summary"]["total"], 4)
                self.assertFalse(inv["policy"]["implicit_selection"])
                self.assertFalse(inv["policy"]["auto_widen"])
                code, plan = call("/api/vault/import/plan", {"ids": ["rq-local1"], "channel": "auto"})
                self.assertEqual(code, 200)
                self.assertEqual([t["id"] for t in plan["tasks"]], ["rq-local1"])
                code, bad = call("/api/vault/import/start", {"plan_id": plan["plan_id"], "confirm": False})
                self.assertEqual(code, 400)
                self.assertFalse(bad["ok"])
                code, started = call("/api/vault/import/start", {"plan_id": plan["plan_id"], "confirm": True,
                                                                    "options": {"open_after": False}})
                self.assertEqual(code, 200, started)
                job_id = started["job"]["id"]
                for _ in range(100):
                    code, got = call("/api/vault/import/job?id=" + job_id)
                    if got.get("job", {}).get("state") == "completed":
                        break
                    time.sleep(0.03)
                self.assertEqual(got["job"]["state"], "completed", got)
                _, jobs = call("/api/vault/import/jobs?limit=5")
                self.assertEqual(jobs["jobs"][0]["id"], job_id)
                code, legacy = call("/api/vault/import", {"confirm": True, "ids": []})
                self.assertEqual(code, 200)
                self.assertFalse(legacy["ok"])
                self.assertIn("显式勾选", legacy["error"])
            page = urllib.request.urlopen(base + "/", timeout=5).read().decode("utf-8")
            script = urllib.request.urlopen(base + "/import-center.js", timeout=5).read().decode("utf-8")
            self.assertIn('/import-center.js', page)
            self.assertIn('导入中心', script)
            self.assertIn('/api/vault/import/plan', script)
        finally:
            srv.shutdown()
            srv.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
