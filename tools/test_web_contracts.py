"""网页设置/API 契约回归：保存回填、未保存 Key 测试、不回显秘密。"""
from __future__ import annotations
import copy, json, sys, tempfile, threading, unittest, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from lib import config, llm

class WebContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="rm-web-contract-")
        self.orig=(copy.deepcopy(config.CFG),config.STATE,config.ROOT,config.CONFIG_PATH)
        config.CFG.clear(); config.CFG.update({"provider":"local","local":{"base_url":"http://127.0.0.1:8080/v1","model":"local-m","api_key":"local","disable_thinking":True},"timeout":60})
        config.STATE=Path(self.tmp.name)/"state"; config.STATE.mkdir()
        config.CONFIG_PATH=Path(self.tmp.name)/"config.json"
    def tearDown(self):
        config.CFG.clear(); config.CFG.update(self.orig[0]); config.STATE,config.ROOT,config.CONFIG_PATH=self.orig[1:]; self.tmp.cleanup()
    def test_external_settings_roundtrip_and_secret_not_public(self):
        config.save_settings({"provider":"openai_compatible","base_url":"https://example.invalid/v1","model":"ext-model","api_key":"top-secret-test"})
        pub=config.public_settings()
        self.assertEqual(pub["provider"],"openai_compatible")
        self.assertEqual(pub["external_base_url"],"https://example.invalid/v1")
        self.assertEqual(pub["external_model"],"ext-model")
        self.assertTrue(pub["has_api_key"])
        self.assertNotIn("top-secret-test",json.dumps(pub))
        saved=config.settings()
        self.assertEqual(saved["base_url"],"https://example.invalid/v1")
        self.assertEqual(saved["model"],"ext-model")
        self.assertEqual(config.read_json(config.state("secrets.json"),{}).get("api_key"),"top-secret-test")
    def test_connection_test_uses_current_unsaved_key_model_and_url(self):
        seen={}
        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                seen["path"]=self.path; seen["auth"]=self.headers.get("Authorization")
                raw=json.dumps({"data":[{"id":"fresh-model"}]}).encode()
                self.send_response(200); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw)
            def log_message(self,*a): pass
        srv=ThreadingHTTPServer(("127.0.0.1",0),H); t=threading.Thread(target=srv.serve_forever,daemon=True); t.start()
        try:
            url=f"http://127.0.0.1:{srv.server_address[1]}/v1"
            r=llm.test({"provider":"openai_compatible","base_url":url,"model":"fresh-model","api_key":"unsaved-key","timeout":6})
        finally:
            srv.shutdown(); srv.server_close(); t.join(timeout=3)
        self.assertTrue(r["ok"],r); self.assertEqual(seen["path"],"/v1/models"); self.assertEqual(seen["auth"],"Bearer unsaved-key"); self.assertEqual(r["model"],"fresh-model")
    def test_settings_test_http_route_uses_body_without_saving(self):
        import server
        captured={}
        def fake(candidate):
            captured.update(candidate); return {"ok":True,"message":"mock-reached"}
        with mock.patch.object(server.llm,"test",side_effect=fake):
            srv=ThreadingHTTPServer(("127.0.0.1",0),server.Handler); t=threading.Thread(target=srv.serve_forever,daemon=True); t.start()
            try:
                url=f"http://127.0.0.1:{srv.server_address[1]}/api/settings/test"
                body={"provider":"openai_compatible","base_url":"https://unsaved.invalid/v1","model":"candidate-model","api_key":"candidate-key","local_base_url":"http://127.0.0.1:9999/v1","local_model":"candidate-local","disable_thinking":False}
                req=urllib.request.Request(url,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
                out=json.load(urllib.request.urlopen(req,timeout=10))
            finally:
                srv.shutdown(); srv.server_close(); t.join(timeout=3)
        self.assertTrue(out["ok"])
        self.assertEqual(captured["base_url"],"https://unsaved.invalid/v1"); self.assertEqual(captured["model"],"candidate-model"); self.assertEqual(captured["api_key"],"candidate-key")
        self.assertEqual(captured["local"]["base_url"],"http://127.0.0.1:9999/v1"); self.assertEqual(captured["local"]["model"],"candidate-local"); self.assertFalse(captured["local"]["disable_thinking"])
        self.assertFalse((config.STATE/"settings.json").exists())

if __name__=="__main__": unittest.main(verbosity=2)
