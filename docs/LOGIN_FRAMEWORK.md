# QQ 登录会话框架

v3.9.0 起，登录不再由前端看到某个字段就立即调用恢复。`lib/login_session.py` 负责纯策略，`lib/qqlogin.py` 负责采集 NapCat/OneBot 信号与执行动作，`web/login.html` 只显示后端阶段；自动换码和自动恢复只有服务端控制器一个执行者。

## 旧流程为什么会打断扫码

旧版把 `webui.isLogin=true 且 OneBot 离线` 直接当作“卡死”。但扫码成功后 QQ 核心会先登录，OneBot 3000 还要几秒才启动。旧登录页在这个正常瞬态里自动调用 `recover()`；恢复又可能使用会继承旧账号参数的 NapCat 重启接口，于是刚完成的扫码登录被重启，页面重新要求扫码。

另外还有三个独立问题：

- 本机渲染二维码时年龄固定为 0，旧码可被展示二十多分钟；
- 手动刷新只要求接口返回任意 `qrcodeurl`，未验证内容确实变化；
- 前端 `setInterval` 可能让慢请求重叠，并且每轮重建图片 `innerHTML`，造成闪烁。

## 用户可见阶段

| stage | 含义 | 自动行为 |
|---|---|---|
| `stopped` | 登录服务未运行 | 登录页只自动启动一次，不先尝试旧账号 |
| `starting` / `requesting_qr` | 正在启动或申请二维码 | 只等待 |
| `qr_ready` | 新码可用 | 显示二维码、真实剩余有效期 |
| `qr_expired` | 内容年龄达到 90 秒 | 立即隐藏旧码，后台换码 |
| `scanned` | 手机已识别 | 隐藏二维码；禁止刷新和恢复 |
| `confirming` / `logging_in` | 手机确认、QQ 验证中 | 隐藏二维码；禁止刷新和恢复 |
| `onebot_starting` | QQ 核心已登录，OneBot 启动中 | 给 25–28 秒宽限期，不调用恢复 |
| `ready` | OneBot `/get_login_info` 可用 | 只刷新来源并返回主页 |
| `attention` | 需要明确处理 | 自动动作有上限，失败后交还用户 |

`scanned → logging_in → webui.isLogin=true/OneBot 离线` 是正常路径。测试要求在其中等待 22 秒后 OneBot 上线时，换码次数和恢复次数均为 0。

## 二维码租约

`QrLedger` 按二维码内容身份记录 `first_seen / generation`，不按“这次渲染发生在何时”计时。进程第一次观察时可用 NapCat 官方缓存文件的 mtime 判断旧码已经存在多久；之后只有内容哈希变化才产生新 generation。

- `status()` 只读，不再顺手调用 RefreshQRcode。
- WebUI 在线但换码请求暂时没有返回 `qrcodeurl` 时，展示层不会回落到 NapCat 官方缓存冒充下一代；只保留上一代过期身份，等待真实新内容出现。
- 后台控制器每秒运行一次；状态接口保持纯查询。
- 二维码到 90 秒时先从响应中移除图片，再向 QQ 申请新码。
- 刷新前后比较同一个 NapCat 来源的内容身份；接口短暂不返回 `qrcodeurl` 不会被误判为“新码”。
- 最多连续自动刷新两次；两次都拿不到不同新码后进入 `attention`，停止循环并显示“重新生成二维码”。
- `POST /api/qqlogin/refresh` 在扫码确认、登录或接口启动阶段返回 `protected=true`，不会中断正在确认的会话。

本机实测：旧码在 `qr_age_s=90` 时隐藏，约 6 秒后返回不同 `qr_key`、`qr_generation` 增加、`qr_expires_in_s=90`；旧内容不再重新计时。

## 受控恢复

### OneBot 多账号令牌

NapCat 会为每个登录过的 QQ 写一份 `onebot11_<uin>.json`，各文件令牌不同。资源管理器不能只读取排序后的第一份，否则切换到另一个账号后，即使 OneBot 3000 已监听也会一直收到 `403 token verify failed!`，界面长期停在“启动群文件接口”。`lib/qq.py` 现在读取所有启用的本机配置，优先复用最近成功的令牌；401/403 时立即尝试其他账号令牌并更新缓存。HTTP 200 且 `get_login_info` 成功才是接口在线。

在线刷新采用纯增量合并：不同 QQ 账号加入的群范围不同，不能因当前账号只看到一部分条目就裁剪历史目录。

### 服务端保护旧页面与并发请求

前端停止自动恢复还不够：用户可能一直开着旧版本页面，其内存中的旧代码仍会直接 POST `/api/qqlogin/recover`。因此 `recover()` 自身在 `scanned / confirming / logging_in` 或 `onebot_starting` 宽限期内直接返回 `transient=true`，不调用任何重启。手动与自动恢复共享 `recovering` 互斥锁；前一恢复未结束时新请求返回 `busy=true`。这使旧页面、多个标签页和控制器无法并发重启同一个正常登录过程。

### 账号被电脑 QQ 占用

冲突只看 QQ 核心的明确错误，例如“当前账号已登录，无法重复登录”。NapCat 在该错误下仍可能附带一张 `qrcodeurl`，因此不能再用“没有二维码”作为冲突的必要条件；否则页面会持续展示无法成功的二维码并自动轮换。现在冲突直接进入 `attention/account_conflict`，隐藏并冻结二维码，控制器不换码；`/api/qqlogin/refresh` 也返回 `conflict=true` 拒绝继续。状态同时返回从错误中提取的 `conflict_uin`，供“退出电脑 QQ 后恢复此账号”精确使用；另一个明确动作是换 QQ 扫码。主页读取同一状态并显示账号冲突。

只有 `onebot_starting` 超过宽限期仍卡住，控制器才执行一次恢复，并先记入当前 generation 的 `auto_recovery_used`。之后的原始状态即使继续报告 QQ 已登录，也直接进入 `attention/interface_failed`，同一轮绝不循环重启。

恢复前会重新读取 NapCat 的最新快速登录列表，避免刚扫码的新账号被旧账号缓存覆盖；只执行一次干净的 `napcat_launch.restart(uin=最新凭证)`，不使用会继承旧 `-q` 参数的 WebUI `RestartNapCat`。手动“不扫码重试启动接口”只在该失败阶段出现。

如果底层 QQ 确实在扫码后拒绝了登录并返回等待扫码，原始阶段可能短暂抖动。控制器在 2.5 秒内把这种回退保持为“正在验证”，不会闪光一张新码；持续回退则进入 `attention/login_rolled_back`，明确提示“上次扫码确认没有完成”，等待用户点“重新开始扫码”后才恢复二维码。

## 前端体验与性能

- 新登录页只围绕五个步骤显示一个主状态：获取新码、手机扫码、确认登录、启动接口、进入主页。
- 二维码只在 `qr_key` 变化时更新 `<img>`；扫码后清除二维码并显示手机确认提示。
- 轮询用“请求完成后再安排下一次”，不会重叠；确认阶段 900ms，其余阶段 1.5s。
- 登录页不再自动调用 `recover()`；只有用户明确点击失败阶段按钮才调用。`/api/qqlogin/restore` 也不再偷偷恢复，只等待已扫码的 OneBot 就绪并刷新来源。
- 状态请求缓存静态安装信息由后台刷新，并短暂复用离线探测，正常响应从约 1.5–3.6 秒降到约 0.2 秒。

## 本机诊断

运行日志位于 `state/login_events.jsonl`，只包含阶段、原始 `loginPhase`、布尔状态、generation 和动作结果；不记录二维码内容、令牌、Cookie 或账号凭证。`GET /api/qqlogin/status` 的 `session.events` 返回最近 12 条，`session` 包含阶段年龄、剩余有效期、宽限时间、自动恢复是否已用和最后错误。

复现策略测试：

```powershell
python tools/test_login_session.py
```

测试不联网、不操作 NapCat，覆盖旧码年龄、新码租约、扫码确认保护、OneBot 慢启动、单次恢复、刷新失败停止、阶段回退防闪码、事件日志追加和状态接口保护。真实环境仍需用户用自己的手机 QQ 完成一次扫码确认；自动化不会代替账号持有人确认登录。
