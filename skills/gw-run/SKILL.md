---
name: gw-run
description: >-
  仅在用户明确调用 /gw-run 时使用。基于 .groundwork/policy.json（可选）与 3 条绿道准入标准，驱动固定参数化编排完成备料、隔离执行、确定性防作弊审计、gw-verifier 洁净室验收与安全落盘/一键回滚。
disable-model-invocation: true
---

# /gw-run 全场景门禁驱动单入口自治闭环

> **退出条件（Escape Hatch）**：若项目未配置 `.groundwork/policy.json`、处于 `manual` 模式、未满足 3 条绿道准入铁标准，或任务明确触及红道高危边界，立即返回结构化缺项说明并交还人工决策，**绝不盲干**。

## 做法

1. **先备料与准入体检（确定性零幻觉）**：
   - 运行插件目录 `scripts/gw_protocol.py mise <project_dir>`（内部自带 `check-readiness` 3 条铁标准核验），读取当前模式（`auto` / `supervised` / `manual`）、落盘驱动（`git` / `local`）、红绿道边界与最近脱敏事件。
   - 若 `mode == "manual"`、`readiness.ready == false` 或用户意图属于红道敏感动作：直接呈现缺项与建议，不启动自动修改；详细配置模板见 [自治协议与策略指南](references/autonomy-guide.md)。
2. **主路径（App / CLI）：调用固定静态参数化工作流（一次授权、永久 0 弹窗）**：
   - 严禁动态拼接/改写工作流脚本文本（否则触发重复权限弹窗）。
   - 直接调用 `run_workflow`，传入固定 `ScriptPath`（本技能下的 `scripts/gw_flow.py` 绝对路径）与 `Args`：
     - `task`（必填，清晰任务目标与验收口径）
     - `project_dir`（必填，目标项目根目录）
     - `plugin_root`（必填，Groundwork 插件根目录）
     - `commit_message`（可选）、`max_tokens`（默认 `2000000`，含多轮 `cache_read_tokens`）、`max_agents`（默认 `5`）、`max_seconds`（默认 `600`）、`intent`（`"green"` 或 `"red"`）、`allow_remote`（默认 `false`）
   - `gw_flow.py` 自动串联：**备料准入与错误预算评估 → `gw_land.py prepare` 加锁/快照/原件指纹留底 → `with_budget` 封顶下执行（隔离上下文 `workspace="inherit"`）→ `gw_land.py audit` 防作弊硬审计 + 项目 `verify_commands` → `gw-verifier` L2 洁净室验收 → 按 `effective_mode` 自动落盘（`auto` 0 确认 3 行收据）或保留干净分支/草稿（`supervised` 或错误预算自动降级态）**。
   - **Halt vs Fail 自动熔断与错误预算降级**：网络/限流/预算中断记 `Halt`（不计业务失败且不扣错误预算，干净回滚）；同根因/同 `item_id` 业务真败连败 2 次自动回滚快照、附 3 行只读归因写入 `.groundwork/decisions.md` 并停机唤醒人；项目近期回滚率超限或连续故障时自动降级为 `supervised`（不篡改 `policy.json`），须补齐回归测试并连续绿灯后自动解锁 `auto`。
3. **跨端降级（IDE 扩展无 `run_workflow` 工具时）**：
   - 若当前宿主无 `run_workflow` 工具，按同一确定性契约退化为串行调用：
     1. 宿主机先跑 `python3 -B <plugin_root>/scripts/gw_protocol.py mise <project_dir>` 与 `gw_land.py prepare <project_dir>`；
     2. 用 `invoke_subagent`（`type_name="self"`）按 `mise` 与任务目标施工；
     3. 宿主机运行 `gw_land.py audit <project_dir> --run-id <id>` 与全部 `verify_commands`；
     4. 用 `invoke_subagent`（`type_name="gw-verifier"`）做洁净室验收，同根因连败 2 次立即 `gw_land.py rollback` 并记 `decisions.md`；
     5. 全绿且 `mode == "auto"` 时调用 `gw_land.py land`，`supervised` 时保留隔离态交人批核。
4. **事后一键回滚与一屏总览**：
   - 任何时候可运行 `python3 -B <plugin_root>/scripts/gw_land.py rollback <project_dir> --run-id <id>` 一键还原（Git 自动 `revert`，非 Git 自动快照还原）并记入 `human_revert`；
   - 运行 `python3 -B <plugin_root>/scripts/gw_ledger.py digest` 查看跨项目脱敏一屏摘要。

## 可复制提示词

- **达标项目绿道 0 确认交付（代码 / 非代码通用）**：
  > `/gw-run` 目标：<一句话目标与期望产物>。请先按 `.groundwork/policy.json` 做准入体检与备料，达标则按固定脚本走完执行、确定性防作弊审计与 `gw-verifier` L2 验收；`auto` 模式全绿直接落盘给 3 行收据，不达标或遇红道立即停下说明缺项。
- **存量老项目（无 `policy.json`）试探准入体检**：
  > `/gw-run` 先对当前目录做 `check-readiness` 准入体检，只告诉我距离绿道自治还差哪几条以及最简 `.groundwork/policy.json` 建议，暂不修改业务文件。

## 来源

Groundwork v2.0 原生门禁自治闭环（零第三方依赖），复用了 Antigravity 原生 `run_workflow`、`with_budget`、`gw-verifier` 洁净室隔离与跨端 `invoke_subagent` 降级能力。
