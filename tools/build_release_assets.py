"""生成 Release 可下载资产（可复现、闭环自校验）。

产出（全部写入 `dist/`，该目录已 gitignore）：
    resource-manager-installer.bat   一键自解压安装器（稳定文件名，直链永远指向最新版）
    resource-manager-full.zip        仓库全部内容（源码 + 文档 + 安装器 + 教程）
    SHA256SUMS.txt                   上面两个文件的 SHA256

zip 内额外注入两个便于小白的文件：
    START_HERE.txt   解压后第一眼看到的说明（指向 start.bat 与 docs/INSTALL.md）
    VERSION.txt      版本与内容说明

用法：
    python tools/build_release_assets.py                  # 版本自动从 CHANGELOG 取
    python tools/build_release_assets.py --version v2.9.0
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_installer  # noqa: E402  (复用同一套收集规则，避免两份清单漂移)

DIST = ROOT / "dist"
INSTALLER = ROOT / "resource-manager-installer.bat"
INSTALLER_NAME = "resource-manager-installer.bat"
ZIP_NAME = "resource-manager-full.zip"
SUMS_NAME = "SHA256SUMS.txt"

REQUIRED_IN_ZIP = (
    "server.py", "config.json", "README.md", "LICENSE", "start.bat", "install.bat",
    "docs/INSTALL.md", "docs/FEATURES.md", "docs/CHANGELOG.md", "docs/DEVLOG.md",
    "docs/IMPORT_CENTER.md", "docs/VAULT_FORMAT_PLAN.md", "docs/QUALITY_AUDIT.md",
    "tools/smoke_test.py", "tools/verify_release.py", "tools/test_v3.py", "tools/test_vault_import.py",
    "tools/test_vault_format.py", "tools/train_vault_style.py", "tools/test_web_contracts.py",
    "tools/setup_napcat.py", "tools/setup_napcat.bat", "tools/reclassify.py",
    "web/index.html", "web/app.js", "web/import-center.js", "web/login.html", "web/setup.html",
    "lib/index.py", "lib/napcat_setup.py", "lib/classify.py", "lib/document_classifier.py",
    "lib/login_session.py",
    "lib/catalog.py", "models/document_classifier_v1.json.gz", "models/vault_style_v1.json",
    "lib/vault.py", "lib/vault_import.py", "lib/document_view.py", "lib/localimport.py", "lib/ai.py", "lib/vocab.py", "lib/download.py",
    "lib/qqlogin.py", "lib/napcat_launch.py", "lib/qq.py",
    "training/vault_style/v1/exemplars.json",
    "START_HERE.txt", "VERSION.txt", INSTALLER_NAME,
)

START_HERE = """资源管理 · 从这里开始（START HERE）
======================================

你已经拿到了本项目的【完整内容】：全部源码 + 全部文档 + 一键安装器 + 教程。

【现在只做两件事】

  1) 确认这个文件夹里能同时看到：
       server.py / start.bat / install.bat / tools\\ / docs\\
     （如果看不到，说明你是在压缩包预览里打开的，请先右键 zip → 全部提取）

  2) 双击 start.bat
       会自动启动本地服务，并打开浏览器到 http://127.0.0.1:8787
       第一次使用：install.bat 会自动检测并修好 NapCat 配置；点顶部「QQ 登录」
       在页面上直接扫码（不用打开任何 NapCat 控制台）。
       若「手机已同意、电脑还显示没登录」：多半是这个 QQ 已在电脑 QQ 客户端登录，
       NapCat 不能重复登录 —— 点顶栏「换 QQ 扫码」用另一个 QQ 扫新码，
       或退出电脑 QQ 后点「一键恢复登录」；「刷新网页」可随时重来。
       再用顶栏「群聊」或左栏「＋ 读取 / 添加群聊…」→「读取我的 QQ 群」：
       列出的是**当前 QQ 加入的全部群**（不是预设的几个），可搜索、全选、手动补群号、
       批量框选保存，保存后自动刷新分类树；不用手改任何配置文件。没登录也能框选缓存群。

  3) 主页「Obsidian 知识库」卡片就是完整链路：
       ① 左侧「分类整理」按学科 / 类型 / 来源逐级下钻（计数严格一致、无空分类）
       ② 点「导入到 Obsidian」打开宽版导入中心：顶部实时同步 QQ/OneBot、真实入库、
          本机副本、QQ 可下载与缺资产数量；默认零选择，按需搜索/筛选并逐项勾选
       ③ 可选已有库或新建库、选择智能/仅本机/仅 QQ 通道；只读计划逐项核对数量、
          来源、跳过与阻止原因，必须显式确认才会创建后台任务
       ④ 任务页显示当前文件、进度、实际通道、回退与失败原因；可取消、重试失败项
       ⑤ 完成后每份资料在左侧「资料库/学科/类型」成为独立 Markdown，直接点开；
          PDF/图片原生嵌入，Word/PPT/Excel 清洗成结构文本，旧格式给明确附件入口
       新库默认在 桌面\\QQ群资料知识库，是**独立新库**，会自动登记进 Obsidian 库列表，
       不覆盖你原有的任何笔记库。
       也可在导入弹窗 /「挑选 / 新建库」里选本机已有库（保留其原有设置，只追加插件）。
       库内 AI 可检索全部资料并「读取全文」；扫描件 / 压缩包 / 旧版 .doc 无正文会如实说明；
       AI 问答对任意学科都自动召回，不只擅长四六级。
       QQ 离线时导入中心会标出白名单目录中的“本机副本”；只处理你明确选择的条目，
       不再自动取前 30 条，也不会导入未勾选文件或偷偷替换来源。

【只想一键装好？】
  本压缩包里的 resource-manager-installer.bat 也可以直接双击，
  它会自动把程序解压到 C:\\Users\\你的用户名\\resource-manager 并启动。

【完整图文教程】
  docs\\INSTALL.md（零基础，从下载到 Obsidian 的完整闭环）
  在线版：https://github.com/ericzou090124/ericzou-01/blob/main/docs/INSTALL.md

【要注意】
  - 需要 Python 3.10+，安装时务必勾选 Add python.exe to PATH。
  - 服务只监听 127.0.0.1，资料全部留在本机，不会上传。
  - 停止服务：双击 tools\\stop.bat，或关闭名为 python 的服务窗口。
  - Windows 以外的系统：运行 bash install.sh 或 python3 server.py。

版本：{version}
许可：MIT（见 LICENSE）
"""

VERSION_TXT = """Resource Manager {version}

本版重点：网页真实性审计、设置回填/当前输入测试、真实 Obsidian 跳转、状态一致性、手机适配与真实导入压测。
导入中心、独立笔记、原生格式与可扩展分类目录保持：每份资料在左侧
资料库/学科/类型 下是可直接打开的独立 Markdown；PDF/图片原生嵌入，DOCX/PPTX/XLSX
清洗为章节/页/工作表，代码使用安全代码块，旧格式给明确附件入口。YAML 与文件名安全转义，
清除点引导线、dot-only 行、控制字符、内部 XML 路径与 HTML 注释占位符。
七类脱敏示范学习成版本化版式画像并逐篇校验；每学科一页精简导航，旧库只读保留。
QQ real fileUUID not found 会记住不可用，新 file_id 到来才恢复。
真实后台任务在本机通道 60/60 成功，目标库累计 75 资产/75 独立笔记通过版式门禁。

本压缩包包含仓库全部内容：
  - 程序：server.py / lib/ / web/ / obsidian_plugin/
  - 版式：lib/document_view.py / models/vault_style_v1.json / training/vault_style/
  - 启动：start.bat / install.bat / install.sh / 一键登录.bat
  - 安装器：resource-manager-installer.bat（自解压，直接双击）
  - 文档：README.md / docs/（INSTALL.md 为零基础完整教程）/ CHANGELOG / DEVLOG
  - 工具：tools/（网页契约、版式、导入、自测、Release 同步、发布包构建）

不包含：.git/、state/（你的本地资料与密钥）、__pycache__/、dist/
这些目录永远不会被打包，你的数据不会被分发。

在线教程：https://github.com/ericzou090124/ericzou-01/blob/main/docs/INSTALL.md
"""


def detect_version() -> str:
    text = (ROOT / "docs" / "CHANGELOG.md").read_text(encoding="utf-8")
    m = re.search(r"^## \[(v[\d.]+)\]", text, re.M)
    if not m:
        raise RuntimeError("CHANGELOG.md 中找不到版本标题")
    return m.group(1)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_zip(path: Path) -> None:
    """构建完立即自校验，避免把坏包传到 Release。"""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        missing = [n for n in REQUIRED_IN_ZIP if n not in names]
        bad = z.testzip()
    if missing or bad:
        raise RuntimeError(f"发布包自检失败：缺失={missing} CRC异常={bad}")
    print(f"  [verify] zip 内容自检通过（{len(names)} 个文件，关键文件齐全，CRC 正常）")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", help="版本号，默认从 CHANGELOG.md 顶部解析")
    a = ap.parse_args()
    version = a.version or detect_version()

    DIST.mkdir(exist_ok=True)
    print(f"构建 Release 资产：{version}")

    # 1) 重新生成根目录安装器（包含本轮新增的教程/文档/License）
    print("[1/4] 重建自解压安装器 …")
    build_installer.main()
    shutil.copyfile(INSTALLER, DIST / INSTALLER_NAME)

    # 2) 组装完整 zip（复用 build_installer 的排除规则，杜绝把 state/ 打进去）
    print("[2/4] 组装完整内容包 …")
    files = build_installer.collect()
    zpath = DIST / ZIP_NAME
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in files:
            rel = str(p.relative_to(ROOT)).replace("\\", "/")
            # 与自解压安装器共用同一份净化规则，两个发行物的 config.json 必须一致
            z.writestr(rel, build_installer.package_bytes(p))
        z.write(INSTALLER, INSTALLER_NAME)
        z.writestr("START_HERE.txt", START_HERE.format(version=version).encode("utf-8"))
        z.writestr("VERSION.txt", VERSION_TXT.format(version=version).encode("utf-8"))
    verify_zip(zpath)

    # 3) 校验和
    print("[3/4] 生成 SHA256SUMS.txt …")
    lines = [f"{sha256(DIST / n)}  {n}" for n in (INSTALLER_NAME, ZIP_NAME)]
    (DIST / SUMS_NAME).write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 4) 输出清单
    print("[4/4] 产出：")
    for n in (INSTALLER_NAME, ZIP_NAME, SUMS_NAME):
        p = DIST / n
        print(f"  {n:42s} {p.stat().st_size:>9,d} B")
    print(f"\n下一步：python tools/sync_github_releases.py --apply --assets-dir dist")
    return 0


if __name__ == "__main__":
    sys.exit(main())
