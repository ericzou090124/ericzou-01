# Resource Manager

**把 QQ 群里散落的课程资料、合同单据与工作文件，整理成一个可检索、可问答的本地 Obsidian 知识库**

`QQ 群文件采集` · `单值自动分类` · `SQLite FTS5 全文检索` · `AI 防臆造问答` · `下载到 Obsidian` · `零第三方硬依赖`

[![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Deps](https://img.shields.io/badge/Deps-Zero_hard_dependency-00ADD8?style=flat-square)](requirements.txt)
[![Search](https://img.shields.io/badge/Search-SQLite_FTS5-003B57?style=flat-square&logo=sqlite&logoColor=white)](lib/index.py)
[![Vault](https://img.shields.io/badge/Vault-Obsidian-7C3AED?style=flat-square&logo=obsidian&logoColor=white)](lib/vault.py)
[![Privacy](https://img.shields.io/badge/Privacy-Local_only-2E8B57?style=flat-square)](#-安全与隐私)
[![Version](https://img.shields.io/badge/Version-v3.8.0-EA4AAA?style=flat-square)](docs/CHANGELOG.md)
[![License](https://img.shields.io/badge/License-MIT-2E8B57?style=flat-square)](LICENSE)

---

> [!TIP]
> **🚀 第一次来？3 分钟跑起来，完全不用命令行**
>
> ① [⬇️ 下载一键安装器（Windows，双击即用）](https://github.com/ericzou090124/ericzou-01/releases/latest/download/resource-manager-installer.bat) → ② **下载完直接双击它** → ③ 浏览器自动打开 `http://127.0.0.1:8787`：顶栏「群聊」读取并框选本 QQ 的全部群，左侧「分类整理」，主页「Obsidian 知识库」卡片一键批量导入（可选已有库 / 新建库）→ **自动打开 Obsidian 并显示导入报告**，右侧「AI 问答」直接提问，完成。
>
> 想把仓库全部内容拿下来：[📦 完整内容包 ZIP](https://github.com/ericzou090124/ericzou-01/releases/latest/download/resource-manager-full.zip) · [全部 Releases](https://github.com/ericzou090124/ericzou-01/releases) · **[📖 零基础图文教程（下载 → 安装 → 配置 → 下载资料 → AI 问答 → Obsidian 完整闭环）](docs/INSTALL.md)**

> [!IMPORTANT]
> **这是一个纯本地、只读、授权范围受限的个人资料整理工具。**
> - 服务**只监听 `127.0.0.1`**，不对外暴露；所有资料、索引、密钥都留在本机。
> - 对 QQ 云端**只读**，不修改群内任何内容，**绝不读取加密聊天数据库**。
> - 下载必须经过界面**显式确认**；未下载条目只有文件名与元数据，AI 不会推测其内容。

---

## 项目简介

课程资料散落在十几个 QQ 群的层级目录里：找一份「复变函数期末真题」要翻遍群文件，下下来又散在桌面各处，更没法按科目检索或针对内容提问。

**Resource Manager** 用一条完整闭环解决这件事：

> **来源盘点 → 自动分类 → 逐级下钻 → 确认下载 → 正文入库 → 全文索引 → Obsidian 大纲 → AI 检索问答**

- **零第三方硬依赖**：核心链路全部 Python 标准库（`http.server` + `sqlite3` FTS5 + `urllib`），克隆后**不用 `pip install` 就能跑**。
- **未下载也能检索**：所有条目先进目录与索引，AI 可以基于「可见的元数据」回答「有哪些 / 多少 / 哪些还没下载」，但明确标注「仅元数据，无正文摘要」，绝不把文件名当内容。
- **本地模型或外部 API 都行**：默认指向本机推理服务（Bonsai2，自动 `disable_thinking`），也可切任意 OpenAI 兼容接口；模型挂了自动降级为纯本地检索，不编造答案。
- **Obsidian 独立新库**：自动生成独立 Obsidian 库（带多级大纲 MOC 与 AI 侧边栏插件），**不碰你原有的任何笔记库**。

实测数据：3 个 QQ 群、1642 条原始清单去重后 **1626 条 / 约 12.73 GB**，覆盖 29 个学科、13 种资源类型、59 个多归属主题标签。分类升级后**条目一条不少**（`catalog.verify_integrity()` 门禁）。v3.5.0 实测把 53 份真实文件完整导入 Obsidian 库，并可在线读取本 QQ 的 **28 个群**自由框选；**v3.6.0 在全新独立库 `QQ群资料新库` 中实测 55 份真实文件 / 55 篇含全文笔记 / 294 页大纲 / 165 处 🆕 / 导入报告自动打开**，离线批量导入 30/30 成功。

---

## 核心能力

| 能力 | 说明 |
| --- | --- |
| 📥 **QQ 群文件只读盘点** | 通过本机 NapCat（OneBot 11）`get_group_root_files` + `get_group_files_by_folder` **递归遍历全部目录**，只取元数据；接口掉线自动收紧为「离线快照」并锁定下载，恢复在线需用户显式点「刷新来源」 |
| 🧠 **单值混合分类（模型 + 规则）** | 每个文件在「**学科 / 类型 / 来源**」三个维度上**各只有一个值**，计数严格一致。文件类型由字符 n-gram 模型保守确认，证据不足时使用收紧后的短语规则；领域预测暂只建议不覆盖。模型、800 条合成种子、真实难例和独立验收结果见 [训练与验收](docs/CLASSIFIER_TRAINING.md) |
| 🏷️ **多归属主题标签（仅用于搜索召回）** | 同一文件可带多个主题标签，用于搜索召回扩展；但**不进入分类树**，所以不会重复计数 |
| 🔎 **别名召回，不再漏项** | 搜索词按 `classification.aliases` 与相关主题语义展开：实测搜「高等代数」从旧版 **1 条 → 124 条**；`verify_integrity()` 保证条目数 / id / 标签 / 学科 / 类型不缺失 |
| 🔑 **QQ 登录本页闭环** | 二维码在资源管理器自己的页面直出、过期自动换新，「刷新二维码」会自动拉起未运行的 NapCat；**不需要打开任何 NapCat 控制台**，登录成功自动恢复在线来源 |
| 🛠️ **install 真的管 NapCat** | `install.bat` 内置 NapCat 安装自检：检测运行时 / 启动脚本 / WebUI / OneBot 配置，自动修复 `webui.json` 的 `host=::`（本机 127.0.0.1 拒绝连接的根因）并生成可回滚备份与 `state/napcat_setup.json` 报告；也可单独跑 `tools/setup_napcat.bat` |
| 💾 **下载到 Obsidian 分类知识库** | 勾选文件 → 显式二次确认 → 自动下载、分类入库、生成摘要与多级大纲，并写入 Obsidian 知识库 |
| 💬 **AI 问答（防臆造）** | 基于 FTS5 全文检索 + 本地/外部 LLM 作答，回答下方给出可点击的源文件索引；查不到如实说明，绝不编造 |
| 🧭 **AI 搜索智能（v3.4.0）** | 维度感知范围映射 + 口语别名扩展（「四六级真题」→ CET / CET4 / CET6 / 题+解）+ 分级降级 + 具体编号精准召回。实测 `CET6真题有哪些` 只返回 7 份 CET6，不会再出现「明明有却说没有」 |
| 🗂️ **Obsidian 完整链路（v3.4.0）** | 主页醒目展示「分类整理 → 一键批量导入 → 自动分类入库 → Obsidian 打开 + AI 检索」，一屏看完、一按钮跑完；新库独立、自动分类、自动生成笔记与大纲 |
| 📴 **离线导入兜底（v3.4.0）** | QQNT 群文件内核异常、在线直链拿不到时，自动从本机已另存的 QQ 群文件导入；只认白名单目录 + 文件名精确匹配 + 显式确认，链路不中断 |
| 🌐 **AI 搜索泛化（v3.5.0）** | `lib/vocab.py` 从真实文件名/分类里自动学词（最长匹配切词、共现别名、简称跳字、错字近似），**不硬编码任何学科词表**；专业术语「罗尔/马原/线代」都能大量召回，四六级仍精准 |
| ✅ **群聊全量框选（v3.5.0）** | 在线读取本 QQ 加入的**全部群**（实测 28 个），离线也能从缓存目录列出真实群号；弹窗可搜索、全选/全不选、批量保存，保存后自动刷新分类树 |
| 🚀 **导入后立刻见效（v3.5.0）** | 导入完成自动用 `obsidian://open` 打开本库并定位「本次导入报告」；新文件在原有分类大纲里带 🆕 标记，可挑选已有库 / 新建库并自动迁移已导入资料 |
| 📖 **库内 AI 读取全文（v3.5.0）** | `scope=all` 覆盖全部 1626 份目录，已导入的可一键「读取全文」；全部笔记写入完整正文，Obsidian 全局搜索也能搜到内容；插件升级 v1.2.0 |
| 🔁 **登录恢复与换 QQ 扫码（v3.6.0）** | 识别「电脑 QQ 已占用该账号、NapCat 无法重复登录」的假失败：不再展示必然扫不进去的废码，给出「一键恢复登录」或「退出登录 / 换 QQ 扫码」；主页与登录页都有「刷新网页」「换 QQ 扫码」按钮，登录轮询 1.5s |
| 📴 **离线导入不再空转（v3.6.0）** | 修复「报错且 0 份导入」：当前筛选前 30 条与本机已另存文件没有交集时，自动从本机可导入清单取满一批（仍守白名单、精确匹配、显式确认、单批上限）。实测 30/30 成功 |
| 🆕 **独立新库自动登记（v3.6.0）** | 新建 `~/Desktop/QQ群资料新库` 并自动写进 `%APPDATA%\obsidian\obsidian.json`（只追加自己那一条，不删其它库）；`obsidian://open` 不再误开旧库，导入后立刻打开报告 |
| 👥 **当前 QQ 内任意切换 / 添加群聊（v3.6.0）** | 左栏下拉「＋ 读取 / 添加群聊…」直达弹窗，新人也能「读取我的 QQ 群 → 搜索 → 全选 / 手动补群号 → 保存」，保存后自动刷新来源与分类树；不再只盯着预设的 3 个群 |

---

## 完整链路：分类整理 → Obsidian → AI 检索

v3.5.0 把这条线做成「导入完立刻在 Obsidian 里看见结果」的闭环（主页「Obsidian 知识库」卡片）：

```
① 分类整理          ② 一键批量导入        ③ 自动分类入库              ④ 自动打开 Obsidian + AI 检索
学科/类型/来源  →    可选已有库 / 新建库   →  资源/来源/群聊/领域/学科/类型/  →  obsidian://open 定位「本次导入报告」
计数严格一致        显式确认，单批上限      笔记(含全文) + 大纲 🆕 标记         库内 AI 读全部资料与完整正文
```

- **库可挑**：默认新建独立库 `~/Desktop/QQ群资料新库`，v3.6.0 起会自动登记进 Obsidian 的库列表并设为默认打开（不会动你已有的库）；也可在导入弹窗或「挑选 / 新建库」里选本机已有库（保留其原有 Obsidian 设置，只追加 AI 插件），已导入资料自动迁移过去，**绝不覆盖你原有的笔记**。
- **自动分类**：导入后自动抽取正文、生成摘要，按「来源 / 群聊 / 领域 / 学科 / 类型」落盘，生成一一对应的预览笔记（含真实分类 frontmatter 与完整正文）与 294 页多级大纲；本次新增文件带 🆕 标记，位置就在原有分类里。
- **立刻见效**：导入完成自动生成 `00-本次导入.md` 报告并**自动拉起 Obsidian** 定位到它；网页里同时弹出「导入完成 · 现在就能看到成效」结果卡（按原有分类列出新增份数、打开状态、报告入口）。
- **库内 AI 检索**：`GET /api/vault/search?scope=all` 覆盖全部 1626 份目录，已导入的可读完整正文（`GET /api/vault/content?id=`）；插件 v1.2.0 的源索引带「读取全文」按钮，Obsidian 自带全局搜索也能搜到笔记里的正文。
- **离线不断链**：如果 NapCat / QQNT 的 `get_group_file_url` 内核异常，一键批量导入会自动改走 `lib/localimport.py` 的本地另存文件通道。把 QQ 群文件另存到 `config.json` 的 `local_import_dirs`（支持 `{home}` / `{desktop}` / `{root}` / `{workspace}` 占位符）即可；`GET /api/local/scan` 可先盘点有多少能对上。
- **闸门不放松**：无论走哪条通道，都必须 `confirm=true`、显式文件清单、扩展名白名单、目录白名单和单批上限（`max_download_per_batch`），原文件只复制不移动不删除。

---

## 群文件自动分类

分类逻辑是**内容驱动**的，代码里没有「学生用 A 目录 / 店主用 B 目录」的分支。每一条记录只有单值 `领域 / 学科 / 类型` 三级 + 多归属 `标签`：

- **学科（subject）**：29 个具体科目（高等代数、复变函数、大学物理、C 语言程序设 计…），文件名/路径命中科目全名会额外加权，避免泛词误判。
- **类型（kind）**：17 种配置类型，新增“实验资料”以区分实验报告/讲义与真正的实验代码。模型对高置信类型接管，低置信保留明确规则；`confidence=0` 的 `rules-fallback` 表示模型与规则证据冲突，建议复核。当前模型不是全量自动分类，真实目录仍保留显式回退与逐条证据。
- **来源（source）**：`来源 → 群 → 文件夹` 三级，点进去即可按群内真实目录逐级下钻。
- **多归属标签**：主学科 + 命中领域 + 类型 + 相关主题别名，仅用于搜索召回扩展。

> **v3.2.0 修复的核心 bug**：旧版用多值 `genre/topic/modality` 作树维度，同一文件会被重复计入多个树桶，导致「节点计数之和 ≠ 文件总数」「点了进去却是空」「严重错分」。新版改为纯单值维度，并新增 `catalog.verify_tree_consistency()` 门禁——实测三个维度子节点计数之和都严格等于 1626。

> **不错分**：裸扩展名 `.ppt` 已从词库剔除（这是「销售报表 .pptx 被错判成课件资源」的根因）；关键词按长度加权。实测「流体力学I期末试题」→ 大学物理 / 试卷与解析，销售报表 `.pptx` 不再判课件。

---

## 界面怎么用（简洁版）

打开 `http://127.0.0.1:8787` 后，界面只保留三件事：

1. **分类整理**（左栏）：用「分类方式」下拉在「按学科 / 按类型 / 按来源」之间切换，用「群聊范围」下拉按群收窄；点节点逐级下钻。每个节点的数字就是该分类下的文件数，**加起来一定等于总数，不会出现空分类**。
2. **下载到 Obsidian**：主区勾选文件 → 点「下载已选」，或直接点主页「Obsidian 知识库」卡片的「一键批量导入」（可选已有库 / 新建库）。下载前必须显式确认，导入后自动分类入库、**自动打开 Obsidian 显示导入报告**。
3. **AI 问答**（右栏）：直接口语提问（如「罗尔中值定理有哪些资料」「给我找一套四六级真题」），回答给出「共命中 N 份」与可点击的源文件索引；查不到会如实说明。卡片上的「库内 AI 检索」可选「全部资料（含元数据）」或「仅本库已导入」，命中项可一键「读取全文」。

其余只剩必要的 **群聊 / QQ 登录 / 刷新来源 / 设置** 按钮：「群聊」会读取本 QQ 加入的**全部群**，可搜索、全选、批量框选保存，不用手改 `config.json`；离线时也能框选本机已缓存的群。

---

## 安全与隐私

- **纯本地、只读**：服务只监听 `127.0.0.1`；对 QQ 云端只读取群文件元数据，不修改任何群内内容。
- **绝不读取加密聊天数据库**：不破解、不解密、不注入任何聊天记录或微信/QQ 客户端。
- **下载需显式确认**：未下载条目只有元数据，AI 不会把文件名当成正文内容。
- **密钥只存本机**：AI 的 API Key 写在 `state/secrets.json`（已 gitignore），不进仓库。

---

## 快速开始

### Windows（推荐，双击即用）
1. 下载并双击 [resource-manager-installer.bat](https://github.com/ericzou090124/ericzou-01/releases/latest/download/resource-manager-installer.bat)（自动解压到 `C:\Users\<你>\resource-manager`）。
2. 双击 `start.bat` 启动，浏览器自动打开 `http://127.0.0.1:8787`。
3. 第一次用：点顶部「QQ 登录」扫码（无需打开 NapCat 控制台），再用顶栏「群聊」按钮读取并框选要搜索的 QQ 群，然后点「刷新来源」。没登录也能先框选本机已缓存的群。

### 从源码
```bash
git clone https://github.com/ericzou090124/ericzou-01.git
cd ericzou-01
pip install -r requirements.txt      # 仅需可选增强；核心功能零依赖
python server.py                      # 浏览器打开 http://127.0.0.1:8787
```

更完整的图文教程见 [docs/INSTALL.md](docs/INSTALL.md)。

---

## 架构

**分层**：`web/` → `server.py` → `catalog / classify / download / ai / vocab` → `qq / extract / vault / index / llm` → `state/`。

- `catalog`：全系统唯一事实源（单值 `领域/学科/类型` + 多归属标签），提供树与查询，并内置完整性门禁与树一致性门禁。
- `classify`：单值三级分类 + 多归属标签 + 别名召回扩展。
- `qq`：NapCat OneBot 11 只读遍历 + 全部群列表读取 + 定向下载（令牌从本机配置自动读取）。
- `index`：SQLite FTS5 全文索引（增量同步，绝不重建丢数据）。
- `vocab`（v3.5.0）：从真实目录语料自动学词的检索词典，AI 泛化底座，零主题硬编码。
- `vault`：Obsidian 库生成、目标库切换与迁移、导入报告、🆕 大纲标记、`obsidian://` 自动打开、库内全文检索。
- `ai`：语料自适应召回 + FTS5 正文检索优先 + LLM 作答、防臆造降级。

---

## HTTP API（概览）

| 端点 | 方法 | 说明 |
| --- | --- | --- |
| `/api/health` | GET | 健康检查 + 索引篇数 + 来源模式 |
| `/api/state` | GET | 完整状态：来源、统计、设置、下载上限、分类完整性 |
| `/api/tree?dim=subject\|kind\|source&node=[]` | GET | 单值分类树（节点计数之和 == 文件总数） |
| `/api/files?dim=...&node=[]&q=&limit=&kind=` | GET | 某分类/搜索下的文件列表（含总数） |
| `/api/file?id=` | GET | 单文件元数据 + 正文片段 |
| `/api/ask?q=&fast=&scope=&dim=&group=` | GET/POST | AI 问答（防臆造、语料自适应泛化、维度感知范围、群范围） |
| `/api/download` | POST | 显式确认后下载到 Obsidian（必须 confirm=true），完成后自动打开导入报告 |
| `/api/vault/status` · `/api/vault/search?q=&scope=all\|vault` | GET | 库状态 / 库内 AI 检索（`all` 覆盖全部目录，`vault` 只搜已导入） |
| `/api/vault/content?id=` | GET | 读取某份已导入资料的完整正文 |
| `/api/vault/targets` | GET | 列出本机可挑选的已有 Obsidian 库 |
| `/api/vault/target` · `/api/vault/open-obsidian` | POST | 切换/新建目标库并迁移 / 用 `obsidian://` 打开库与指定笔记 |
| `/api/vault/init` · `/api/vault/open` | POST | 初始化、重建大纲并补齐全部笔记全文 / 在文件管理器打开库 |
| `/api/vault/import` · `/api/vault/import-local` | POST | 一键批量导入（离线自动走本地兜底） / 显式本地另存文件导入 |
| `/api/local/scan` | GET | 只读盘点本机已另存、且能与目录元数据对上的文件 |
| `/api/groups` · `/api/groups/set` · `/api/groups/add` · `/api/groups/remove` | GET/POST | 读取本 QQ 全部群 / 批量框选保存 / 单群增删 |
| `/api/refresh` | POST | 只读刷新来源元数据（不下载） |
| `/api/reclassify` | POST | 词库升级后原地重算分类（只改分类字段） |
| `/api/qqlogin/*` | GET/POST | QQ 登录二维码、快速登录、恢复在线 |
| `/api/napcat/*` | GET/POST | NapCat 安装自检 / 配置修复 / 启动 |
| `/api/settings` · `/api/settings/test` | GET/POST | AI 设置与连接测试 |
| `/api/diagnose` | GET | 配置自检 + 来源/索引/库路径 |
| `/api/setup` · `/api/setup/config` · `/api/setup/done` | GET/POST | 首次配置向导 |

---

## 配置（`config.json`）

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `port` | `8787` | 本地服务端口（只监听 127.0.0.1） |
| `vault` · `vault_name` | 空 / `QQ群资料Obsidian库` | 独立新库路径（`vault` 填绝对路径可换位置；界面「挑选 / 新建库」会自动改这里） |
| `note_body_chars` | `20000` | 每篇预览笔记写入的正文上限（Obsidian 全局搜索可搜到内容） |
| `obsidian.open_after_import` | `true` | 导入完成后是否自动用 `obsidian://open` 打开报告 |
| `ai.top_k` · `ai.max_context_chars` | `8` / `12000` | AI 返回的源索引条数 / 送给模型的正文上下文长度 |
| `local_import_dirs` | 桌面 / 工作区 inbox | 离线兜底允许读取的本地另存目录，支持 `{home}` `{desktop}` `{root}` `{workspace}` 占位符 |
| `search.phrase_expansions` · `search.find_intent` | 四六级 / 有哪些 | 口语别名展开与确定性清单意图词 |
| `sources.qq.groups` | 三个示例群 | 要管理的 QQ 群（`display` + `qq_group`） |
| `allowed_ext` | 文档/表格/图片/压缩包 | 允许进入目录的文件扩展名 |
| `max_download_per_batch` | `30` | 单批下载上限 |
| `classification.domains` | 8 领域 | 领域关键词 |
| `classification.subjects` | 31 学科（含“综合”） | 学科关键词（命中全名额外加权） |
| `classification.kinds` | 17 类型 | 资源类型关键词；裸“工程、实验、模拟、程序”不再决定类型 |
| `classification.aliases` | 相关主题 | 同义/相关主题，用于搜索召回扩展 |
| `classification.document_classifier` | 已启用，kind 阈值 `0.50` | 模型路径、固定 SHA256、阈值；领域头 `apply_domain=false` |
| `ai` | 本地模型 | LLM 来源、base_url、model、api_key（写 `state/secrets.json`） |

---

## 自测

```bash
python tools/smoke_test.py       # 回归自测：分类一致性 / 完整性 / 下载 / AI / 配置 / 集成
python tools/test_v3.py           # 真实 HTTP 服务端到端（单值分类一致性 / 刷新 / 召回 / 不错分）
python tools/reclassify.py        # 词库升级后原地重算（带四道门禁）
python tools/test_document_classifier.py  # 模型哈希 / 留出集 / 接受精度 / 典型错分 / 树计数
python tools/train_document_classifier.py --update-config  # 需先安装 requirements-training.txt
```

---

## 常见问题

**Q：界面打不开 / 显示连接被拒绝？**
A：确认 `start.bat` 或 `python server.py` 正在运行。`v3.2.0` 起服务**先启动再后台刷新来源**，即使 NapCat 未登录也不会卡在启动；若刷新长时间无响应，点顶部「刷新来源」即可。

**Q：分类数量对不上 / 出现空分类？**
A：`v3.2.0` 已彻底修复——分类改为单值维度，并新增树一致性门禁，每个节点的文件数加起来一定等于总数，不会出现空分类。

**Q：为什么只支持 QQ 群文件？**
A：微信没有列出群文件全目录的开放接口，且聊天库加密、本项目绝不读取。当前版本聚焦于 QQ 群文件的只读盘点与整理。

**Q：没装 jieba / wcferry / pymupdf 能跑吗？**
A：能。三者都是可选增强：jieba 缺失回退 3-gram，pymupdf 缺失 PDF 只登记元数据。启动自检会把它们列为提醒而非错误。

**Q：AI 说没有四六级真题，可我明明在群里见过？**
A：`v3.4.0` 已修复（范围按维度映射 + 别名展开 + 分级放宽）。`v3.5.0` 进一步把这套能力做成了**通用的语料自适应检索**：不再依赖为四六级手写词表，任意学科都能召回。

**Q：为什么问别的科目只能搜出寥寥几条？是不是只训练了四六级？**
A：不是模型训练，是旧版检索器的缺陷：jieba 把专业术语切碎、问题里的分类词被当硬过滤、分数闸门过严、只返回 5 条。`v3.5.0` 用 `lib/vocab.py` 从真实文件名里自动学词（简称、共现别名、错字近似），并把分类线索改为只加权不过滤。实测「罗尔/拉格朗日/柯西中值定理」36 份、「马原」16 份、「线代」99 份，四六级仍精准。

**Q：导入完成后怎么在 Obsidian 里看结果？**
A：默认自动用 `obsidian://open` 打开本库并定位到 `00-本次导入.md`；新文件在原有分类大纲里带 🆕。若 Obsidian 未装或协议未注册，会回退打开库文件夹，也可点主页「在 Obsidian 打开」。导入弹窗里还能挑选已有库或新建库。

**Q：库内 AI 能读到没下载的文件内容吗？**
A：不能，也不会假装能。未下载条目只有文件名/路径/分类等元数据，AI 明确标注「仅元数据」；已导入的可读取完整正文（`scope=all` 覆盖全部 1626 份目录，命中项可「读取全文」）。全部已导入笔记都写入了正文全文，Obsidian 全局搜索也能搜到。

**Q：QQ 登录正常但下载一直失败？**
A：若报 `get_group_file_url` 内核异常，属本机 QQNT / NapCat 环境问题，不是分类或界面代码问题。`v3.4.0` 会自动改走本地另存文件通道：把群文件另存到 `config.json` 的 `local_import_dirs` 目录，主页「一键批量导入」即可继续完成入库、笔记与大纲。`v3.6.0` 进一步修复了「明明本机有 60 份可导入文件，却报错 0 份导入」：当前筛选范围没交集时会自动放宽到本机可导入清单。

**Q：手机上明明点了同意，电脑上却一直显示没登录 / 特别慢？**
A：最常见原因是**这个 QQ 已经在电脑 QQ 客户端登录**，NapCat 不能再登录同一个账号（会报 `当前账号(...)已登录,无法重复登录`），但旧版仍一直给二维码，扫了必然失败。`v3.6.0` 会直接显示「账号冲突 · 请换号」并停止展示废码：点顶栏「换 QQ 扫码」用另一个 QQ 扫新码，或先退出电脑 QQ 客户端再点「一键恢复登录」。另外登录页轮询已缩到 1.5 秒，NapCat 启动改为带独立控制台并校验 OneBot 3000 真正可用，不再只看 6099 就误判已登录。

**Q：怎么换一个 QQ 登录、或者在当前 QQ 里换一批群？**
A：顶栏「换 QQ 扫码」会清空自动登录、干净重启 NapCat（不继承旧账号参数）并申请全新二维码，弹窗里也可快速切换到本机已有账号；「刷新网页」随时重来。换群不用改任何配置：左栏「群聊范围」下拉选「＋ 读取 / 添加群聊…」或点顶栏「群聊」→「读取我的 QQ 群」，框选当前 QQ 加入的任意群并保存，来源与分类树会自动刷新。新人第一次打开也是同一条路径。

**Q：导入的东西会跑到我原来的 Obsidian 笔记库里吗？**
A：不会。工具只用独立新库 `~/Desktop/QQ群资料新库`（v3.6.0 起自动登记到 Obsidian 库列表，保证 `obsidian://open` 打开的是它），你原有的库一条都不动；也可以在导入弹窗里主动选一个已有库，此时只追加 AI 插件、保留原有设置。扫描件 / 压缩包 / 旧版 `.doc` 抽不出文字时，笔记与 AI 会如实说明「无正文」，不会假装读到了全文。

---

## 版本历史（摘要）

- **v3.8.0**：主页视觉与信息架构重做。顶栏收敛为 QQ 登录、同步来源和更多菜单；知识库区只保留导入、打开、库管理三个主入口，低频操作收进下拉菜单；新增渐变光晕背景、毛玻璃卡片、入库进度、文件类型图标、单行类型筛选和完整的窄屏适配。资料区在手机宽度优先展示，不再横向溢出。
- **v3.7.0**：文档类型升级为可重复训练的字符 n-gram 模型 + 规则回退；800 条多领域合成种子、真实难例与整文件夹隔离验收过程可核验；模型特征仅存 SHA256，真实群文件名和逐条预测不出本机；最终目录 680 条模型确认、946 条规则回退。训练与验收见 [docs/CLASSIFIER_TRAINING.md](docs/CLASSIFIER_TRAINING.md)。
- **v3.6.0**：修复「手机已同意但电脑不登录」的账号冲突与假二维码、离线批量导入报错 0 份；新增一键恢复登录 / 退出登录换 QQ 扫码 / 刷新网页；当前 QQ 全部群聊可读取并自由添加切换；新建并登记独立 Obsidian 新库，实测导入 30/30、库内共 55 份；扫描件无正文如实说明。自测 ALL PASS / 85/85。
- **v3.5.0**：AI 搜索泛化（语料自适应词典，任意学科自动召回，不再只擅长四六级）；读取并框选本 QQ 全部群（实测 28 个）；导入后自动打开 Obsidian、生成导入报告、🆕 落在原有分类、可选已有库/新建库；库内 AI 覆盖全部目录并可读取完整正文；插件 v1.2.0。自测 ALL PASS / 66/66。
- **v3.4.0**：修复四六级真题 AI 漏检与 CET 错分；AI 搜索智能（维度感知 / 别名扩展 / 分级降级 / 具体编号精准召回）；新建独立 Obsidian 库、铺清主页完整链路、库内 AI 检索与插件增强；离线导入兜底；实测 20 份真实文件全链路通过。
- **v3.3.0**：登录态下随时增删 / 切换搜索群聊，群范围联动分类树、文件列表与 AI 问答。
- **v3.2.0**：修复分类计数不一致/空分类/错分（多值 → 单值维度）；删除微信登录与分类体系；精简为「分类整理 / 下载到 Obsidian / AI 问答」三件事的简洁界面；服务启动不再阻塞。
- **v3.1.0**：内容驱动的泛化分类，工作群资料也能精细归类。
- **v3.0.0**：登录/安装/分类/微信四条链路实测修复。
- 更早版本：详见 [docs/CHANGELOG.md](docs/CHANGELOG.md)。

---

许可证：MIT（见 [LICENSE](LICENSE)）。
