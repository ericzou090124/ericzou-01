# 更新日志

本文件按版本记录对外可见的变化；开发过程详见 [DEVLOG.md](DEVLOG.md)。
格式：`## [版本] - 日期`，条目用 `新增 / 修复 / 变更 / 文档` 分类。

## [v4.2.0] - 2026-12-20

### 修复

- **设置弹窗假回填/假测试**：外部 API 地址、模型、超时现在由 public_settings 回传并回填（密钥永不回显）；测试连接改为测试弹窗当前输入，可用尚未保存的新 URL/模型/Key，不写任何设置或密钥。
- **库内检索假打开**：“打开 Obsidian 笔记”与已下载 AI 源索引真正调用 obsidian:// 打开独立笔记；未下载条目才打开元数据预览。已下载预览新增“在 Obsidian 打开笔记”，并修复导入中心宽版样式污染后续普通弹窗。
- **状态自相矛盾**：顶栏不再只看 OneBot；目录来源未 live 时明确显示“来源离线”，与侧栏离线快照一致。现配置真实目录的老用户不再看到“第一次用”横幅；最近导入只统计当前库真实存在条目。
- **手机窄屏裁切**：390px 下导入/打开双列、库管理独占整行，状态按钮省略防挤出右边界。
- **群文件接口恢复入口**：OneBot 在线但 QQ 群目录内核超时时，首页给出受控“重启并修复群文件接口”；凭证失效会明确失败并引导扫码，不假装修复成功。
- **插件文案一致**：独立笔记、抽取正文、学科导航与 v4.1 实际架构一致。

### 验证

- 新增 tools/test_web_contracts.py 3/3；真实服务 DOM 按钮/交互审计 27 项通过，静态核对首页/登录/向导共 34 个按钮全部有真实处理。
- 正式导入任务 imp_20261220_041221_d97821：显式本机通道 60 项，计划/阻止/跳过 60/0/0，后台 60/60 成功，0 失败，报告 obsidian:// 自动打开成功。
- 真实库累计 75 资产/75 独立笔记/0 缺失/15 学科导航/32 个学科类型目录；75/75 通过版式门禁：40 PDF原生嵌入、17 Word、2 Excel、1 PPT、6 代码纯文本、3 Markdown、6 旧格式附件卡；全部正文渲染无异常回退。
- 详见 docs/QUALITY_AUDIT.md。

## [v4.1.0] - 2026-12-20

### 修复

- **Obsidian 笔记正文被抽取噪声污染**：旧模板把 PDF/Office 的机器抽取文本直接塞进阅读区，真实样例里出现点引导线、只有点的行、换页控制字符、word/document.xml 等内部文件名，以及顶部 HTML 注释占位符。v4.1 将“给人阅读的 Markdown”和“供 AI 检索的 raw body”彻底分离。
- **PDF/图片使用 Obsidian 原生渲染**：PDF 独立笔记直接嵌入原始附件，由 Obsidian 自带 PDF 查看器显示原版；图片同样原生嵌入。点引导线与抽取控制字符不再进入笔记。AI 仍从服务端正文索引读取可提取内容，搜索能力不回退。
- **Office 清洗为可读结构**：DOCX 按段落/标题/列表生成 Markdown；PPTX 按页输出；XLSX 按工作表与单元格输出；文本/代码用安全 fenced block；旧 DOC/PPT/ZIP 给明确附件卡而不伪造正文。
- **可靠 YAML 与文件名**：frontmatter 标量改用 JSON 转义，标题引号、反斜杠、路径和特殊字符不会破坏 YAML；清理 Windows 保留名、非法字符、wikilink 敏感字符，稳定短 ID 防同名覆盖。
- **左侧目录与独立笔记**：每份真实导入资料生成 资料库/学科/类型/原始标题-稳定ID.md，左侧 Files 面板直接展开点开；旧六层 笔记 路径不再生成。附件位于 _附件/学科/类型，00-导航 每个学科一页，不再生成 436 页散乱大纲。
- **真实健康与迁移校正**：新目标库 QQ群资料知识库 从旧库仅复制真实存在且非空的 15 份资产，SHA256 逐份一致；9 条历史缺失标记被校正。旧库完整保留，不删除、不移动。
- **QQ 失效 UUID 不再反复误报可下载**：真实失败样例的 get_group_file_url 最终返回 real fileUUID not found（实测 busid 102/100/0 相同），不是 Obsidian 格式问题。导入任务现在记住该文件 UUID 不可用并回传明确原因；刷新拿到同一 file_id 保持不可用，只有拿到新 file_id 才重新开放 QQ 通道。

### 新增

- **示范 → 学习 → 校验机制**：training/vault_style/v1/exemplars.json 提供 PDF、图片、DOCX、PPTX、XLSX、代码、旧格式七类脱敏示范；tools/train_vault_style.py 分析章节顺序、原生嵌入、渲染器和禁用噪声，生成 models/vault_style_v1.json；逐篇 validator 按画像检查真实库。
- **工具 tools/test_vault_format.py**：临时目录验证独立路径、PDF 嵌入、Office 结构、安全 YAML、特殊文件名、精简导航、重复重建幂等、只清理旧机器文件、缺失资产不造假笔记、新库迁移只复制真实资产且保留旧库。

### 验证

- tools/test_vault_format.py 5/5；tools/test_vault_import.py 9/9；tools/smoke_test.py ALL PASS；tools/test_v3.py 88/88。
- 真实迁移：15 份原资产 SHA256 全部一致；15 篇独立笔记全部通过格式门禁（9 篇 PDF 原生预览、2 篇 Word 文本、1 篇幻灯片文本、3 篇旧格式附件）；新库真实状态 downloaded=15 / notes=15 / assets=15 / missing_assets=0 / 导航 3 页；旧库仍保留 15 份资产与 15 篇旧笔记。
- 当前真实导入清单：已抓取 1822、真实完整 15、可尝试 QQ 1805、已知 UUID 失效 2、本机白名单副本可用 60；默认零选择与确认闸门继续通过。

### 文档

- 新增 docs/VAULT_FORMAT_PLAN.md；README、INSTALL、DEVLOG 与发行说明同步独立笔记、原生嵌入和示范版式机制。

## [v4.0.0] - 2026-12-20

### 变更

- **Obsidian 导入中心取代旧一键批量弹窗**：主页按钮打开宽版工作台，展示全部已抓取资料、实时 QQ/OneBot 状态、本机副本、QQ 可下载、目标库健康度与真实入库数量。支持搜索、群聊/学科/类型/状态筛选、跨页保留选择、追加选择当前筛选与一键清空；打开时默认选择为零。
- **彻底删除隐式补选与自动放宽**：服务端不再按当前筛选取前 30 条，也不会在离线时替用户从本机清单取满。新计划只接受显式 ids；旧 /api/vault/import 不传 ids 时明确拒绝并指向新入口。
- **只读计划 + 显式确认 + 后台任务**：计划逐项核对来源与目标库并报告将导入、将修复、已入库跳过、被阻止数量、体积与原因；确认绑定精确计划与目标库，选择/通道变化会使确认失效。任务逐项回传进度、实际通道、回退轨迹和失败原因，支持边界取消、失败项重试、持久历史与断点状态。
- **三种可预期通道**：智能（白名单本机副本优先，失败后 QQ）、仅本机副本、仅 QQ 在线。目标库可切换已有库或新建库；迁移时只复制真实存在资产，并清除两边都不存在原文件的虚假 downloaded 标记。
- **真实健康判定**：导入中心联合检查目标库非空资产、笔记与正文索引；历史已下载但资产缺失的条目标为“资产缺失”，可重新选择来源修复，不再被旧闸门永久排除。vault.status 改为按真实资产统计 downloaded，并返回 recorded_downloaded / missing_assets。
- **界面焕新**：深色宽版导入中心包含顶部实时状态带、指标卡、全量筛选清单、逐项通道徽标、目标库与通道设置、计划核对区、确认区、任务进度、逐项结果与重试/报告/文件夹操作；窄屏改为单列滚动。支持主页地址 #import 直达。

### 修复

- 修复“看不到当前已抓取文件、只能默认导入一部分”的根因：旧弹窗只看当前页前 30 条，离线还会自动放宽到用户未选择的本地文件。
- 修复历史库路径漂移后主页仍显示已入库 9 份、实际资产与笔记均为 0 的虚假进度；现在顶部显示真实 0 入库与 9 条缺失资产，任务可用本机副本或 QQ 显式修复。
- 修复导入反馈只有最终成功弹窗、无法判断某一条到底走本机还是 QQ、为何失败的问题；任务结果保留每项 attempted channels。

### 验证

- tools/test_vault_import.py 8/8：清单只读、在线/离线矩阵、零自动放宽、真实本机入库、缺失资产恢复、库内原文件修复、QQ 替身回退、部分失败、目标库变化、取消边界、任务历史重载与真实 HTTP 路由。
- tools/smoke_test.py ALL PASS；tools/test_v3.py 86/86。旧测试只更新为真实资产口径与 v4 入口，安全闸门继续通过。
- 实际 127.0.0.1:8787 服务只读清单：全部 1822 条已抓取、真实库内完整 0、缺失资产 9、本机可导入 60、QQ 在线可下载 1822；真实浏览器无头渲染与 DOM 交互检查通过，未在用户真实库执行批量写入。

### 文档

- 新增 docs/IMPORT_CENTER.md；README、docs/INSTALL.md、docs/DEVLOG.md 与本页同步 v4 流程。

## [v3.9.4] - 2026-12-19

### 修复

- **OneBot 3000 已监听但资源管理器永远显示离线**：`lib/qq.py` 原先只在启动时取按文件名排序的第一份 `onebot11_*.json` 令牌。切换账号后旧账号 275 的令牌被用于当前账号 380，接口返回 `403 token verify failed!`；账号 380 的正确令牌实际返回 `200` 和有效登录信息。
- OneBot 客户端现在发现所有启用的本机账号配置，优先尝试最近成功的令牌；遇到 401/403 立即尝试下一账号令牌，成功后更新当前 BASE/TOKEN 缓存。实际验证在新服务中 OneBot 在线判定约 0.03–0.05 秒即返回 `true`，主页来源恢复 live。
- **换账号刷新不再裁剪历史目录**：账号可见范围不同，在线自动刷新改为始终按 id 增量并入，不再把另一账号少见的条目删除；原 1626 条恢复后与当前账号清单合并保留，目录完整性和树计数均通过。

### 验证

- 新增 `tools/test_qq_auth.py` **4/4**：多账户发现、旧令牌 403 自动切换、缓存更新、切回旧账号；登录策略测试维持27/27。
- 真实本机：错误令牌403、正确令牌200、`/get_login_info` 返回当前账号；资源管理器 `/api/qqlogin/status` 为 `is_login=true, onebot_online=true, stage=ready`，无需重启 NapCat 或再次扫码。

## [v3.9.3] - 2026-12-19

### 修复

- **已登录 QQ 后 OneBot 启动被外部恢复打断**：真实轨迹显示扫码确认后已进入 `onebot_starting / raw ready / webui.isLogin=true`，但仅约 19 秒就收到恢复请求并重启；旧页面仍可能执行内存中的自动恢复逻辑。即使新前端已不自动恢复，服务端也必须自保。
- `recover()` 现在在扫码确认、QQ 验证及 OneBot 启动宽限期内直接返回 `transient=true`，不调用 NapCat、QQ 或快速登录；并发手动/自动恢复由同一 `recovering` 锁拒绝。后台控制器到宽限期结束才允许唯一一次恢复。
- 恢复账号使用最新快速登录列表；账号冲突手动态携带报错中解析出的 `conflict_uin`。进程命令与事件证明旧恢复曾使用旧缓存账号；现在明确按当前账号重启，不会先登回旧账号。

### 验证

- 登录策略测试 **27/27**：新增“旧页面在宽限内调用恢复被拒绝”和“并发恢复被拒绝”两项。
- 记录事件仍不包含二维码、密钥；恢复步骤只保留账号尾号，便于核对是否使用正确账号。

## [v3.9.2] - 2026-12-19

### 修复

- **“电脑 QQ 已登录，无法重复登录”却继续展示二维码**：账号冲突旧判定同时要求 `loginError` 已登录且 `qrcodeurl` 为空，但 NapCat 实际在报错后仍包含二维码，导致状态被当成普通 `qr_ready`，后台持续自动换码（实测 generation 已到 416）。
- 冲突判据改为：QQ 核心明确报已登录/无法重复登录且 OneBot 不在线，不再依赖是否还存在二维码。冲突是最高优先级终端阶段，页面隐藏二维码、控制器停止换码；刷新 API 也拒绝继续生成注定失败的码。
- 从原始报错中提取被电脑 QQ 占用的账号。登录页展示两个真实可选动作：“已退出电脑 QQ · 恢复此账号”（使用该占用账号做一次受控重启）或“换一个 QQ 扫码”；主页顶栏与侧栏同步显示“账号冲突”，不再笼统写成未登录。

### 验证

- 策略测试增至 **25/25**：带有效 `qrcodeurl` 的冲突仍立即进入 `attention/account_conflict`，二维码不可见、不可自动刷新，手动刷新返回 `conflict=true`。
- 真实事件确认旧实现曾在冲突下持续自增 generation；新服务启动后 generation 稳定不再因有效期循环增长。
- 完整 HTTP 登录状态仍保持群文件接口为唯一在线依据，不把电脑 QQ 登录误报为 NapCat 已连接。

## [v3.9.1] - 2026-12-19

### 修复

- **换码间隙仍可能误报新一代**：v3.9.0 的刷新内容校验已区分 WebUI 短暂空 URL，但展示层仍会从句柄读到空 URL 时回落 NapCat 官方缓存，使同一个旧缓存暂时以另一 identity 出现，造成 generation 跳变、重复 `qr_expired` 事件或二维码闪回。
- 现在 WebUI 在线且短暂无 `qrcodeurl` 时只保留上一代已过期身份并继续隐藏图片，绝不回落缓存；只有真实新 URL/内容出现才增加 generation。新增策略测试，总测试数 23/23。

### 验证

- 本机连续自动轮换期间观察到新 `qr_key`、generation 单向递增；真实状态请求约 0.2 秒；旧码在 90 秒隐藏、新码恢复 90 秒有效期。
- GitHub 资产、安装器、解压启动及真实目录零污染验证见 Release 资产。

## [v3.9.0] - 2026-12-19

### 修复

- **扫码后又被要求重新扫码**：QQ 核心登录成功、OneBot 正在启动是正常瞬态；旧登录页却立即自动调用恢复并可能重启 NapCat。现在 `onebot_starting` 有 28 秒等待期，期间换码与恢复次数严格为 0；超时只执行一次受控恢复，后续不循环重启。
- **旧二维码永久显示**：本机重新渲染不再把年龄重置为 0；二维码按内容身份记录首次出现时间，90 秒到期先从接口响应中隐藏，再申请并核对内容不同的新码。实际轮询确认 `qr_key` 改变、generation 递增、新码有效期回到 90 秒。
- **刷新假成功与阶段回退闪烁**：刷新前后必须取得不同内容；短暂空 `qrcodeurl` 不算新码；扫码后底层若真正退回等待扫码，防抖 2.5 秒后明确提示“上次扫码确认未完成”，不直接闪出新码。
- **旧账号恢复参数干扰**：受控恢复前刷新最新快速登录列表，只做一次干净重启，不再调用会继承旧 `-q` 的 WebUI RestartNapCat，也不在核心登录进行中抢先 SetQuickLogin。

### 变更

- 新增纯策略 `lib/login_session.py` 和服务端唯一自动控制器；`/api/qqlogin/status` 与 `/api/qqlogin/restore` 不再偷偷换码或恢复。
- 新登录页使用五步进度、实时倒计时、隐藏旧码、扫码确认提示与阶段专属按钮；轮询串行且稳定。正常状态请求由约 1.5–3.6 秒降至约 0.2 秒。
- `state/login_events.jsonl` 保存不含令牌/二维码内容的阶段轨迹；状态响应提供 `session.stage / reason / events`。

### 验证

- `tools/test_login_session.py` **22/22**：覆盖本次故障序列、22 秒慢启动不恢复、宽限超时单次恢复、到期换码、刷新失败停止、回退防闪、事件追加和受保护刷新。
- 真实本机连续观察两次自动轮换：旧码在 90 秒隐藏，新码 key 从 `4776…`→`6261…`→`f4ec…`→`6593…`→`ba56…`→`1ed4…`，generation 连续递增；浏览器无脚本错误、608px 视口文档宽598px。
- `smoke_test.py` ALL PASS；`test_v3.py` 中全部现有登录/页面断言通过，剩余失败仅为本机移动后的 Obsidian 库缺少旧正文和导入报告。

## [v3.8.0] - 2026-12-18

### 变更

- **主页操作收敛**：顶栏保留 QQ 登录、同步来源与更多菜单；换号、群聊管理、重新载入和设置进入更多。知识库区只展示“导入到 Obsidian、在 Obsidian 打开、库管理”，切换/新建库、库内检索、打开目录和重建大纲收进库管理。移除重复的流程胶囊、始终可见的整类下载和冗长状态说明。
- **文件列表精简**：下载按钮未选择时禁用，选择后显示数量；每行只保留选择框、类型图标、文件名、学科/类型/群聊/大小/状态和预览。移动端类型筛选改为单行横向滚动。
- **视觉系统重做**：深色/浅色自适应变量、多层径向光晕与点阵背景、深色渐变知识库横幅、毛玻璃卡片、入库进度条、类型图标及统一圆角/阴影/动效；窄屏将资料区排在首位，实测 639px 视口文档宽 629px、无横向溢出。

### 验证

- 页面脚本语法检查、Python 编译通过；`smoke_test.py` ALL PASS。
- 浏览器实测“更多”菜单开关、外部点击收起、文件勾选使下载按钮由 0 禁用变为 `下载所选 · 1` 并可复位。
- `test_v3.py` 的既有主页功能文案断言继续保留；本机 Obsidian 库状态异常导致的旧状态类失败与本次静态界面改动无关。

## [v3.7.0] - 2026-12-18

### 新增

- **可重复训练的文档类型模型**：字符 1–3 gram TF-IDF + 多类逻辑回归，训练后导出 gzip JSON；运行时由 `lib/document_classifier.py` 纯标准库推理，不要求用户安装 scikit-learn/numpy。800 条多领域合成种子、217 条真实教师难例、200 条独立措辞和 95 条整文件夹隔离的真实验收集均可重建。
- **保守混合分类**：模型 kind 概率达到 `0.50` 才接管，其余显式走规则回退；预览显示模型首选、规则原值、置信度和是否需复核。真实目录最终 680 条模型确认、946 条规则回退，模型改变了 181 条收紧规则后的类型。
- **训练与验收命令**：`tools/train_document_classifier.py`、`evaluate_document_classifier.py`、`test_document_classifier.py`、`build_classification_seed.py`、`build_real_classification_review.py`，报告在 `reports/classification_v1/`；步骤见 `docs/CLASSIFIER_TRAINING.md`。

### 修复

- **泛词导致整类错分**：移除文件类型规则中的裸“工程、实验、模拟、程序”等触发，改为项目计划/里程碑、实验报告/讲义、模拟题/全真模拟、源码/脚本等具体证据；新增“实验资料”类型。
- **固定置信度 1.0 的误导**：混合模式改用模型概率；模型首选与规则不同的回退行显式写 0，并标记 `rules-fallback`。

### 验证与边界

- 独立合成措辞：kind 总体 91.0%，阈值 0.50 自动覆盖 51.5%、接受项 99.0%（102/103）。真实明确证据集：kind 总体 92.6%（88/95），自动覆盖 62.1%、接受项 100%（59/59）。教师标签不是人工金标准，真实目录其余回退行仍需后续难例更新。
- domain 实验头独立集 78.0%，自动覆盖 39.0% 时接受项 92.3%；因标签边界重叠，仅保存为建议，不覆盖用户领域。
- 目录条目/id/下载状态不变，单值完整性通过；模型产物 SHA256 固定并写入配置，启动校验会报告缺失或损坏。

## [v3.6.0] - 2026-11-08

**主线：把「登录总是失效、导入报错、新库和换号都要手工折腾」一次性收口 —— 账号冲突能被识别、换 QQ 扫码与一键刷新网页都做成按钮、任意新人都能在当前 QQ 里读取并添加全部群聊、Obsidian 用独立新库真实导入成功。**

### 修复

- **QQ 手机已同意、电脑却始终显示未登录，或登录极慢**（用户截图反馈）。真机诊断结论：WebUI 6099 在线、OneBot 3000 不在线，NapCat 报 `当前账号(3803328585)已登录,无法重复登录` —— 该 QQ 已在桌面 QQ 客户端登录，NapCat 无法重复登录；但旧版仍不断给出**必然扫不进去**的二维码，用户反复扫码反复失败。另发现本机一度同时跑着 3 份 NapCat 实例抢 3000 端口。修复：
  - `qqlogin.status()` 新增 `already_logged_in` / `account_conflict` / `need_recover` / `can_recover` / `quick_uin` / `local_uins` / `recover_hint`，冲突时**停止展示废码**，直接提示「换号扫码」或「退出电脑 QQ 后一键恢复」；`account_conflict` 与 `need_recover` 互斥，不再引导用户做无效操作。
  - `napcat_launch` 新增 `onebot_running()`，`start(..., require_onebot=True)` 必须等 `/get_login_info` 真正可用才判成功，不再只看 6099 端口就误判「已登录」；`restart()` 只结束 `napcat_runtime\shell_node` 进程树，不动桌面 QQ 客户端。
  - **启动方式从 `DETACHED_PROCESS` 改为 `CREATE_NEW_CONSOLE` + 隐藏窗口**：NapCat 需要自己的控制台输出二维码/日志，旧版无控制台启动导致 `cmd.exe` 活着但 `node.exe` 立刻退出。
  - **NapCat 已经退出后，页面仍展示本机缓存的旧二维码**（终验时真实复现：`napcat_running=false` 但 `qr_source=NapCat 二维码`、`qr_age_s=173`、状态写作「等待扫码」）。没有进程在等扫码确认，这张码扫了手机点同意也毫无反应，是「登录总失效」的另一半原因。现在 WebUI 离线时直接丢弃缓存死码，返回 `qr_offline_discarded=true`，登录页明确提示「已丢弃缓存里的旧二维码」并引导刷新出全新码 / 换号。
  - 登录页轮询 2.5s → **1.5s**，快速登录账号列表 30 秒缓存，`recover()` 25 秒节流，避免前端轮询反复重启服务。
  - `WebUI /RestartNapCat` 会继承旧 `-q` 参数，因此换号流程不再依赖它，改为干净重启并重新申请二维码。
- **一键批量导入报错且实际 0 份导入**（用户截图反馈）。真机复现 `QQ 在线下载不可用，且所选范围内没有本机已另存的对应文件`。根因：`/api/vault/import` 离线兜底只把**当前筛选前 30 个 id** 与本机可导入文件求交集，这 30 个恰好没有本机副本就直接失败，即使白名单目录里明明有 60 份真实文件。修复：`localimport.available()` + `pick(..., widen=True, filters=...)`，交集为空时自动从本机可导入清单取满一批；仍保留 `confirm=true`、白名单目录、文件名精确匹配、扩展名白名单、单批上限全部闸门；返回结果新增 `offline_widened` / `available_local`，前端导入弹窗与结果弹窗都如实说明。真跑 **成功 30/30**。
- **不再往旧库里导，改用独立新 Obsidian 库**。新建并切换到 `C:\Users\ERICZOU\Desktop\QQ群资料新库`（旧库 `QQ群资料Obsidian库` 保持原样不覆盖），迁移此前 25 份已导入资料。发现新问题：只建文件夹、不写 `%APPDATA%\obsidian\obsidian.json` 时，`obsidian://open?vault=…` 会打开默认旧库或干脆无反应。修复：新增 `vault.obsidian_registry()` / `register_vault()`，在 `init()` / `set_vault()` / `open_in_obsidian()` 自动登记本库（**只追加/更新自己那一条，绝不删除用户其它库**），`vault.status()` 新增 `obsidian_registered`，新增 `POST /api/vault/register`。实测注册表中 3 个库并存，新库为默认打开库。
- **库内 AI 对扫描件/压缩包/旧版 .doc 谎报「已读取全文」**（本轮自测发现）。55 份已导入资料里有 8 份无法抽取文字（图片型 PDF、`.zip`、`.doc`），旧 `content()` 仍返回「已读取全文，可交给 AI 概括」，会让 AI 把「无正文」误当「内容为空」。现在返回 `body_available=False` 并按格式给出原因（压缩包需解压 / 旧版 Office 建议另存 .docx / 扫描件需 OCR），笔记「正文全文」段同步写明原文件仍可直接打开、AI 仍可按文件名与分类命中。

### 新增

- **一键刷新网页 + 退出登录 / 换 QQ 扫码**：主页新增「刷新网页」「换 QQ 扫码」，登录页新增「刷新网页」「退出登录 / 换 QQ 扫码」和恢复卡里的换号入口。新增 `POST /api/qqlogin/switch` → `qqlogin.switch_account()`：清空自动登录 → 干净重启 NapCat（不继承旧 `-q`）→ 申请全新二维码 → 重置二维码/凭证缓存；弹窗可选「全新扫码」或快速切换到本机已有账号。`local_quick_uins()` 从 `onebot11_*.json` 与 `Documents/Tencent Files/<QQ号>` 目录名发现本机账号（只读目录名，绝不碰聊天数据）。
- **一键恢复登录**：新增 `POST /api/qqlogin/recover` 与登录页恢复卡；已在线直接成功，否则用本机保存凭证 `SetQuickLogin` 或 NapCat 原生 `-q <QQ号>` 快速登录，必要时重启 NapCat，成功后自动刷新来源元数据。`POST /api/qqlogin/restore` 在端口未起时不再直接报错，先尝试恢复。另新增 `POST /api/napcat/restart`。
- **当前 QQ 内切换 / 添加任意群聊（新人可用）**：左栏「群聊范围」下拉新增「＋ 读取 / 添加群聊…」直达群聊弹窗；弹窗补新人三步说明、「去登录 / 换号」入口、「读取我的 QQ 群」、搜索、全选/全不选、手动补群号；保存时 `/api/groups/set` 带 `refresh:true`，在线即自动刷新来源与分类树。不用只盯着预先配置的 3 个群，任意新人登录后都能读取本 QQ 的全部群并框选，融入现有分类树 / 文件列表 / AI 问答生态。
- **Obsidian 新库真实闭环**：`QQ群资料新库` 已入库 **55 份**真实文件、55 篇含全文笔记、55 份原文件、294 页大纲、165 处 🆕 标记、AI 插件已部署、导入报告 7830 字节并自动用 `obsidian://open` 打开定位。

### 变更

- `napcat_launch.start()` 支持 `force` / `require_onebot` / `uin`；`restart()` 支持 `require_onebot` / `force`；`onebot_port()` 与 `onebot_running()` 成为登录就绪判定的唯一事实来源。
- `config.json` 目标库切换为 `C:\Users\ERICZOU\Desktop\QQ群资料新库`，`vault_name` 同步更新，避免清空路径后又回到旧库。

### 文档 / 自测

- `smoke_test.py` 新增 [30]~[33]：登录冲突状态机、NapCat 快速登录/OneBot 校验、离线导入 widen 闸门、Obsidian 注册不删其它库、一键按钮与全量群聊入口；修正 [27] 让它区分「可抽取正文」与「扫描件无正文」两类真实资料。**本节只读，不触发真实 NapCat 重启或换号**。→ **ALL PASS**。
- `test_v3.py` 新增 `[I] v3.6.0` 段（页面按钮、状态字段、账号合法性、注册表幂等、离线可导入清单、未确认导入仍被拒绝），同样不调用 `switch` / `recover` / `restart`、不做真实导入。→ **85/85 PASS**。
- README / INSTALL / DEVLOG / START_HERE / VERSION_TXT / Release 指南同步 v3.6.0；发行包加入 `lib/napcat_launch.py`。

---

## [v3.5.0] - 2026-11-08

**主线：让这个工具对「任意群、任意学科、任意 Obsidian 库」都同样好用 —— AI 搜索不再只擅长四六级，群聊可以读取并框选全部群，导入完成后立刻自动打开 Obsidian 看到分类成效。**

### 修复

- **AI 助手能搜出来的资料很少，只有四六级又快又准**（用户截图反馈）。根因有四层：
  ① 四六级的准来自 `config.search.phrase_expansions` 里一份手工别名词表，其它学科没有；
  ② `jieba` 通用词典把「罗尔 / 柯西 / 马原 / 线代」等专业术语切碎，短词被过滤后整句没有检索词；
  ③ 问题里识别出的分类线索被当成**硬过滤**，「机器学习」被错筛成 `domain=学习`、「罗尔…中值定理」被错筛成 `复变函数与积分变换`；
  ④ 为 CET6 精准度加的 `score >= 0.55 * best` 闸门和 `top_k=5`，把普通问题的真实命中大量砍掉。
  修复后：分类线索只做相关性加权，硬约束只剩用户显式选的浏览路径与群聊范围；有真实命中即返回，不再用 `min_relevance` 误判「没有」；`top_k` 提高到 8，回答给出「共命中 N 份」并列出 12 条可点击源索引。
  实测：`罗尔拉格朗日柯西中值定理` 5→**36** 份且范围不再错，`马原` 查无→**16** 份，`线代`→**99** 份，`复变函数`→34 份；`CET6真题有哪些` 仍精准 7 份、`CET4` 8 份，互不串味；截图场景（`scope=["英语"]`）仍命中 33 份含 CET 真题。
- **群聊框选只有之前选定的 3 个 QQ 群**。`/api/groups` 现在在线时调用 `get_group_list` 读取本 QQ 的**全部群**，离线时也能从本机目录元数据（含真实群号）列出已缓存群；两种状态都可框选。实测本机在线读到 **28 个群**。
- **导入到 Obsidian 库之后就没反应了**。导入完成后自动生成并打开「本次导入报告」，新文件在原有分类大纲里带 🆕 标记；不再需要手工找库、手工整理。

### 新增

- **`lib/vocab.py` 语料自适应检索词典**：从当前目录真实文件名/路径/分类里自动学词（df 词典、最长匹配切词、共现别名、简称跳字、错字近似、全字段覆盖度区分度过滤），**不硬编码任何学科词表**。「线代 → 线性代数」「四六级 → CET6」都是学出来的；换任何 QQ 群、任何课程自动获得同等召回。手工词表降级为可选增强（自测已验证移除后普通主题仍命中）。
- **群聊框选弹窗**：可搜索群名/群号、全选/全不选、一键「读取我的 QQ 群」、手动添加群号、批量保存；新增 `POST /api/groups/set`（保留既有群代号、不重排），保存后自动刷新分类树与文件列表。
- **导入后成效链路**：`00-本次导入.md` 报告（本次新增落在哪些原有分类、每份正文多少字、可点击笔记链接）；`vault.mark_recent()` + 大纲 🆕 标记；`vault.deploy_plugin()` 每次导入重新部署最新版 AI 插件；`vault.open_in_obsidian()` 用 `obsidian://open?vault=…&file=00-本次导入` 自动拉起 Obsidian（协议未注册时回退打开库文件夹）。
- **挑选已有库 / 新建库**：`GET /api/vault/targets` 列出本机 Obsidian 注册表 + 常见位置里的库；`POST /api/vault/target` 切换时**保留已有库原有 `.obsidian` 配置**，只追加 AI 插件，并把已导入的原文件与笔记迁移过去。实测发现 3 个本机库、新建库成功迁移 50 份资料。
- **库内 AI 读取全部文件内容**：`GET /api/vault/content?id=` 返回某份资料的完整已抽取正文；`GET /api/vault/search?scope=all` 覆盖全部 1626 份目录（已导入的带正文摘录与字数，未下载的明确标「仅元数据」）；`POST /api/vault/init` 与每次导入都会用 `vault.refresh_notes()` 把**全部已导入笔记**重生成并写入完整正文，Obsidian 自带全局搜索也能搜到内容。实测单份正文 22684 / 27762 字，53 篇笔记全部含全文段。
- **前端**：导入弹窗可选目标库 + 「导入后自动打开」开关；新增「导入完成 · 现在就能看到成效」结果弹窗（按原有分类列出新增份数、打开状态、报告入口）；主页链路第 4 步可直接点开 Obsidian；库内检索弹窗可选「全部资料 / 仅已导入」并一键「读取全文」。
- **Obsidian 插件 v1.2.0**：新增「AI 问答 · 全部资料 / 全部资料清单 / 仅已导入正文」三种范围、源索引「读取全文」按钮、库状态显示导入报告，设置页可设默认范围。

### 变更

- `config.json`：`ai.top_k` 5→**8**、`ai.max_context_chars` 4200→**12000**；新增 `note_body_chars: 20000` 与 `obsidian.open_after_import: true`。
- `qq.list_groups()` 兼容 NapCat 多种返回形态并带成员数；`/api/qq/groups` 同步适配。

### 文档 / 自测

- README / INSTALL / START_HERE / DEVLOG 同步 v3.5.0；发行包加入 `lib/vocab.py`。
- **发布自检修正**：清理 v3.2.0 之后残留在 `INSTALL.md` / `FEATURES.md` / `GUIDE.md` / `docs/README.md` / `新手上手指南.md` / `requirements.txt` 里的微信与「三级分类」过期描述（历史文档加醒目版本提示，不删历史决策记录）；`tools/sync_github_releases.py` 更新仓库简介、Release 三步速通与展开版指南到 v3.5.0，修复 Release 标题被拦腰截断、瞬时断连阻断资产上传、历史 Release 正文失败连带跳过最新版资产三个问题。
- `smoke_test.py` 新增 [26]~[29]（泛化、全文、已有库、框选保存）→ **ALL PASS**；`test_v3.py` 新增 [H] 段 → **66/66 PASS**；`verify_release.py` 加入新端点与关键文件校验。
- 真实闭环实测：框选新增 1 群再恢复、导入 3 份真实文件 → 成功 3/3、报告生成、大纲 🆕 3 处、`obsidian://open` 返回 `opened=True / method=obsidian_uri`、库内已导入 53 份。

---

## [v3.4.0] - 2026-11-07

**主线：把「分类整理 → 批量导入 → 自动分类入库 → Obsidian AI 检索」铺成一条看得见、点得动、不中断的完整链路，并修掉「明明有四六级真题，AI 却说没有」。** 同时新建了全新的独立 Obsidian 库，实测导入 20 份真实文件全链路通过。

### 修复
- **AI 漏检四六级真题**：根因是范围过滤器把 `path[0]` 一律当 `domain`，但用户当前维度是 `subject`；`英语` 被误当领域，再与 `试卷与解析` 做 AND 后池子为空，于是回答「没有」。现改为**维度感知范围映射**（`ai._dim_levels()` 读取 `catalog.DIMS`），并加入**过滤器分级降级**：严格范围无结果时逐级放宽并如实标注放宽了什么。
- **CET 真题被错分为「其他资料」**：`2024年06月CET6题+解+音频.zip` 这类文件名没有「真题 / 试卷」字样。补充 `CET / CET4 / CET6 / 题+解 / 四六级真题 / 历年真题` 等词面后，全量 1626 条重分类，15 个 CET 命名条目全部归入 `试卷与解析`，三维度树和仍严格等于总数。
- **全量大纲漏列已下载条目**：每组按文件名排序截取 40 条，个别已下载文件被截掉。改为「已下载优先」排序，实测大纲中可点击的已下载链接从 18/20 变为 **20/20**。
- **同线程二次检索崩溃**：`lib/index.py::search()` 误把线程级只读连接缓存 `close()` 了，同一线程第二次检索会抛 `sqlite3.ProgrammingError: Cannot operate on a closed database`（回归自测中真实复现）。现改为不关闭缓存连接，并在 `connect()` 里加可用性探测与自动重建；自测新增「同线程连续 3 次 FTS 检索」断言。

### 新增
- **AI 搜索智能**：
  - 口语 / 别名扩展（`search.phrase_expansions`）：「四六级真题」自动展开为 CET / CET4 / CET6 / 四级 / 六级 / 真题 / 试卷 / 试题 / 题+解。
  - `core_hit`（必须命中用户原词）与 `latin_hit`（`CET6` 等具体编号优先匹配真实文件名）双闸门，避免放宽后返回几百份泛化结果。实测 `CET6真题有哪些` → 7 份 CET6、`CET4真题有哪些` → 8 份 CET4、`给我找一套四六级真题` → 21 份四六级真题。
  - `find_intent`：「给我找一套 / 有哪些 / 有没有」等走确定性目录清单，直接给出可点击的源文件索引。
  - `dim` 参数贯穿 `/api/ask`、`/api/tree`、`/api/files`，保证 AI 与界面当前分类维度一致。
- **全新独立 Obsidian 库**：默认 `~/Desktop/QQ群资料Obsidian库`（`config.vault_name` 可改，不覆盖任何原有库）。库内生成 `资源/来源/群聊/领域/学科/类型/原文件`、`笔记/同级路径/预览笔记.md`、`大纲/` 多级 MOC、`00-使用说明` / `00-批量导入指南` / `00-AI检索说明`，并自动部署 AI 插件。
- **主页铺清完整链路**：新增醒目的「Obsidian 知识库」链路条，明确展示 1 分类整理 → 2 一键批量导入 → 3 自动分类入库 → 4 Obsidian 打开 + AI 检索，附库路径（可点击复制）、实时库状态与 4 个操作按钮。
- **库内 AI 检索**：`GET /api/vault/search` 只检索**已导入本库**（含正文 / 笔记）的资料，返回笔记 wikilink、分类链与正文片段；插件侧新增「库内检索」开关、群聊 / 维度范围与库状态显示（插件 v1.1.0）。
- **库状态与批量导入 API**：`/api/vault/status`、`/api/vault/init`、`/api/vault/open`、`/api/vault/import`；`lib/vault.py::status()` 给出已入库 / 待导入 / 笔记 / 原文件 / 大纲 / 插件 / 分类型统计。
- **离线导入兜底（`lib/localimport.py`）**：QQNT / NapCat 群文件内核异常导致直链拿不到时，链路不中断。只扫描 `config.local_import_dirs` 白名单目录（支持 `{home}` / `{desktop}` / `{root}` / `{workspace}` 占位符）、只接受文件名与目录元数据**精确一致**且扩展名在白名单内的真实文件，同样要求 `confirm=true` 与单批上限，走完与网络下载完全相同的抽取 / 笔记 / 索引 / 大纲流程。新增 `GET /api/local/scan`、`POST /api/vault/import-local`，一键批量导入在离线时自动切换。

### 变更
- `lib/vault.py::write_note()` frontmatter 改用真实单值分类字段（`source/group/domain/subject/kind/downloaded/topics/asset/resource_id`），废弃旧的 `genre/modality` 占位。
- `docs`、README、START_HERE 同步改写为「群聊」按钮 + Obsidian 完整链路，移除已废弃的「首次配置向导 / 分类大纲」旧文案。

### 实测（20 份真实文件）
在 QQNT 内核异常、在线直链不可用的情况下，用本机已另存的真实 QQ 群文件完成端到端验证：挑 20 份覆盖 **10 个学科 / 6 种类型**（英语、高等数学、线性代数、C语言、大学化学、大学物理、思想政治、数学分析、计算机基础、固体物理与微电子），`/api/vault/import-local` 返回 **20/20 成功**，19 份成功抽取正文，生成 20 份原文件、20 篇预览笔记、18 个自动分类目录、294 页大纲；frontmatter 字段 0 错误；`catalog.verify_integrity()` 仍为 `ok=true / total=1626`。库内检索「四六级真题 / 线性代数 / C语言 / 等价无穷小」等均命中已入库笔记；未确认、越界路径、非白名单扩展名三类闸门均正确拒绝。

## [v3.3.0] - 2026-11-07

**新增：登录状态下可随时切换 / 增减「搜索群文件」的群聊，并支持按群过滤检索。** 用户反馈：登录后无法变化要搜索的群聊。本版把群聊管理融入现有生态，无需手改 `config.json`。

### 新增
- **群聊管理弹窗**：顶栏新增「群聊」按钮。打开后列出「已纳入搜索池」的群（可一键移除）与「本 QQ 加入的可添加群」（在线时自动列出，可一键添加）；离线时仍可手动填群号添加。新增 / 移除后提示「点刷新来源」拉取 / 清理该群索引。
- **按群筛选检索（融合进现有生态）**：
  - 左侧「分类方式」卡新增「群聊范围」下拉（全部群聊 + 各群），切换后联动 `tree` / `files` / `AI 问答` 全部按该群收窄。
  - `lib/catalog.py::tree/query` 新增单值 `group` 过滤参数，`/api/tree`、`/api/files`、`/api/ask` 均透传；不影响 `verify_tree_consistency` 全量校验——各维度「子节点和 == 文件总数」在单群视角下同样严格成立（实测三个群 subject 子树和分别 = 418 / 416 / 792，与来源树一致）。
  - `lib/ai.py::answer` 新增 `group` 范围，`_pool` 按该群严格过滤，AI 只在该群内作答。
- **稳定群配置助手**：`lib/config.py` 新增 `add_qq_group(code, display, qq_group)` / `remove_qq_group(code)`——增量增删、**不重排既有群代号**、非法（非纯数字）群号直接 `ValueError`，避免旧 `save_qq_groups` 每次覆盖重排导致的代号抖动。
- **群管理 API**：`GET /api/groups`（已配置 + 在线可添加 + 在线标志）、`POST /api/groups/add`、`POST /api/groups/remove`，与既有 QQ 登录 / 刷新来源链路同构。

### 变更
- 自测升级：`tools/smoke_test.py` 新增 [19] 群增删（保存还原）、[20] 三群 tree/query 单群过滤与和值校验、[21] AI 群范围 `_pool` 严格过滤；`tools/test_v3.py` 新增 [F] 群聊管理端到端段。两者均改为读取真实总数动态断言（不再硬编码 1625，避免在线刷新新增文件时误报）。

## [v3.2.0] - 2026-11-07

**修复用户反馈的三类分类 bug + 精简界面**。用户实测反馈：①分类下文件数目和实际数目完全不一致；②分类内出现没有文件的情况（空分类）；③出现严重分类不匹配。根因是 v3.1.0 的 `genre / topic / modality` **多值树维度**——同一文件会按多值字段重复计入多个树桶，导致节点计数之和 ≠ 文件总数、空桶、错分。本版彻底改为**纯单值分类维度**并重做界面。

### 修复（直接回应用户反馈）
- **分类计数严格一致**：树维度改为单值 `学科(subject)` / `类型(kind)` / `来源(source→群→文件夹)`。每个文件在任一维度上只有唯一值，因此任意层级节点计数之和 **严格等于文件总数**，既不会出现「加起来对不上」，也不会出现「点了进去却是空」。新增 `catalog.verify_tree_consistency()` 门禁，断言某维度某层级下所有子节点 `count` 之和 == 该节点实际匹配文件数；真实 1625 条目录上三个单值维度均验证 `ok=True`（subject 29 节点 / kind 13 节点 / source 1 节点，三者子节点和都 = 1625）。
- **不错分**：裸扩展名 `.ppt` 已从词库剔除（这是「销售报表 .pptx 被错判成课件资源」的根因）；关键词按长度加权、科目全名命中额外 +12。实测 `流体力学I期末试题` 正确归「大学物理 / 试卷与解析」，销售报表 `.pptx` 不再判课件。
- **启动不再「进不去」**：`server.main()` 改为**先起 HTTP 服务、再后台刷新来源**。原先 `refresh()` 在前台、且当 OneBot 在线但登录态异常时会长时间阻塞，导致进程迟迟不接受连接。同时给 `qq.walk()` 加 10s 超时，异常态下刷新不会卡死。
- **`/api/outline` 500**：`lib/vault.py::build_outlines()` 误用已移除的 `catalog.DIMS["classify"]` 与不存在的 `counts()['domains']`，现改为固定 `领域→学科→类型` 三级并使用 `subjects/kinds`。

### 变更
- **彻底删除微信登录与分类体系**：移除 `lib/wechat.py` / `lib/wechat_wcf.py` / `lib/taxonomy.py`、`web/wechat.html` / `web/taxonomy.html`、`config.json` 的 `sources.wechat` 与 `classification.taxonomy`；删除 server 上所有 `/wechat*`、`/taxonomy` 端点。（微信适配器存在 `wcferry` 的 `Wcf()` 在 RPC 未启动时会直接 `os._exit` 退出进程、导致后台服务失败，且用户明确「微信的登陆可以不做了，直接删除吧」。）
- **简洁优雅界面**：`web/index.html` / `web/app.js` / `web/style.css` 重写。只保留三大能力——**分类整理（单值 subject/kind/source 树）、下载到 Obsidian 分类知识库、AI 问答**——加必要的 QQ 登录 / 刷新来源 / 设置。删除顶部「微信 / 分类体系 / 首次配置 / 系统诊断」按钮；预览改为弹窗；统一浅色视觉。
- **单值分类引擎**：`lib/classify.py` 只产出单值 `domain/subject/kind/tags`；`genre/topics/modality` 仅作兼容空字段，不再进入任何界面树。
- **测试重写**：`tools/smoke_test.py` 与 `tools/test_v3.py` 移除全部微信 / 分类体系引用，改用 `dim=subject/kind/source`，并加入单值树一致性断言与不错分回归；`tools/reclassify.py` 改用新计数键。

## [v3.1.0] - 2026-11-07

**内容驱动的泛化分类**：让工作群资料也能被精细化正确归类。用户明确指出「不能硬编码『学生用 A 目录 / 店主用 B 目录』」，并给出 `WeChatBridge → guiwei / FolderFox → RAG-In-A-Box Taxonomy → im-mcp` 的参考路径。本版逐一核查了 5 个 GitHub 仓库，落地其中 4 个的设计思想，明确排除第 5 个。

### 外部方案核查结论
| 项目 | 状态 | 本仓库的处理 |
| --- | --- | --- |
| [guiwei](https://github.com/xntj-ai/guiwei) | 存在，MIT | **借鉴**：不预设目录树、模态 + 文档体裁、vocab 别名归一防标签裂变、dry-run / 可撤销、敏感件闸门 |
| [RAG-In-A-Box](https://github.com/DevNexsler/RAG-In-A-Box) | 存在 | **借鉴**：Taxonomy 受控词表 + 语义匹配 + CRUD，让检索与分类对齐同一套规范标签 |
| [FolderFox](https://github.com/ChenAI-TGF/FolderFox) | 存在 | **借鉴**：先预览方案再执行、可撤销 |
| [WeChatBridge](https://github.com/freestylefly/WeChatBridge) | 存在 | **借鉴**：不读数据库、不注入的本地归档通道（与已有「授权本地目录」适配器同构） |
| [im-mcp](https://github.com/stkoecn/im-mcp) | 存在 | **不采用**：需从微信进程内存提取密钥并解密 SQLite 聊天库，与「绝不读取加密聊天数据库、不解密、不注入」的隐私边界冲突 |

> 只取设计思想，**零运行时依赖**：全部规则用 Python 标准库；jieba / LLM 均为可选增强，缺失或失败静默回退到可解释的规则层。

### 新增
- **`lib/taxonomy.py`**：21 个中性规范体裁 / 267 个同义词的受控词表；`infer()` 按别名长度加权推断 `genre`；`extract_topics()` 从群内文件夹、文件名括号、已下载摘要**动态提取主题**（不预设主题表）；`modality()` 按扩展名识别 7 种模态；`is_sensitive()` 隐私闸门；`llm_enrich()` 可选 LLM 增强（默认关闭）；`match()` 语义匹配；`save_synonym()` 词表 CRUD（写 `state/taxonomy_overrides.json`，不进仓库、可撤销）；`preview()` dry-run；`snapshot()` / `detect_profile()`（后者**仅统计展示，不参与分类**）。
- **`lib/classify.py::classify_extended()`**：融合 v3.0.0 三元组与泛化层，输出 `genre / topics / modality / confidence / reason / engine`；`expand_query()` 同时用 `classification.aliases` 与受控词表语义匹配扩展召回。
- **`lib/catalog.py`**：新增 `genre`（体裁→模态）、`topic`（动态主题，多值）、`modality`（模态→体裁）三种下钻维度；`upsert_manifest()` / `reclassify()` 写入新字段；`public()` 下发新字段；`counts()` 增加体裁/主题/模态统计；`verify_integrity()` 门禁扩展到「每条都有 genre 与 modality」。目录 schema `version` 2 → 3。
- **`server.py`**：`GET /taxonomy` 页面；`GET /api/taxonomy`（快照 + `?q=` 语义匹配）；`POST /api/taxonomy/preview`（纯 dry-run）；`POST /api/taxonomy/synonym`（CRUD，可选 `reclassify` 原地重算并校验完整性）；`/api/state` 与 `/api/diagnose` 增加 taxonomy 概要。
- **`web/taxonomy.html`**：分类体系页 —— 词表/同义词状态、体裁与模态分布、**校园群 / 工作群双场景对照试跑**（只预览不写盘）、同义词新增/移除 + 重新归类、语义匹配自检、技术来源与「不采用 im-mcp」边界说明。
- **`tools/test_taxonomy.py`**：70 项端到端自测（双场景对照、无场景分支断言、动态主题/模态/敏感件闸门、词表 CRUD 隔离、真实 1625 条目录四道门禁、真实 HTTP 端点）。
- `lib/index.py::_meta_str()` 把体裁/主题/模态/标签并入全文索引；`lib/vault.py::write_note()` 在 Obsidian frontmatter 写入 `genre / topics / modality` 与泛化分类路径。

### 修复
- **工作群资料全落「综合 / 其他资料 / 其他」**：旧三级词库围绕校园课程归纳，实测 12 份工作资料（合同、报销单、进货单、会议纪要、NDA、员工手册、PRD、排期表、销售报表、通知、指标看板、接口文档）全部无法归类。现在 **12/12 落到 12 个不同规范体裁**，0 份进兜底；「参考资料」作为 guiwei 式中性长尾兜底，细粒度由动态主题 + 模态承担。
- **旧词库把 `.pptx` 销售报表误判成「学习 / 课件资源」**：根因是 `kinds.课件资源` 含裸关键词 `ppt`，任意 `.pptx` 都命中。中性纠偏规则：**无科目证据（`subject=综合`）且泛化层给出明确体裁时，用该体裁作为 `kind`、领域归「综合」**；有科目证据的校园文件完全保持 v3.0.0 结果。
- **主题词碎片**：`_clean_topic()` 重写，去编号/日期、剔噪音、剥离体裁词、清理悬空连接词（「与复习」→「复习」、「版与制度」→「制度」、「智慧门店表」→「智慧门店」），并预计算排序后的词表以避免 1625 条重算时的 O(n²) 开销。
- `tools/reclassify.py` 改用 `classify_extended()`（否则原地重算后 `verify_integrity()` 会因缺 genre 失败），并把已经稳定的召回基线从「警告」改为如实打印。

### 变更
- `config.json` 新增 `classification.taxonomy`（`enabled` / `llm_assist=false` / `max_topics=4` / `sensitive_keywords`），受控词表本体留在 `lib/taxonomy.py`，用户同义词覆盖留在本机 `state/`。
- `web/index.html` / `web/app.js`：默认下钻视图改为「按体裁（内容驱动 · 推荐）」，新增「按动态主题」「按文件模态」；顶部新增「分类体系」按钮；文件列表与预览优先展示体裁 / 动态主题 / 模态与命中依据，旧三级分类降为兼容信息；统计卡展示体裁覆盖数、动态主题数与场景倾向（仅统计）。
- `tools/smoke_test.py` 增加 `[18]` 泛化分类回归；`tools/test_v3.py` 增加 `[F]` 泛化分类回归；`tools/verify_release.py` 的 `KEY_FILES / API_PATHS / STATIC_PATHS` 纳入新文件、新端点与新页面；`tools/build_release_assets.py` 的 `REQUIRED_IN_ZIP` 同步。
- `README.md` / `docs/FEATURES.md` / `docs/DEVLOG.md` / `docs/INSTALL.md` / `docs/README.md` / `docs/RELEASE.md` / `docs/VERSION_AUDIT.md` 同步本轮设计与验证数据。

### 自测（全部先本地跑通再同步 GitHub）
- `tools/test_taxonomy.py`：**70/70 PASS**（真实 HTTP 服务 + 真实 1625 条目录零污染）。
- `tools/smoke_test.py`：**ALL PASS**（新增 `[18]`）。
- `tools/test_v3.py`：**PASS**（原 37 项 + `[F]` 泛化回归）。
- `tools/reclassify.py`：1625 条不变、id 集合不变、下载状态不变、完整性 OK；体裁 12 个 / 动态主题 1441 个 / 多归属标签 794 个；「高等代数」召回保持 124 条。
- `python -m py_compile` 全部改动文件 + `node --check web/app.js` 与 4 个内联页面 JS：OK。
- `tools/verify_release.py`（本地 `dist/`）与 `--from-github`（Release 直链）端到端通过；`tools/version_audit.py` 全版本审计通过。

---

## [v3.0.0] - 2026-11-07

**登录、安装、分类、微信四条链路的实测修复版**。本轮全部来自用户截图反馈的复现与端到端验证，不是纸面改动。

### 修复
- **NapCat 控制台入口打不开 / 二维码拿不到**：实测 `127.0.0.1:6099/webui` 返回 `ERR_CONNECTION_REFUSED`。两层根因：
  1. `webui.json` 绑定 `host: "::"`，本机 IPv4 访问不稳定 → 新增 `lib/napcat_setup.py` 自动固定为 `127.0.0.1`（改前生成 `.rmbak` 可回滚）；实测修复后 `6099/webui` 返回 **HTTP 200**。
  2. 登录页把「打开 NapCat 控制台」当主入口、二维码**只**依赖 WebUI API，服务没跑就彻底空白 → **彻底删除该产品内的控制台外链**（`web/login.html` / `web/setup.html` / `start_napcat.bat` / 服务端提示文案），改为本页直出。
- **二维码必须在 NapCat 里刷新**：`lib/qqlogin.py` 重写为多源链路（WebUI `CheckLoginStatus` → 本机渲染 → NapCat `cache/qrcode.png` 兜底），「刷新二维码」会自动拉起未运行的 NapCat 并等待**新**二维码落盘；二维码陈旧（>180s）不再展示过期图，改为自动申请新码；登录成功以 OneBot `/get_login_info` 为权威判据。同进程实测：`启动 → status(qr 11 KB) → refresh(started=false, requested=true, qr_ready=true)`。
- **分类漏项（搜「高等代数」只有 1 条）**：两个真实缺陷。
  1. `catalog.upsert_manifest` 用「本次 rows」反向裁剪整个目录，**微信/本地来源并入时会把 1625 条 QQ 群文件删光** → 改为默认纯增量并入，只有 `refresh()` 拿到 QQ 全量清单时才按同来源 `prune_source="QQ群"` 裁剪。
  2. 旧分类「赢家通吃 + 泛词」：`高等代数` 词库含「多项式」，把「第七章勒让德多项式.doc」误判成高等代数，全库该科目仅此 1 条 → 关键词按长度加权 + 科目全名加成，移除泛词；新增**多归属标签**与**别名召回**。实测「高等代数」搜索 **1 → 124 条**，1625 条一条不少。
- **微信入口缺失**：后端早有 WeChatFerry 全套端点，前端却只有「未接入」+ 一大段劝退文字，用户完全找不到入口 → 新增独立「微信登录与群文件采集」页面与一键操作按钮。

### 新增
- **`lib/napcat_setup.py`**：安装自检 / 自动配置 / 可回滚备份。检查运行时、启动脚本、`webui.json`、`onebot11_*.json`（HTTP 是否启用、端口 3000、token）、端口存活；`ensure(fix=True)` 自动修正并写 `state/napcat_setup.json` 报告；`inspect()` 纯只读供自测。
- **`install.bat` 真的管 NapCat 了**：`install_helper.py` 新增 `[1/3] 检测并配置 NapCat`，打印每一项修复 / 待处理 / 提醒、自检报告路径，未运行时可一键拉起；缺运行时给出两种明确安装方式。新增 `tools/setup_napcat.py` + `tools/setup_napcat.bat`（`--check` 只读体检 / `--start` / `--qr` 拉起并等二维码）。
- **多归属主题标签**：`classify_full()` 返回 `(domain, subject, kind, tags)`，一份文件可同时属于多个主题；新增「按主题标签」下钻维度（55 个标签节点，计数之和 5030 > 1625，证明多归属生效）；`catalog.verify_integrity()` 作为完整性门禁，`/api/state` 与界面显示「分类完整 · 无缺项漏项」。
- **别名/相关主题召回**：`config.json` 新增 `classification.aliases`（14 组），搜索词自动扩展，避免同义内容搜不到。
- **分类词库扩充**：科目 23 → 29（新增党团与思政实践、体育与军训、选课与培养、Fortran 与工程计算、LaTeX 与文档排版、自然科学概论、算法与编程实践），领域 7 → 8，资源类型 6 → 8；均基于真实文件名归纳，不制造空类目。
- **`tools/reclassify.py`**：词库升级后原地重算分类，带一次性备份与四道门禁（条目数 / id 集合 / 下载状态 / 完整性），支持 `--dry-run`。
- **`web/wechat.html`**：微信登录与群文件采集完整界面 —— 状态灯（采集开关 / wcferry / RPC / 微信登录 / 监听）、三步闭环（启用能力 → 微信登录检测 → 拉取群清单并勾选监听）、已监听群与已采集计数、能力限制说明。新增 `/api/wechat/wcf/enable|install|login` 与增强的 `status`（`capturing` / `captured` / `saved_rooms` / `login_hint`）。
- **服务端新端点**：`GET|POST /api/napcat/setup`、`POST /api/reclassify`、`GET /wechat`；`/api/diagnose` 增加 NapCat 与微信检查项；`/api/napcat/status` 改为返回完整自检。
- **`tools/test_v3.py`**：真实 HTTP 服务端到端自测 37 项（页面 / 登录 / 安装自检 / 分类召回 / 多归属 / 微信 / 老端点回归）。

### 变更
- `web/login.html` 重写：状态灯改为「NapCat 网关 / 二维码 / 群文件接口」，新增安装自检卡与「一键检测并修复配置」，打开页面时自动拉起未运行的 NapCat；所有文案不再引导用户去任何控制台。
- `web/setup.html` 第 1 步改为「一键检测并修复配置」，删掉 NapCat 官网控制台链接式引导。
- `web/index.html` / `web/app.js`：新增「微信」按钮、左栏微信动态状态；文件列表与预览展示主题标签；统计区显示完整性校验。
- `requirements-optional.txt` 增加 `qrcode[pil]` 作为二维码渲染备用实现。
- `docs/INSTALL.md` / `docs/FEATURES.md` / `README.md` / `docs/DEVLOG.md` / `docs/VERSION_AUDIT.md` 同步本轮修复与验证数据。

### 自测
- `tools/smoke_test.py`：**ALL PASS**（含新增 [16] 分类完整性/召回/多归属/不删条目、[17] NapCat 自检/登录页/微信入口）。
- `tools/test_v3.py`：**37/37 PASS**（真实 HTTP 服务，1625 条真实目录零污染）。
- 真实拉起 NapCat：`napcat_launch.start()` 6.3s 返回 `ok/webui_online/qr_ready`；`/webui` HTTP 200；二维码本页渲染 11 KB；刷新二维码 `requested=true, qr_ready=true, started=false`。
- `tools/verify_release.py`：本地 `dist/` 与 GitHub 直链端到端 7 步全通过（详见本版 Release）。

---

## [v2.9.1] - 2026-11-07

紧急修复：**一键安装器双击报 `'-ExecutionPolicy' is not recognized ...`，解压失败**。v2.9.0 的 Release 资产有此缺陷，请用本版（或 `latest` 直链）重新下载。

### 修复
- **根因 1（cmd 解析）**：旧安装器把 809 字节的 PowerShell 源码内联在 `powershell -NoProfile -ExecutionPolicy Bypass -Command "..."` 里，且命令行内含中文。在 `chcp 65001` 的 cmd 下，多字节字符按 OEM/GBK 解析造成双引号配对错乱、整行被拆断，于是 `-ExecutionPolicy` 被当成独立命令执行。改为把 PS 脚本用 **UTF-16LE + Base64 经 `-EncodedCommand` 传入**：bat 中所有命令行都是纯 ASCII，彻底绕开 cmd 的引号 / 管道 / 多字节解析。
- **根因 2（标记占位符未替换）**：旧 `BAT_HEADER` 里 `$m='__M_P__'+'__M_S__'` 是占位符，`main()` 从未注入真实标记，即使命令能跑通也必然 `marker-not-found`。现由 `main()` 注入并与标记行做一致性自检。
- **附带修复**：`RM_NO_LAUNCH=1` 分支执行完 `:done` 后未终止批处理，会继续把 30 万字节的 base64 payload 当命令执行；所有分支改为 `exit /b` 显式终止。
- **附带加固**：解压改用 .NET `System.IO.Compression`（中文文件名不乱码、可覆盖写入），PowerShell 信息输出改走 `[Console]::Out.WriteLine`（消除 CLIXML 刷屏），解压后校验 `server.py` 存在。

### 新增
- **`tools/verify_release.py`**：发行前端到端验证，7 步链条 —— 下载资产（本地 `dist/` 或 `--from-github` 真实直链）→ SHA256 校验 → **用 cmd 真实执行安装器** → 完整包解压 + `compileall` + `import server` → 在解压目录用隔离 state/端口起**真实 HTTP 服务**并访问 5 个 API + 3 个静态资源 → 校验真实 catalog 零污染。
- `tools/build_installer.py` 新增 `verify_installer()` 构建期静态自检：命令行必须纯 ASCII、必须是 `-EncodedCommand`、载荷必须是纯 base64、PS 标记表达式与标记行一致、内嵌 zip 关键文件齐全且 CRC 正常。

### 文档
- `docs/INSTALL.md` FAQ 增补「旧版安装器解压失败」的处置；`docs/README.md` 工具表补 `verify_release.py`；`RELEASE.md` 同步版本范围。

---

## [v2.9.0] - 2026-11-07

> [!WARNING]
> 本版的一键安装器 `resource-manager-installer.bat` 存在解压失败缺陷（报 `'-ExecutionPolicy' is not recognized...`），已在 **v2.9.1** 修复。请使用 [最新版直链](https://github.com/ericzou090124/ericzou-01/releases/latest/download/resource-manager-installer.bat) 重新下载；本页附件后续已覆盖为修复版，但仍建议直接升级到 v2.9.1。

发行治理：给 GitHub Releases 补齐**可下载资产**与**零基础安装闭环**（持续迭代第 16 轮）。

### 新增
- **`docs/INSTALL.md`**（零基础唯一权威入口）：从「我该下载哪个文件」开始，覆盖准备工作 → 下载 → 双击安装 → 首次配置向导 → 刷新 / 分类 / 显式确认下载 → 全文检索与 AI 问答 → Obsidian 打开知识库 → 启动 / 停止 / 更新 / 卸载 → 10 条常见问题 → 校验和 → macOS / Linux，形成完整闭环。
- **`tools/build_release_assets.py`**：可复现地生成 3 个 Release 资产到 `dist/`（`resource-manager-installer.bat` 一键自解压安装器、`resource-manager-full.zip` 仓库全部内容、`SHA256SUMS.txt`），zip 内注入 `START_HERE.txt` / `VERSION.txt`，构建后自动校验关键文件与 CRC。复用 `build_installer.collect()` 的排除规则，**绝不打包 `state/` / 密钥**。
- **Release 可下载资产**：此前最新版 Release 附件为空（只有 v1.2.x 有旧包），现在最新版提供 3 个资产，且使用**稳定文件名**，因此 `releases/latest/download/...` 直链永远指向最新版。
- **每个 Release 正文都带安装闭环**：下载入口表 + 3 步速通 + 完整使用闭环 + 教程链接；最新版额外附「展开版使用指南」折叠块（准备 / 安装 / 向导 / 闭环 / 排障），不跳链接也能照做。
- **README 顶部下载区**：`[!TIP]` 三步速通 + 安装器 / 完整包 / 教程三条直链 + License 徽章；FAQ 新增首问「我该下载哪个文件」。

### 变更
- `tools/sync_github_releases.py`：`FOOTER` 重写为统一下载入口与安装闭环；`latest` 由硬编码改为按版本号自动推断；新增 `--assets-dir dist` 幂等上传资产（同名先删后传）。
- 根目录 `resource-manager-installer.bat` 重新生成，纳入本轮所有文档与 `LICENSE`；`.gitignore` 忽略 `dist/`。
- `docs/README.md` / `docs/RELEASE.md` 索引与存档说明同步到 v2.9.0。

### 文档
- 之前散落的 `新手必读.txt` / `docs/新手上手指南.md` / `docs/GUIDE.md` 保留作为补充，`INSTALL.md` 作为统一入口，避免小白在文档间迷路。

---

## [v2.8.0] - 2026-11-07

仓库治理：主页工程化重写 + 全版本可用性审计 + 历史补丁标签 + 功能文档（持续迭代第 15 轮）。

### 新增
- **主页重写** `README.md`：参考 [workbuddy2api-panel](https://github.com/linguo2625469/workbuddy2api-panel) 的工程化 README 设计，采用「徽章 + 定位 tagline + 表格化核心能力 + Mermaid 架构图 + `<details>` 折叠块 + 配置速查表 + API 端点表 + FAQ + 关键断言↔代码出处索引」结构；重点展开**微信群文件监听采集**与**群文件三级自动分类**两个功能章节。
- **`docs/FEATURES.md`**：两个新增功能的完整实现文档（微信方案选型与边界、消息四层过滤规则、群白名单状态机、端点与配置表；分类打分算法、词库规模、实测样例、自定义词库、结果流向、代码索引）。
- **`tools/version_audit.py`**：全 tag 可用性审计工具。逐个 tag 检出到隔离临时目录，执行归档完整性 / 配置解析 / 全量编译 / 模块导入 / 核心链路 / 群文件分类 / 微信适配器 / 路由完整性 / 前端语法 / 自带自测共 10 类检测，生成 `docs/VERSION_AUDIT.md`。
- **`tools/fix_legacy_tag.py`**：为历史缺陷版本生成 `-p1` 补丁标签，**不改写、不移动任何原 tag**。
- **`docs/VERSION_AUDIT.md`**：全版本审计报告（自动生成）。
- **`docs/README.md` / `docs/RELEASE.md` 重写**：文档索引补齐新文档；存档说明从 v1.2.3 更新到 v2.8.0，含完整版本记录、新增功能验收项与已知限制。

### 修复
- **历史版本空问题 `NameError` 补丁**：审计发现 `v1.3.0` ~ `v1.6.0` 的 `ai.answer("")` 在 `f` 定义前引用 `scope=f`（主线 v1.7.0 已修）。生成 `v1.3.0-p1` / `v1.4.0-p1` / `v1.5.0-p1` / `v1.6.0-p1` 四个只含最小修复的补丁标签，全部通过全项检测；原 tag 保留以便历史回溯。
- **群文件分类领域误判**：`生活与办事` 词库中的泛化词 `指南`（及 `活动`、`校园`）会把 `C语言程序设计上机指南.txt` 误判为「生活与办事」。改为具体短语（`入学指南` / `办事指南` / `新生指南` / `报到指南` 等），修复后归入「学习」，同时保持「宿舍水电缴费指南」「新生入学指南」仍归「生活与办事」。`smoke_test` 新增 `[15]` 回归断言锁住三类领域不串味。

### 变更
- **GitHub 仓库描述与 topics** 由占位文字「写点东西」改为项目定位，并补充 13 个检索关键词；**GitHub Releases 覆盖全部 27 个标签**（此前仅 v1.2.0 ~ v1.2.3 四个）：新建 23 + 更新 4，`v2.8.0` 标记为 latest。
- 新增 **`tools/sync_github_releases.py`**：幂等同步仓库元信息与全部 Releases，正文取自 `CHANGELOG.md`，不落盘凭据。
- **主页渲染修正**：去掉 `<div align="center">` 避免 CommonMark HTML block 歧义；用 GitHub 官方 GFM 渲染 API 实测 H1/H2、表格、徽章、折叠块、警示块、Mermaid 全部正确。
- `config.json` 词库变更会在下次「刷新来源」时重新归类（保留 `downloaded / note / asset / summary` 状态）。

### 验证
- `python tools/smoke_test.py` → **16 项 ALL PASS**。
- `python tools/version_audit.py` → **27 个标签全部覆盖**：23 PASS / 4 KNOWN（已提供补丁）/ **0 未修复失败**，退出码 0；`v2.8.0` 全项 PASS。
- README Markdown 结构校验：代码围栏、折叠块、表格、相对链接全部配对且无失效链接。

## [v2.7.0] - 2026-11-07

HTTP 集成自测：锁定 API 契约（持续迭代第 14 轮）。

### 新增
- `tools/smoke_test.py` 新增 `[14]` 集成用例：在**隔离的临时 STATE + vault** 中起一个真实 `ThreadingHTTPServer`（复用真实 `qq_manifest.json` 走 snapshot 模式），依次请求 `/api/health`、`/api/diagnose`、`/api/tree`、`/api/files`、`/api/state`，断言均 `ok` 且返回结构正确。直连 127.0.0.1（绕开沙箱代理），用守护线程 + `shutdown` 干净收尾，**不污染真实 state/catalog/index**。
- 自此自测分两层：单元层（mock 依赖，快）+ 集成层（真起服务打端点），回归覆盖从函数到 HTTP 全链路。

### 验证
- 实跑：`[14] 集成自测通过：health/diagnose/tree/files/state 均 ok（docs=1625, files_items=5）`；全程真实 catalog 仍 1625 条、未被污染。

## [v2.6.0] - 2026-11-07

前端「系统诊断」面板（持续迭代第 13 轮，完成 v2.4.0 的诊断端点闭环）。

### 新增
- **顶栏「系统诊断」按钮**：点击弹出模态框，调用 `GET /api/diagnose`，展示配置状态（正常/错误数）、来源模式、QQ 在线状态、索引篇数、Obsidian 库路径，以及「错误清单」与「提醒清单」（红/黄配色）。
- 错误与提醒均经 `esc()` 转义后渲染，避免配置文本注入前端 HTML。

### 验证
- 实机启动 server：`/` 含 `id="btn-diagnose"`、`/app.js` 含对应 `onclick` 处理器、`/style.css` 含 `.diag/.ok/.bad/.warn` 样式；`/api/diagnose` 返回 `ok=true`；`node --check web/app.js` 通过。

## [v2.5.0] - 2026-11-07

下载失败重试与退避（持续迭代第 12 轮）。

### 新增
- **`_fetch_with_retry`**：把「获取直链 + 落盘」包成有界指数退避重试（默认 3 次，间隔 0.5s/1s/2s 上限 3s），吸收 QQ OneBot 的瞬时超时/抖动/空结果。重试次数可由 `RM_DOWNLOAD_RETRIES` 环境变量调整。单条失败不再连累整批——其余条目照常下载。
- **永久错误不重试**：`fetch_url` 返回空（提示「file_id 可能已失效」）属永久失效，立即抛出、不浪费重试配额。

### 验证
- `tools/smoke_test.py` 新增 `[12]`（瞬时失败 2 次后第 3 次成功，断言 fetch 被调用 3 次）与 `[13]`（永久「已失效」仅调用 1 次不重试）。

## [v2.4.0] - 2026-11-07

启动期配置自检 + 诊断端点（持续迭代第 11 轮）。

### 新增
- **`lib/config_validate.py`**：启动期集中校验配置，把「配置问题」暴露成人类可读的清单，而不是在请求途中 KeyError 崩溃。检查项：vault 路径、QQ 群 `qq_group` 是否纯数字、下载白名单 `allowed_ext` 非空且带点、AI provider/endpoint、单次下载上限、host/port 合法性。仅报告、不改写配置。
- **`server.main()` 启动自检**：打印配置错误（✗）与提醒（!），全绿则提示「配置自检通过」。
- **`GET /api/diagnose`**：返回 `{ok, errors, warnings, mode, qq_online, index_docs, vault}`，供前端「系统诊断」面板与远程排障使用。

### 验证
- `tools/smoke_test.py` 新增 `[11]`：当前配置 `ok=True`；构造非法配置（port=0 / allowed_ext=[] / 非法群号）后 `validate()` 正确报出 3 条错误。
- 实机启动 server 并请求 `/api/diagnose`，返回 `ok=true, mode=snapshot, index_docs=1625`，自检链路连通。

## [v2.3.0] - 2026-11-07

问答检索退化路径 bug 修复（持续迭代第 10 轮）。

### 修复（正确性 bug）
- **FTS 未命中时的退化路径误报「未找到」**：`ai.answer()` 在 FTS 无命中、但关键词命中池内有结果时，原代码重建的 `hits_pool` 只带了 `item_id` 与空 `body`，丢弃了 `title`/`meta`；导致后续 `corpus` 为空、`valid2` 恒空，最终即使确有命中也返回「授权可见的资料中没有检索到相关信息」。现已为退化命中补全 `title`/`meta`（取自 `_hay(x)`），corpus/valid2 正常，命中可正确返回。
- 清理 `ai.py` 中未使用的死代码 `by_id`（命中后从未被引用）。

### 测试加固（防止回归与副作用）
- `tools/smoke_test.py` 新增 `[10]`：monkeypatch `index.search` 模拟 FTS 全 miss 但 `query_terms` 含真实存在的词（「复变」），断言 `ai.answer(fast=True)` 仍 `found=True`，锁住本次修复。
- **修复测试副作用**：`[9]` 下载测试原本会因 `download.run` 成功而调用 `catalog.save` 把 2 条假目录写回真实 `state/catalog.json`，已通过 patch `catalog.save` 为 no-op 杜绝；并补回此前被该副作用污染的 `catalog.json`（从 `qq_manifest.json` 快照重建 1625 条，仅 1 个遗留 body 被重新标记为已下载）。

## [v2.2.0] - 2026-11-07

下载流水线性能修复与并发入库（持续迭代第 9 轮）。

### 修复（性能 bug）
- **下载后不再全量重建索引**：`download.run()` 原本在每批下载后调用 `index.rebuild(cat)`（O(n) 全量重建 FTS），与早期 `refresh` 同样的瓶颈。改为 `index.sync(cat)`：只重算本批变化的条目，长期运行后开销随「未变化条目」比例下降（实测单批下载后 sync 远快于 rebuild）。闸门（confirm / 上限 / 离线锁定）完全不变。

### 性能
- **下载单批内并发**：拉取与抽取是 I/O 密集型，单批内用有界线程池（`min(RM_DOWNLOAD_WORKERS=4, 批大小)`）并行下载；设 `RM_DOWNLOAD_WORKERS=1` 可强制串行。任意线程异常整体降级回串行，保证不丢数据、不半途而废。
- **`precheck` 一次性构建 id→item 映射**：替代原先「每个 id 各做一次 O(n) 线性 `by_id` 扫描」，批越大收益越明显，避免重复遍历 1625 条目录。

### 验证
- `tools/smoke_test.py` 新增用例 `[9]`：monkeypatch 下载依赖，断言 `download.run` 成功 2 条、且仅调用 `sync`（rebuild 调用 0 次）、条目原地标记为已下载；并行路径（`RM_DOWNLOAD_WORKERS=4`）正常返回。
- 真实 catalog 复测 `precheck`：已下载 id 被正确拒绝、无效 id 优雅报错；`import server` 正常。

## [v2.1.0] - 2026-11-07

索引维护与同步加速（持续迭代第 8 轮，候选 D 深化）。

### 新增
- **`index.optimize()`**：执行 `ANALYZE` + `VACUUM` 回收碎片；`tools/smoke_test` 实测库体积 3.46MB → 2.68MB（节省 ~774KB）。
- **`index.db_size()`**：返回索引库当前字节数，供维护端点展示。
- **`POST /api/maintain`**：触发 `index.optimize()` 并返回维护前后体积，供前端「维护」按钮调用。
- **基准工具 `tools/bench.py`**：量化 `rebuild` vs `sync` 耗时与一致性，断言 sync 结果与 rebuild 完全一致（1625 条）。

### 性能
- **`sync()` 两阶段指纹加速**：`idx_meta` schema 扩展为 `(item_id, csig, bstat)`。第一阶段仅比对元数据指纹 `csig`（O(1) 哈希，无磁盘 I/O）跳过「元数据未变」的条目；第二阶段仅对 `bstat`（size:mtime_ns）变化的条目重读正文。实测 `sync(无变化)` 约 1503ms（rebuild 约 2596ms），逻辑正确无回归。
- **旧 schema 兼容迁移**：`_new_connection()` 探测 `idx_meta` 是否含 `csig`，缺失则 DROP/重建，老用户升级后索引自动修复。

### 变更
- `sync()` 不再对每条都 `stat` 正文文件，未变化的条目完全跳过（不 stat、不读正文），长期运行后刷新开销随「未变化条目」比例下降。

## [v2.0.0] - 2026-11-07

前端：统一搜索框 + 命中高亮（持续迭代第 7 轮，候选 A）。

### 新增
- **搜索命中高亮**：`web/app.js` 新增 `hl()`——先转义防 XSS，再按查询词（CJK 整串 / 拉丁按空白切词）不区分大小写包裹 `<mark>`；文件列表的「文件名」与「摘要」命中处高亮。`web/style.css` 增加 `mark` 样式。
- **搜索框「问 AI」按钮**：搜索框右侧增加「问 AI」，一键把当前查询连同**当前浏览范围**交给 AI 助手回答，无需复制粘贴；搜索与 AI 检索共用同一范围上下文。

### 安全
- 高亮严格先 `esc()` 转义再包裹 `<mark>`，不对用户输入与文件名做裸 HTML 注入；查询词中的正则特殊字符先转义，避免 ReDoS / 注入。

### 验证
- `node --check web/app.js` 通过；服务实测 `/`、`/app.js`、`/style.css` 均返回含新标记的内容。

## [v1.9.0] - 2026-11-07

微信监听群清单持久化 + 发现端点（持续迭代第 6 轮，GitHub WeChatFerry 拓展补全）。

### 新增
- **监听群清单持久化**：`lib/wechat_wcf.py` 新增 `load_rooms` / `save_rooms`（存于 `state/wechat_rooms.json`，已 gitignore），记住用户上次选择的群，重启后无需重选。
- **群发现端点** `GET /api/wechat/wcf/rooms` 改走 `get_rooms(cfg)`，仅 available+login 时返回群列表。
- **保存端点** `POST /api/wechat/wcf/rooms/save`：前端发现群后保存监听清单。

### 变更（安全）
- `start_capture` 不再「空 rooms = 监听全部群」。改为：请求传 rooms 优先，否则回退到已保存清单；**两者皆空则明确报错要求先选择群**，避免误采集无关群文件。

### 文档
- `tools/smoke_test.py` 增加群清单持久化往返 + `get_rooms` 结构断言。

## [v1.8.0] - 2026-11-07

刷新来源改用增量同步（持续迭代第 5 轮）。

### 变更
- `server.refresh()`（启动刷新 + `POST /api/refresh`）由 `index.rebuild` 改为 `index.sync`：刷新来源后只重算变化的条目；首次运行 `idx_meta` 为空时等效全量重建，行为与旧 `rebuild` 一致。
- `POST /api/reindex` 保留为**显式全量重建**（用户主动「重建索引」按钮，例如改了分词/规则后整体重算），不动。

### 影响
- 日常「刷新来源」不再每次全量重建 1625 文档索引，启动与刷新更快；其余全量重建语义保持。

## [v1.7.0] - 2026-11-07

Bug 修复 + LLM 健壮性（持续迭代第 4 轮，自测驱动）。

### 修复
- **`ai.answer("")` 崩溃（NameError）**：空问题分支在 `f` 定义前就引用 `scope=f`，导致每次空 `?q=` 抛异常。已将 `cfg` 提前，空问题改为返回 `scope=_scope_from_path(scope)`，不再崩。
- **LLM 代理失效（外部模型在代理网内无法出网）**：原 `lib/llm.py` 用 `build_opener(ProxyHandler({}))` 强制清空代理，导致任何外部 OpenAI 兼容接口在必须经由代理出网的环境里直接失败。改为按地址区分：本地地址（`127.0.0.1`/`localhost`）直连，外部地址沿用环境变量代理。

### 优化
- **LLM 调用加退避重试**：`chat`/`test` 对超时、连接中断、5xx 等瞬时错误重试 2 次（0.5s/1s 指数退避），4xx 确定性错误不重试，避免偶发抖动直接答非所问。
- 答案长度上限回归 `max_answer_chars`（原 `×3` 会突破配置上限）。

### 文档
- `tools/smoke_test.py` 增加空问题不崩溃、LLM 代理策略两项断言。

## [v1.6.0] - 2026-11-07

索引增量同步 + 回归自测（持续迭代第 3 轮）。消除 REVIEW.md 性能瓶颈 #4（每次捕获落库都全量重建索引）。

### 优化
- **索引增量同步 `index.sync(cat)`**：以「元数据 + 正文文件 stat」的廉价指纹（`idx_meta` 副表）判定变化，仅对新增 / 删除 / 变更的条目做增删改，不再每次整表 `DELETE` 后全量重插。首次运行 `idx_meta` 为空时等效全量构建，与 `rebuild` 行为一致。
- **微信捕获落库改用 `sync`**：`wechat_flush` 原先每次防抖落库都调 `index.rebuild`（1625+ 文档全量重算），现改为增量同步——只有真正变化的条目参与重算，`rebuild` 保留给「刷新」等需整体重算的场景。

### 新增
- **回归自测 `tools/smoke_test.py`**：覆盖 lib 全模块导入、rebuild/sync 增量一致性、微信适配器默认安全降级、可选 LLM 最小调用；退出码即回归信号，供后续持续迭代防回归。

### 文档
- 重建自解压安装器（58 文件，含 `lib/wechat_wcf.py` 与 `tools/smoke_test.py`）。

## [v1.5.0] - 2026-11-07

微信源拓展（持续迭代第 2 轮，GitHub 方案集成）。检索 GitHub 成熟方案后选用 **WeChatFerry（PyPI: `wcferry`）** 作为微信接入技术路径，并落地为可选、默认关闭、安全降级的适配器。

### 新增
- **微信监听式适配器** `lib/wechat_wcf.py`：基于 WeChatFerry 注入本机微信 3.9.x 暴露的本地 RPC，以**监听式**捕获指定群的文件/附件消息（解析 appmsg XML `<type>∈{5,6,8}`），产出与 QQ 适配器等构的 row 字典，汇入同一 catalog/index/vault 流水线。
- **服务端端点**：`GET /api/wechat/wcf/status`、`GET /api/wechat/wcf/rooms`、`POST /api/wechat/wcf/capture/start`、`POST /api/wechat/wcf/capture/stop`；`/api/state` 增加 `wechat.wcf` 子状态与 `capturing` 标记。捕获采用 5s 防抖缓冲（`wechat_on_row` → `wechat_flush`），落库后自动 `upsert_manifest → save → rebuild → build_outlines`。
- **配置项** `sources.wechat.wcf`：`{enabled,host,port,note}`，默认 `enabled=false`。

### 安全与降级
- **绝不读取加密聊天库**：仅监听用户显式指定群、且为文件类消息；与 QQ 的全目录遍历式不同，微信为事件驱动监听。
- **未安装 `wcferry` / 未登录微信 / 未开启**：端点与状态一律 `ok:false` + 明确可读原因，不抛错、不阻断主程序；主程序零新增硬依赖。
- `available()` 仅尝试 `import wcferry`，失败即视为不可用，不影响 QQ / Web / AI 任何既有功能。

### 文档
- `config.json` 增加 `wcf` 块与启用说明；`docs/REVIEW.md` 路线图同步。

## [v1.4.0] - 2026-11-07

性能与检索精度优化（持续迭代第 1 轮）。核心功能零新增硬依赖，所有增强均为可选/优雅降级。

### 新增
- **可选中文分词（jieba）**：`index.query_terms` 默认用 jieba 切词（如「常微分方程数值解讲义」→ 微分方程/数值/讲义，而非 8 个噪声 trigram），显著提升检索词精度与召回纯净度；未安装 jieba 时自动回退到滑动 3-gram，功能不受影响。可用环境变量 `RM_NO_JIEBA=1` 强制关闭。已写入 `requirements-optional.txt`。
- **系统审查文档** `docs/REVIEW.md`：逐模块评估、性能瓶颈、可优化方向与后续路线图（本迭代的依据）。

### 优化
- **`catalog.load` 加 mtime 缓存**：文件未变化时直接命中内存，避免每个请求重复 `json.loads`（1600+ 条目）。`save()` 自动失效缓存，一致性不受影响。
- **`index` 连接/计数缓存**：FTS5 只读连接按线程（`threading.local`）复用，不再每次检索新建/关闭 SQLite 连接；`count()` 结果内存缓存，`rebuild` 时失效。写路径（`rebuild`）仍用独立连接并关闭，互不污染。
- **`ai.answer` 预计算 hay**：每个候选的 9 字段检索串只拼接一次，避免打分循环重复计算。

### 文档
- `requirements-optional.txt` 补 jieba 说明。

## [v1.3.0] - 2026-11-07

让 AI 检索按科目/范围收敛、分类检索更细，解决「问高等代数却答复变函数」「分类太粗别人用不起来」两类反馈。

### 修复

- **AI 答非所问（跨科目串味）**：原 `ai.answer()` 只在「有哪些 / 未下载」这类列举性问题上做科目/类型识别，内容型问题走全局关键词检索，会把别的科目的资料塞进来（例如问「高等代数考试内容」却返回「复变函数」资料）。现改为**所有问题都先识别科目/领域/类型**，并把检索候选集严格限定在该范围内再排序；范围为空时如实说明「该科目仅元数据，无法作答」，不再臆造或串科目。
- **分类错挂**：`复变函数` 系列资料此前因文件名含「积分」被误挂到「高等数学」。现已新增「复变函数与积分变换」「高等代数」「数学分析」「离散数学」「数值分析」「运筹学」等科目，并把专精度高的科目排在「高等数学」之前按分值匹配——复变函数不再混入高数。

### 新增

- **浏览范围自动成为 AI 检索范围**：前端把当前所在的「领域 › 科目 › 类型」路径随提问一起发给后端，AI 只在该范围内作答，并在回答末尾标注「范围 X」。
- **类型筛选 chips**：文件区上方新增筛选条（全部 / 试卷与解析 / 习题作业 / 课件资源 / 上课笔记 / 实验代码 / 指南说明），点击即得「某科目下的试卷/课件/笔记」等细分视图；切换分类或搜索时自动重置。
- **类型标签中文化、更细**：`真题试卷→试卷与解析`、`课件教材→课件资源`、`笔记总结→上课笔记`，并扩充关键词，使「其他资料」占比从高 35% 降到约 30%，检索颗粒度更可用。
- **接口扩展**：`GET /api/ask` 支持 `scope` 参数（当前浏览路径）；`GET /api/files` 支持 `kind` 参数按类型过滤。

## [v1.2.3] - 2026-11-07

修复「install.bat 双击后命令行闪退」与「扫码登录后页面加载失败（ERR_CONNECTION_REFUSED）」两个新手高频卡点，并补齐若干易崩环节。

### 修复

- **点击 install.bat / start.bat 弹出命令行后直接闪退**：根因是纯 Python 助手在非交互环境下 `input()` 抛出 `EOFError` 没有任何兜底，加上 `.bat` 没有 `pause`，异常一冒出来窗口就关了。给所有 `input()` 调用包上 `safe_input()`（捕获 `EOFError`/`KeyboardInterrupt` 返回默认值），并在 `.bat` 末尾加 `pause` 与退出码提示，再也不会“闪一下就没”。
- **扫码成功跳转主界面时页面加载失败**：根因是本地服务只是启动器（install/start.bat）的子进程，用户关掉启动窗口、或启动窗口因异常退出，服务跟着一起死，页面 `/` 请求 8787 端口时已是 `ERR_CONNECTION_REFUSED`。改为**服务以独立控制台窗口（Windows `CREATE_NEW_CONSOLE`）运行**——关闭启动器窗口不影响服务；新增共用模块 `tools/launcher.py` 统一负责「探活 / 端口检测 / 独立窗口拉起」。
- **登录页跳转前先确认服务可达**：`web/login.html` 的 `goHome()` 在跳转 `/` 前先 `fetch('/api/health')`，最多重试 25 次（约 20 秒）；仍不可达时显示「点此打开资源管理器」的可点链接与明确提示，而不是硬跳到一个死页。
- **`find_root()` 全盘遍历卡死**：原实现用 `os.walk` 从分区根递归，在部分机器上会长时间无响应。改为**只向上爬祖先目录、最多 5 层**定位 `server.py`，找不到时给友好中文提示（「请先解压整个文件夹再运行」），不再遍历整盘。
- **`.bat` 健壮性收尾**：`install.bat`/`start.bat`/`一键登录.bat`/`tools/start_napcat.bat` 全部为纯 ASCII 启动器，`python` 缺失自动回退 `py`，找不到 `server.py` 时由 Python 助手优雅提示而非抛 traceback；新增 `tools/stop.bat` 一键停止 8787 服务。
- **所有命令行工具（`open_login.py`/`napcat_ctl.py`）加 `if __name__=='__main__': try/except` 兜底**，任何异常都打印可截图信息并 `input` 暂停，不再闪退。
- **自测发现并修复：`/api/qqlogin/restore` 在 NapCat 未运行时卡住 20+ 秒**：原实现无条件轮询 `qq.online()` 并 `sleep(1.5)×14`，即使 OneBot 端口根本没监听也会空等 21 秒，页面看起来像卡死。新增 `lib/qq.reachable()` 端口探活，NapCat 没运行时立即返回「请先启动 NapCat」的可操作提示；已运行但未就绪时最多等约 8 秒。
- **二次热修（同版本 v1.2.3 重新发布）—「在压缩包里直接双击 .bat 报找不到 tools/ 文件」**：根因是用户在资源管理器里**直接打开 zip 并双击里面的 `install.bat`**，Windows 只会把那一个 `.bat` 抽到临时目录运行，不会带上 `tools/` 等文件，于是 Python 找不到 `install_helper.py` 报 `can't open file`。修复方式：`install.bat`/`start.bat`/`一键登录.bat` 改为**先稳健探测 helper 位置**（`tools\` 与同名文件），找不到时打印一眼就懂的英文指引（提示「先完整解压再运行」）并安全退出 `exit /b 2`，不再甩 Python 报错；同时移除会导致 cmd 解析错误（`此时不应有 .`）的 `..\` 路径候选与未转义括号。另新增 `新手必读.txt`（UTF-8 中文零配置上手指南），`.bat` 报错时指引用户阅读。各 helper 的 `find_root()` 也增加「向下一层兜底」以兼容解压时多套一层文件夹的情况。

### 新增

- `tools/launcher.py`：统一的本地服务启动/探活模块（被 install/start 共用），服务以独立窗口运行。
- `tools/stop.bat`：双击即停止 8787 本地服务。
- **自解压安装器 `resource-manager-installer.bat`（根治“解压后才能用”的手动操作痛点）**：`tools/build_installer.py` 把整个程序（git archive，自动排除发布脚本）以 base64 内嵌进一个纯 ASCII 的 `.bat`。用户**直接双击它即可**——无论在压缩包预览里双击、还是先解压再双击，它都会自动解压到 `C:\Users\<你>\resource-manager`、检查 Python、装好可选增强、启动服务、打开浏览器，**全程无需手动解压**。中文提示通过 base64(UTF-16LE) 内嵌、PowerShell 解码弹窗，彻底摆脱 GBK/UTF-8 代码页乱码。GitHub Release 主附件改为该安装器。

## [v1.2.2] - 2026-11-07

修复登录页「无法连接 NapCat WebUI」相关的一连串问题，并补齐自测发现的其它易错环节。

### 修复

- **登录页直接报原始 Python 异常**：`lib/qqlogin.status()` 在 WebUI 连不上时把 `URLError: <urlopen error [WinError 10061] ...>` 这类原始异常塞进页面提示，用户看到的是一堆技术报错。改为按错误性质给出可操作指引，并新增 `need_start` 标记；连接类错误（端口无响应 / 超时 / 拒绝）统一提示「NapCat 未运行，点启动按钮或打开控制台」。
- **NapCat 没运行时没有任何恢复手段**：登录页 / 主界面离线提示都只能干瞪眼。新增「启动 NapCat」按钮（登录页 `web/login.html`、主界面 `web/app.js` 离线提示），点击后由后端 `lib/napcat_launch.start()` 自动定位 NapCat 运行时（`napcat.bat`，兼容 OmniQQ-MCP 部署路径）并以独立进程拉起，最多等待 40 秒让 WebUI 端口就绪，页面自动刷新出二维码。
- **新增接口** `GET /api/napcat/status`、`POST /api/napcat/start`，以及命令行工具 `tools/napcat_ctl.py` + `tools/start_napcat.bat` / `tools/start_napcat.sh`（双击即可手动拉起 NapCat）。
- **自测补强（其它易错环节）**：
  - `lib/napcat_launch` 只在用户显式触发时启动，不读不写任何令牌；启动用 `DETACHED_PROCESS` 脱离父控制台，关掉资源管理器也不会带走 NapCat。
  - 登录页轮询在 `need_start` 变 false（WebUI 恢复）后自动隐藏「启动 NapCat」按钮，二维码正常显示。

### 新增

- `lib/napcat_launch.py`：定位 / 探活 / 拉起 NapCat 的独立模块。
- `web/login.html`：新增「启动 NapCat」按钮与更清晰的离线指引文案。
- `web/app.js`：主界面离线提示新增「启动 NapCat」按钮，点击后自动拉起并延时刷新来源。

## [v1.2.1] - 2026-11-07

修复 v1.2.0 Release 压缩包「双击 install.bat 装不上」的问题。

### 修复

- **install.bat 从压缩包内直接运行找不到 server.py / requirements-optional.txt**：
  助手脚本会递归定位 `server.py`（兼容解压后多一层文件夹），找不到时给出友好中文提示——「请先把整个压缩包解压到一个文件夹，再双击里面的 install.bat，不要在压缩包里直接双击运行」。
- **install.bat 启动后中文行乱码（`♦地址:` 未识别）**：根因是 `.bat` 里直接写中文会被 `cmd.exe` 多字节边界截断/误读；改为 `.bat` 只做纯 ASCII 启动器，中文提示全部移到 Python 助手（`tools/install_helper.py`、`tools/start_helper.py`），由 Python 以 UTF-8 正确输出。
- **可选增强装失败会中断启动**：可选依赖改为「能装就装，装不上只提示、不中断」，核心功能照常运行（PDF 只登记元数据等降级行为）。
- **增强健壮性**：`python` 缺失时自动回退 `py`；`start.bat` / `一键登录.bat` 同样改为 ASCII 启动器 + Python 助手；启动后自动打开浏览器界面。

### 变更

- 发布用压缩包**不再带 `resource-manager-vX.Y.Z/` 顶层前缀**，解压后文件就在所选文件夹根目录，`install.bat` 与 `server.py` 同级，从根源上避免「解压多一层 / 压缩包内运行」导致的找不到文件。
- 根目录 `新手必读.txt` 顶部新增醒目提示：必须先解压整个文件夹、再运行 install.bat。

## [v1.2.0] - 2026-11-06

面向**零配置新手**：让第一次用、从没配置过的人也能在不懂原理的情况下轻松跑起来。

### 新增

- **首次配置向导** `web/setup.html` + `GET /api/setup` / `POST /api/setup/config` / `POST /api/setup/done` / `GET /api/qq/groups`：首次打开主界面会弹出横幅，进入向导后只需 2 步——① 安装并登录 NapCat（含官网下载链接与控制台地址）；② 在向导里「自动列出我的群」勾选或手动填群号，保存即写入 `config.json`。
- **一键安装脚本** `install.bat`（Windows）/ `install.sh`（Mac·Linux）：检查 Python、按需安装可选增强（PyMuPDF / OpenCV）、自动启动服务并打开界面。
- **依赖说明** `requirements.txt`（核心零依赖）+ `requirements-optional.txt`（可选增强）。
- **新手文档** `docs/新手上手指南.md`：纯图文、不用懂原理的 3 步上手；仓库根目录新增 `新手必读.txt` 给压缩包用户。
- `lib/qq.py` 新增 `list_groups()`：通过 OneBot `get_group_list` 自动列出当前 QQ 加入的群，供向导勾选。
- `lib/config.py` 新增 `save_qq_groups()` / `setup_done()` / `mark_setup_done()`：原子写盘并同步内存。

### 文档

- `README.md` 顶部新增「🚀 第一次用？3 步上手」速览框，并链接新手上手指南。
- `RELEASE.md` 增加 v1.2.0 版本记录与「给第一次使用的人」说明。

## [v1.1.0] - 2026-11-06

QQ 网页一键登录：**不再往桌面生成二维码图片**，扫码后自动恢复在线下载。

### 新增

- `lib/qqlogin.py`：适配本机 NapCat WebUI（默认 `127.0.0.1:6099`）。用 `SHA256(token + ".napcat")` 换会话凭证，读取实时二维码内容、扫码阶段、已保存账号与 OneBot 状态；二维码由本机 OpenCV 渲染，缺失时回落到 NapCat 自带缓存图。
- `web/login.html`：网页扫码登录页。实时二维码、过期自动换新、手动「刷新二维码」、已保存凭证可「一键快速登录」免扫码、扫码后自动等待接口就绪并刷新来源、成功 3 秒跳回主界面。
- `tools/open_login.py` + `一键登录.bat`：双击即确保服务在跑并打开登录页；主界面右上角新增「QQ 登录」按钮，离线时高亮并在侧栏提示。
- 服务端 5 个端点：`GET /login`、`GET /api/qqlogin/status`、`POST /api/qqlogin/refresh` / `quick` / `restore`。`restore` 会等 OneBot 3000 就绪后自动执行刷新来源并解锁下载。

### 变更

- 恢复在线不再依赖助手生成桌面图片，也不需要用户手动点「刷新来源」（手动入口仍保留在右上角）。
- 隐私收紧：WebUI token 只在本机读取、会话凭证只在进程内存；接口只向页面返回二维码版本标识（`qr_key`），**不下发登录链接原文**；二维码不经任何第三方服务。
- 未扫码时 `restore` 明确提示「请先扫码并确认」，不再误报「QQ 已登录」。

### 修复

- `/api/health` 在 QQ 离线时每次实时探测 OneBot，稳定耗时约 2 秒 → 改用请求开头 `_sync_source()` 已实时同步的状态缓存，健康检查降到约 5 ms。
- `tools/open_login.py` 原用 2 秒超时探活，恰好被上面这个 2 秒卡住，误判「服务未运行」并尝试再起一个实例 → 超时放宽到 6 秒并重试，同时增加 TCP 端口监听兜底：端口已在监听时直接打开登录页，绝不重复启动服务。

### 文档

- 根目录 `README.md` 新增「QQ 一键登录」章节、API 与目录结构；`GUIDE.md` 更新离线恢复叙述；`VERIFICATION.md` 追加登录链路验证并修正过时的 GitHub / 二维码结论；`RELEASE.md` 补版本与验收项。

## [v1.0.1] - 2026-11-06

文档补全与运行中稳定性收尾。

### 新增

- `docs/DEVLOG.md`：按时间顺序的开发日志（决策、故障、修复全过程）。
- `docs/GUIDE.md`：项目通读式说明文字（背景、使用旅程、防臆造机制、微信限制、隐私安全）。
- `docs/CHANGELOG.md`、`docs/README.md`：版本日志与文档索引。

### 修复

- QQ 在运行中途掉线时界面仍显示「在线」 → 每次请求实时探活，掉线自动收紧为离线快照并锁定下载；恢复需显式点「刷新来源」。
- 离线快照回落没有提示文案 → `errors` 补充「下载已锁定，点『刷新来源』恢复在线」。
- `/api/files` 的 `total` 返回的是 `limit` 截断后的条数，节点超过 200 份时界面把「共 826 份」错显示成「共 200 份」 → `catalog.query(..., with_total=True)` 返回匹配总数，`/api/files` 增加 `total / shown / truncated`，截断时界面明确提示「当前显示前 N 份，可继续下钻缩小范围」。
- 离线原因与「下载已锁定、点刷新来源恢复」只在点刷新时闪一次 toast，用户平时看不到 → 侧栏来源区常驻醒目警告条，实时展示 `source.errors[0]`。

### 文档

- 根目录 `README.md`、`docs/RELEASE.md`、`docs/VERIFICATION.md` 补齐新文档入口、验收导读与掉线状态说明。

## [v1.0.0] - 2026-11-06

首次交付，标签 `v1.0.0`，提交 `52d728a`（实现）+ `ce184cf`（存档文档）。

### 新增

- 新建统一资源库 `桌面/资源管理/`，同时是一个独立 Obsidian 新库，不影响原有资料库。
- QQ 群文件只读接入：NapCat OneBot 11 递归遍历三群目录，实时 1641 条 / 去重 1625 条 / 12.73 GB，刷新阶段不下载任何文件内容。
- 三级分类体系 `领域 → 科目/主题 → 资源类型 → 单文件`，7 个领域、17 个科目，规则数据化在 `config.json`。
- `catalog.json` 单一事实源；未下载条目也建索引，使 AI 能基于「已授权可见但尚未下载」的元数据回答。
- 可视化界面：三栏布局、逐级下钻面包屑、单文件预览、状态徽标、全局搜索、AI 对话面板、设置页。
- 三种下载方式（点击 / 多选 / 整类）统一走确认闸门；整类需输入节点名二次确认；单批上限 30 个文件。
- 自动入库流水线：正文抽取 → 抽取式摘要 → 预览笔记 → 原文件分类存放 → 重建 FTS5 与全部大纲。
- 多级大纲：总览、全量大纲、每层级 MOC 共 208 页，每篇已下载文件一篇预览笔记，均可在 Obsidian 内点击下钻。
- AI 助手：可配置本机 Bonsai2 27B 或任意 OpenAI 兼容外部 API；配置页含连接测试；密钥只存 `state/secrets.json`。
- grounded 防臆造：检索闸门、元数据/正文数据等级标注、目录确定性统计问答、未命中不调用模型、源索引由检索给出。
- Obsidian 插件 `resource-manager-ai`：右侧栏「资源 AI 搜索」，简短回答 + 可点击源文件索引。
- 离线降级：QQ 不可用时自动使用元数据快照并锁定下载；模型不可用时降级为本地摘录式回答。
- 微信能力评估与限制声明：`lib/wechat.py` 保留默认关闭的本地授权目录只读适配器，不读聊天数据库。

### 修复

- 口语「真题」未匹配类型标签、统计答案暴露内部字段名 → 类型别名匹配 + 中文标签输出。
- 已下载正文只截前 400 字导致答案落在后半段时被漏答 → 改为按命中词定位的上下文窗口，预算提到 4200 字符。
- 无答案的选择题资料被模型按常识推断出结论 → 提示词硬约束「只有题目与选项时必须说明未给答案」。
- 强制离线快照但 QQ 恰在线时可能用旧 `file_id` 下载 → 服务端前置拒绝 `mode == "snapshot"` 的下载请求。
- 跨群同名文件覆盖 → 资源与笔记文件名追加 6 位条目 id。
- 离线快照回落时补充提示文案（后续 v1.0.1 又补了运行中实时探活）。

### 变更

- 运行时改用纯标准库（无 flask / requests / yaml 依赖），配置用 JSON，前端零构建。
- 配置中的库路径留空时自动取 `Path.home()/Desktop/资源管理`，避免仓库硬编码机器路径。
- `state/`、密钥、下载资料全部由 `.gitignore` 排除，不进入 GitHub 仓库。

### 文档

- `docs/DESIGN.md`：交付顺序第 1 步的设计说明（流程、模块、数据流、界面交互、权限与降级）。
- `docs/ARCHITECTURE.md`：分层架构、15 条技术决策、核心链路、可移植性与安全边界。
- `docs/VERIFICATION.md`：端到端逐项验证结果、耗时、发现并修复的问题、已知限制。
- `docs/RELEASE.md`：v1.0.0 存档说明与逐项验收清单。
- `docs/PUSH.md`：GitHub 仓库、推送约定与敏感文件排除规则。

### 已知限制

- 个人微信无法接入；企业微信需另行企业管理员授权。
- 未下载文件只有元数据，无正文摘要；要内容必须先显式确认下载。
- 扫描版 PDF / 老格式 Office / zip 只登记元数据。
- 浏览器 GUI 未做自动化点击验证，建议人工目视确认。
- 本地 Bonsai2 常驻显存约 7.3 GB；未启动时 AI 自动降级。
- QQ 登录态过期时需用户扫码，再点「刷新来源」恢复在线下载。
