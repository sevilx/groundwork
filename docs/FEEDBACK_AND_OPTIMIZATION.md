# Groundwork 运行反馈、插件自优化与隐私透明说明书

> **用大白话讲清楚三件事**：插件在后台跑的时候和检查结束后会给你什么反馈、这些反馈怎么帮插件越用越顺手，以及**它绝对不碰你的哪些隐私、如何一键查看或关闭**。

---

## 1. 后台运行中与检查结束时，你会看到什么？

Groundwork 拒绝“默默跑完、不知发生什么”的黑盒体验，在所有核心入口都会给出说人话的实时与收尾反馈：

| 场景 | 运行中 / 结束时你看到的反馈 | 背后触发的动作 |
| :--- | :--- | :--- |
| **`/gw-run` 后台闭环** | 5 段中文进度：`[1/5 备料体检]` → `[2/5 快照加锁]` → `[3/5 隔离执行]` → `[4/5 硬门禁审计]` → `[5/5 L2 独立验收]` | 结束时输出 **4 行收据**：通过结果、验证命令与 L2 状态、**一键回滚命令**、以及查看/导出反馈提示 |
| **防作弊审计拦截 / 2 次熔断** | 明确报出命中哪条硬红线（如篡改裁判、原件指纹偏移、去掉草稿标记）或写入 `.groundwork/decisions.md`（含**共同前提质疑**） | 立刻自动回滚快照，确保工作区与原件零损伤，并将脱敏错误码记入本机账本 |
| **错误预算自动降级** | 出现 `[ERROR BUDGET DEMOTION]` 提示，说明为何暂从 `auto` 降级为 `supervised` 及解锁条件 | 绝不改写你的 `.groundwork/policy.json`，仅保护性切为人工批核，补齐回归测并连续绿灯后自动解锁 |
| **`Stop` 钩子契约拦截** | 列出 `.groundwork/state.md` 超 40 行 / 缺 `schema: 1` / 命中对话黑话的具体行号，并附 `[反馈提示]` | 仅提示修复 `state.md`，绝不碰无关业务文件，同时静默追加 1 行白名单事件至本机账本 |

---

## 2. 反馈如何反哺插件本身持续优化？（三层闭环）

1. **第 1 层 · 本机即时自我约束（自动，零联网）**：
   - 每次 `/gw-run` 落盘、回滚、审计拦截、熔断、Halt 或 `Stop` 钩子拦检结束后，底座自动追加 1 行**严格白名单脱敏记录**到本机账本，实时驱动单项目的**错误预算自动降级**（防止 AI 越改越乱）。
2. **第 2 层 · 跨项目摩擦聚类与本机安全自进化（用户触发，零联网）**：
   - 隔一两周运行一次聚类命令（或在对话中调用 `/gw-distill` 动作 E）：
     ```bash
     python3 -B scripts/gw_ledger.py digest
     python3 -B scripts/gw_evolve.py cluster
     ```
   - 系统自动统计你在多个项目里最常遇到的高频摩擦（例如某条正则误报、某类默认预算偏紧），并严格分**绿道 / 红道**：
     - **绿道**（补回归测试、优化参考文档/示例）：可用 `gw_evolve.py promote --source <候选目录> --target <本机插件目录> --apply` 在临时隔离副本跑通全套校验后热更新本机插件，并自动留存 `rollback-plugin` 一键回滚快照；
     - **红道**（改安全边界、钩子、核心审计引擎、发版清单）：**硬阻断自动更新**，只输出清单交给你人工决定。
3. **第 3 层 · 导出“可肉眼审阅”的脱敏反馈单（完全自愿，绝不自动上传）**：
   - 如果你想把使用中的卡点反馈给 Groundwork 开源仓库或插件作者用于后续版本优化，只需运行：
     ```bash
     python3 -B scripts/gw_ledger.py feedback-report
     ```
   - 命令会在终端打印一段**纯 Markdown 诊断单**（仅含插件版本、OS 大类、Python 小版本、汇总数字与高频 `(event, code)` 统计表），**由你肉眼逐行确认无任何隐私后，自行决定是否复制贴到 GitHub Issues**。

---

## 3. 隐私透明对照表（记录什么 vs 绝不记录什么）

本机账本默认位于 `~/.gemini/config/groundwork-data/ledger.jsonl`（Linux/macOS 权限强制 `0600`，仅当前本机用户可读；固定上限滚动保留最近 `2000` 条；任何磁盘/权限 I/O 异常均静默退化，**绝不阻塞主业务**）。

| 严格允许记录的 9 个白名单字段 | 绝对不记录、100% 物理丢弃的内容 |
| :--- | :--- |
| `ts`（UTC 时间戳） | 任何文件路径、目录名、项目真实名称 |
| `event`（封闭枚举事件名，如 `run_land` / `audit_block`） | 任何代码片段、账单金额、病历、PPT 或合同正文 |
| `code`（封闭枚举错误码，如 `ok` / `budget_exceeded`） | 任何聊天记录、Prompt 原文或模型回复 |
| `verdict`（封闭枚举结论：`PASS`/`FAIL`/`HALT`/`BLOCK` 等） | 任何 API Key、Token、密码、私钥或环境变量 |
| `retry`（整数 `0..99`） | 任何本机用户名、主机名、IP 或 MAC 地址 |
| `mode` / `driver`（`auto`/`supervised`/`manual`；`git`/`local`） | 任何后台网络请求或云端遥测上报（**0 网络发包**） |
| `plugin_version`（如 `2.1.0`）与 `project_hash`（本机随机盐 SHA-256 前 12 位） | 任何未列入左表白名单的扩展字段 |

---

## 4. 一键查看、导出、清空与永久关闭

```bash
# 1. 查看一屏总览摘要（折叠正常绿道，置顶红道/熔断/待批异常）
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/gw_ledger.py digest

# 2. 导出零隐私 Markdown 优化反馈单（可复制提 Issue 或供复盘）
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/gw_ledger.py feedback-report

# 3. 临时或全局永久关闭账本记录（零副作用）
export GROUNDWORK_TELEMETRY=0

# 4. 仅对单个项目关闭账本记录：在项目 .groundwork/policy.json 中设置
#    "telemetry": false

# 5. 彻底清空本机历史账本（随时可删，不影响任何项目业务文件）
rm -rf ~/.gemini/config/groundwork-data/
```
