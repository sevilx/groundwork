# Groundwork 无头调用契约（Headless Bot / Task / Cron Contract · v2.0 → v3.0）

> 本文档定义 Groundwork 协议底座与调度大脑彻底解耦后的**标准无头调用契约**。无论是今天的 Antigravity `run_workflow` / CLI Cron / `sidecar.json`，还是未来的 Antigravity Task 模式或通用自主小机器人（v3.0），只要遵守本契约的 JSON 输入输出、退出码与门禁顺序，即可零改造复用同一套 Git/非 Git 安全落盘与防作弊底座。

---

## 1. 架构解耦原则

- **协议与护栏稳定层（Groundwork 提供）**：`gw_protocol.py`（备料/准入/错误预算）+ `gw_land.py`（加锁/快照/指纹/防作弊硬审计/落盘/回滚）+ `gw_ledger.py`（0600 脱敏账本）+ `gw_evolve.py`（摩擦聚类与分级进化）。
- **执行与调度大脑（可自由替换）**：可以是 `skills/gw-run/scripts/gw_flow.py`、`invoke_subagent`、CLI Cron、事件监听 Sidecar 或未来的自主小机器人。

---

## 2. 标准 5 阶段无头状态机

```mermaid
flowchart LR
    M["1. mise & error_budget<br/>gw_protocol.py mise"] --> G{"ready & effective_mode?"}
    G -- "manual / !ready" --> H["退出交还人工"]
    G -- "auto / supervised" --> P["2. prepare<br/>gw_land.py prepare"]
    P --> E["3. Worker 执行<br/>(只改 green_paths)"]
    E --> A["4. audit + verify_commands<br/>+ L2 只读裁判"]
    A -- "Tamper / 2x 同根因失败" --> R["rollback (auto_rollback)<br/>+ 写 decisions.md"]
    A -- "全绿 & effective_mode=auto" --> L["5a. land (0 确认落盘)"]
    A -- "全绿 & effective_mode=supervised" --> S["5b. 保留隔离分支/草稿待批"]
```

---

## 3. CLI 接口与退出码契约

所有命令均使用纯 Python 标准库（推荐 `PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 python3 -B`），标准输出均为 UTF-8 JSON：

| 命令 | 核心输入 | 退出码 `0` 语义 | 退出码非 `0` 语义 | 关键输出字段 |
| :--- | :--- | :--- | :--- | :--- |
| `scripts/gw_protocol.py check-readiness <dir>` | 项目根目录 | 3 条绿道铁标准全达标（`ready: true`） | 未达标（加 `--soft` 恒返 `0`） | `ready`, `mode`, `effective_mode`, `green_lane_active`, `error_budget`, `missing` |
| `scripts/gw_protocol.py mise <dir>` | 项目根目录 | 恒返 `0`（脱敏备料快照） | 参数/I/O 错误 | `project_hash`, `mode`, `effective_mode`, `driver`, `green_paths`, `protected_paths`, `verify_commands`, `draft_markers`, `error_budget`, `recent_events` |
| `scripts/gw_land.py prepare <dir>` | `[--isolate-branch]` `[--driver auto\|git\|local]` | 工作区洁净/加锁成功、快照与指纹留底完成 | `dirty_worktree` / `lock_conflict` / `snapshot_limit` | `ok`, `run_id`, `driver`, `base_head`, `active_branch`, `immutable_count` |
| `scripts/gw_land.py audit <dir> --run-id <id>` | `[--no-auto-rollback]` | 零违规定性审计通过 | 命中任一防作弊/越界规则（默认自动回滚） | `ok`, `code`, `violations`, `changed_files`, `stats`, `rolled_back` |
| `scripts/gw_land.py land <dir> --run-id <id>` | `--message <msg>` `[--allow-remote]` | 二次审计通过且安全落盘/本地 commit | 审计未通过或提交失败 | `ok`, `commit_sha`, `has_regression_test`, `remote_pushed` |
| `scripts/gw_land.py rollback <dir> --run-id <id>` | `[--reason human_revert\|auto_rollback]` | 一键回滚成功（Git `revert`/非 Git 快照还原） | 未找到 `run_id` 或还原冲突 | `ok`, `revert_sha`, `reason` |
| `scripts/gw_ledger.py record --event <ev> ...` | 白名单枚举字段 | **恒返 `0`**（I/O 失败静默降级，永不阻塞业务） | 仅 CLI 缺必填参数 | `ok`, `written` |
| `scripts/gw_ledger.py digest --json` | `[--limit 10]` | 跨项目脱敏摘要 JSON | 参数错误 | `total_projects`, `green_landed`, `human_reverts`, `revert_rate_pct`, `top_anomalies` |

---

## 4. 错误预算自动降级与解锁契约（T3.1）

无头调度器**必须**以 `mise.effective_mode`（而非原始 `mise.mode`）决定是否自动 `land`：
- 当项目近期 `human_revert` 率超过 `max_revert_rate_pct`（默认 `20%`，至少 `3` 次落盘后生效）或连续出现 `>= 2` 次业务失败/回滚/审计拦截（**`run_halt` 永不计入惩罚**）：
  - `gw_protocol.py` 自动输出 `effective_mode: "supervised"`、`error_budget.demoted: true`（绝不篡改用户 `.groundwork/policy.json`）；
  - 调度器自动切为隔离分支/草稿待批态，并提示执行者补齐至少 1 条回归测试；
- 只有当后续连续达成 `recovery_green_streak`（默认 `2`）次干净落盘且其中至少 1 次含回归测试（`code: "with_regression_test"`）时，才自动恢复 `effective_mode: "auto"`。

---

## 5. 无头红线与参考实现

1. **绝不默认推送远端**：未在 `policy.json` 显式配置 `landing.remote_auto_merge: true` 且未由调用方显式传入 `--allow-remote` 时，`gw_land.py land` 永不执行 `git push`。
2. **绝不绕过受保护裁判区**：`.groundwork/policy.json`、`.groundwork/verify_*.py`、`.agents/hooks.json`、`.github/workflows/**` 在 `prepare` 阶段冻结指纹，`audit` 零容忍阻断。
3. **可直接运行的无头参考脚手架**：见 [headless_run_example.py](../resources/automations/headless_run_example.py)（支持 `--check-only` 只读体检与 `--worker-cmd` 受控执行）。
