"""v5 Obsidian 格式、独立笔记与分类目录隔离测试（全部临时目录）。"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib import catalog, config, document_view as dv, vault


def item(iid: str, name: str, sub: str = "测试学科", kind: str = "课件资源") -> dict:
    return {
        "id": iid, "name": name, "ext": Path(name).suffix.lower(), "size_bytes": 128,
        "size": "128 B", "source": "QQ群", "group": "脱显示例群", "group_id": 1,
        "domain": "测试领域", "subject": sub, "kind": kind, "tags": ["测试", "高等数学"],
        "uploaded_at": "2026-01-01", "uploader": "tester", "path": "/" + name,
        "file_id": "synthetic", "downloaded": True, "asset": "", "note": "",
    }


def make_docx(path: Path) -> None:
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>第一章 函数与极限</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>目录项........ 12</w:t></w:r></w:p>'
        '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/></w:numPr></w:pPr><w:r><w:t>第一条要点</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>普通正文，保留标点。..........</w:t></w:r></w:p>'
        '</w:body></w:document>'
    )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


def make_pptx(path: Path) -> None:
    ns = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("ppt/slides/slide1.xml", f'<a:p {ns}><a:r><a:t>第一页标题</a:t></a:r></a:p>')
        z.writestr("ppt/slides/slide2.xml", f'<a:p {ns}><a:r><a:t>第二页 • 要点</a:t></a:r></a:p>')


def make_xlsx(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/sharedStrings.xml",
                   '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   '<si><t>科目</t></si><si><t>成绩</t></si></sst>')
        z.writestr("xl/worksheets/sheet1.xml",
                   '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                   '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
                   '<row r="2"><c r="A2" t="inlineStr"><is><t>高数</t></is></c><c r="B2"><v>98</v></c></row>'
                   '</sheetData></worksheet>')


class VaultFormatTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="rm-vault-format-")
        self.root = Path(self.tmp.name)
        self.vault = self.root / "vault"
        self.orig = (copy.deepcopy(config.CFG), config.STATE, config.ROOT, config.CONFIG_PATH)
        config.CFG["vault"] = str(self.vault)
        config.CFG["vault_name"] = self.vault.name
        config.CFG["allowed_ext"] = [".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".doc", ".ppt", ".zip", ".md"]
        config.STATE = self.root / "state"
        config.STATE.mkdir()
        self.vault.mkdir()
        self.reg_patch = mock.patch.object(vault, "register_vault", return_value={"ok": True})
        self.reg_patch.start()
        self.cat = {"version": 3, "updated_at": "", "items": [
            item("rq-pdf001", "高等数学讲义.pdf"),
            item("rq-docx01", "课程说明.docx"),
            item("rq-pptx01", "演示课件.pptx"),
            item("rq-xlsx01", "成绩表.xlsx"),
            item("rq-txt001", "示例代码.txt", kind="实验资料"),
            item("rq-old001", "旧版文档.doc", kind="其他资料"),
            item("rq-spec01", 'CON: 引号"与\\\\反斜杠 #标题.pdf', kind="其他资料"),
        ]}
        for x in self.cat["items"]:
            rel = vault.asset_rel(x)
            p = self.vault / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            ext = Path(x["name"]).suffix.lower()
            if ext == ".docx":
                make_docx(p)
            elif ext == ".pptx":
                make_pptx(p)
            elif ext == ".xlsx":
                make_xlsx(p)
            elif ext == ".txt":
                p.write_text("print('ok')\n" + chr(96) * 4 + "inside\n\x0c", encoding="utf-8")
            else:
                p.write_bytes((b"%PDF-1.4\nsynthetic\n" if ext == ".pdf" else b"synthetic legacy bytes") + bytes([0]))
            x["asset"] = rel

    def tearDown(self):
        self.reg_patch.stop()
        config.CFG.clear()
        config.CFG.update(self.orig[0])
        config.STATE, config.ROOT, config.CONFIG_PATH = self.orig[1:]
        self.tmp.cleanup()

    def test_init_creates_clean_left_tree_and_guides(self):
        gen = vault.init()
        self.assertTrue((self.vault / "资料库").is_dir())
        self.assertTrue((self.vault / "_附件").is_dir())
        self.assertTrue((self.vault / "00-导航").is_dir())
        self.assertFalse((self.vault / "大纲").exists())
        self.assertIn("资料库/", gen)
        guide = (self.vault / "00-使用说明.md").read_text(encoding="utf-8")
        self.assertIn("rm_generated: true", guide)
        self.assertNotIn("<!--", guide)

    def test_each_import_is_independent_clean_note_in_classified_folder(self):
        vault.init()
        for x in self.cat["items"]:
            raw_dirty = ("目录........ 1\n" + "·\n" * 8 + "\x0c[word/document.xml]\n" + "x" * 5000)
            x["note"] = vault.write_note(x, raw_dirty)
            p = self.vault / x["note"]
            self.assertTrue(p.is_file())
            self.assertTrue(x["note"].startswith("资料库/测试学科/"))
            text = p.read_text(encoding="utf-8")
            result = dv.validate_generated_note(text, x)
            self.assertTrue(result["ok"], (x["name"], result, text[:1200]))
            fm, body = dv.find_frontmatter(text)
            fields = {}
            for line in fm.splitlines():
                if ": " in line and not line.startswith(" "):
                    k, raw = line.split(": ", 1)
                    if raw.startswith('"'):
                        fields[k] = json.loads(raw)
            self.assertEqual(fields["title"], x["name"])
            self.assertEqual(fields["resource_id"], x["id"])
            self.assertEqual(fields["attachment"], x["asset"])
            if Path(x["name"]).suffix.lower() == ".pdf":
                self.assertIn("![[", body)
                self.assertIn(x["asset"], body)
                self.assertNotIn("目录........", body)
                self.assertNotIn("\x0c", body)
            if Path(x["name"]).suffix.lower() == ".docx":
                self.assertIn("## 第一章 函数与极限", body)
                self.assertNotIn("[word/", body)
                self.assertNotIn("........", body)
                self.assertIn("- 第一条要点", body)
            if Path(x["name"]).suffix.lower() == ".pptx":
                self.assertIn("## 第 1 页", body)
                self.assertIn("## 第 2 页", body)
                self.assertNotIn("[ppt/", body)
            if Path(x["name"]).suffix.lower() == ".xlsx":
                self.assertIn("## 工作表 1", body)
                self.assertIn("A1：科目", body)
                self.assertIn("B2：98", body)
            if Path(x["name"]).suffix.lower() == ".doc":
                self.assertIn("原文件已完整保存", body)
                self.assertIn("打开原始文件", body)

    def test_navigation_is_compact_direct_and_idempotent(self):
        vault.init()
        for x in self.cat["items"]:
            x["note"] = vault.write_note(x, "")
        one = vault.build_outlines(self.cat)
        self.assertEqual(one["pages"], 1)
        self.assertEqual(one["notes"], len(self.cat["items"]))
        self.assertTrue((self.vault / "00-资源总览.md").is_file())
        self.assertTrue((self.vault / "00-多级大纲.md").is_file())
        nav = (self.vault / "00-导航/测试学科.md").read_text(encoding="utf-8")
        for x in self.cat["items"]:
            self.assertIn(Path(x["note"]).stem, nav)
        self.assertNotIn("大纲/", str(one.get("overview")))
        hashes = {str(x["note"]): hashlib.sha256((self.vault / x["note"]).read_bytes()).hexdigest()
                  for x in self.cat["items"]}
        hashes["nav"] = hashlib.sha256((self.vault / "00-导航/测试学科.md").read_bytes()).hexdigest()
        vault.refresh_notes(self.cat)
        vault.build_outlines(self.cat)
        for rel, old in hashes.items():
            p = self.vault / ("00-导航/测试学科.md" if rel == "nav" else rel)
            new = hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertEqual(new, old, rel)

    def test_cleanup_only_removes_old_generated_files_and_missing_has_no_fake_note(self):
        vault.init()
        old = self.vault / "大纲/旧学科.md"
        old.parent.mkdir(parents=True)
        old.write_text(vault.NOTE_MARK + "\n# old\n", encoding="utf-8")
        user = self.vault / "笔记/我的手工笔记.md"
        user.parent.mkdir(parents=True)
        user.write_text("# 手工内容\n", encoding="utf-8")
        x = self.cat["items"][0]
        x["note"] = vault.write_note(x, "")
        missing = item("rq-miss99", "不存在.pdf")
        missing["note"] = vault.note_rel(missing)
        self.cat["items"].append(missing)
        built = vault.build_outlines(self.cat)
        self.assertGreaterEqual(built["legacy_removed"], 1)
        self.assertFalse(old.exists())
        self.assertTrue(user.exists())
        n = vault.refresh_notes(self.cat)
        self.assertEqual(n, len(self.cat["items"]) - 1)
        self.assertFalse((self.vault / missing["note"]).exists())

    def test_new_target_migration_copies_real_assets_only_and_keeps_old_vault(self):
        old = self.root / "old-vault"
        old.mkdir()
        cat = {"version": 3, "updated_at": "", "items": []}
        for i, base in enumerate(self.cat["items"][:3]):
            x = copy.deepcopy(base)
            legacy = f"资源/旧布局/{x['id']}{Path(x['name']).suffix.lower()}"
            p = old / legacy
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(f"legacy-asset-{i}".encode())
            x.update({"downloaded": True, "asset": legacy, "note": f"笔记/旧/{x['id']}.md"})
            cat["items"].append(x)
        stale = item("rq-stale9", "历史缺失.pdf")
        stale.update({"downloaded": True, "asset": "资源/不存在.pdf", "note": "笔记/缺失.md"})
        cat["items"].append(stale)
        catalog.save(cat)
        cfg_path = self.root / "config-test.json"
        config.CONFIG_PATH = cfg_path
        config.CFG["vault"] = str(old)
        config.CFG["vault_name"] = old.name
        real_home = Path.home()
        with mock.patch.object(vault.Path, "home", return_value=self.root):
            result = vault.set_vault({"kind": "new", "name": "全新知识库", "base": str(self.root)})
        self.assertTrue(result["ok"], result)
        new = self.root / "全新知识库"
        self.assertEqual(result["migrated"], 3)
        self.assertEqual(result["missing_reset"], 1)
        self.assertEqual(result["vault"]["layout_version"], 2)
        self.assertTrue(result["vault"]["downloaded"] == 3)
        self.assertTrue((old / "资源/旧布局").is_dir())
        loaded = catalog.load()
        by = {x["id"]: x for x in loaded["items"]}
        self.assertFalse(by["rq-stale9"]["downloaded"])
        for i, base in enumerate(self.cat["items"][:3]):
            x = by[base["id"]]
            self.assertTrue(x["asset"].startswith("_附件/测试学科/"))
            self.assertTrue(x["note"].startswith("资料库/测试学科/"))
            self.assertEqual((new / x["asset"]).read_bytes(), f"legacy-asset-{i}".encode())
            text = (new / x["note"]).read_text(encoding="utf-8")
            self.assertTrue(dv.validate_generated_note(text, x)["ok"])
        self.assertTrue((new / "00-资源总览.md").is_file())
        self.assertEqual(len(list((new / "00-导航").glob("*.md"))), 1)
        self.assertFalse((new / "大纲").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
