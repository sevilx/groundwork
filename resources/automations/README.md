# 长期运行项目自动化配方指南（4 层体系 × 3 步信任阶梯）

> 原则：**先有可自动运行的实物验证，再逐步放权自动化；优先事件驱动，避免无脑轮询烧额度。**

## 为什么不在插件顶层默认打包 `sidecars/`？

Antigravity 官方机制规定：若插件自带声明了 `agent_permissions` 的 `sidecar.json`，新安装时整个插件会被默认设为 **Disabled** 等待权限审批弹窗，且 CLI 不运行 sidecar。
因此 Groundwork 保持主插件零审批即装即用，将长期自动化沉淀为下方 3 份可按需启用的配方。

## Antigravity 4 层长期自动化路线

| 层级 | Antigravity 原生能力 | 适用场景 | 配套要求 |
| :--- | :--- | :--- | :--- |
| **L1 · 会话内过夜自治** | `/goal` + `/schedule` | 睡前集中修测试、批量核对数据、等待长任务完成 | `.groundwork/state.md` 验收清单 + `.groundwork/decisions.md` 晨间审计日志 + 2 次失败熔断 |
| **L2 · 本地后台常驻/定时** | Antigravity App `/automation` 或 `~/.gemini/config/sidecars/<id>/sidecar.json` | 每周只读园丁巡检、每日数据对账、**本地目录事件监听触发** | 最小化 `agent_permissions` 白名单 + 电脑防休眠 |
| **L3 · 云端 7×24 离线运行** | Antigravity Web **Cloud Automations（Remote Agents）** | 电脑合盖离线照常运行的夜间回归、Issue 分诊、定时巡检 | 将项目技能提交至仓库 `.agents/skills/` 以便云端自动加载 |
| **L4 · 多线并行交付** | `/swarm`（多工作树）+ `/run-workflow`（Python 编排） | 无冲突多模块并行开发、多份异构文档并行核验与汇总 | 先建好硬验证入口，再开并行；汇总时统一刷 `.groundwork/decisions.md` |

## 三步信任阶梯（安全落地顺序）

1. **第 1 阶 · 只读巡检（本目录 `01-readonly-gardener.sidecar.json`）**：仅授予读权限与只读命令，定期扫描坏补丁、超长文档与漂移状态，零破坏风险。
   - **无 Git 远端环境替代方案**：若目标项目非 Git 管理（如使用同步脚本或离线文档库），将 `agent_permissions.access_grants` 中的 `command(git status)` / `command(git log)` 替换为项目自带的只读门禁或档案健康脚本（例如 `command(python3)` 配合 `.groundwork/verify_local.py`）。
2. **第 2 阶 · 定时核验与草稿（`02-scheduled-data-audit.sidecar.json`）**：定时运行校验脚本并产出异常报告或待审草稿，由人审核决策日志后再落盘。
3. **第 3 阶 · 事件驱动触发（`03-event-driven-watcher.sidecar.json` + `watch_inbox.py`）**：仅当投放目录出现新文件、且文件体积在 `--settle-seconds`（默认 5 秒）防抖窗口内稳定不变后才调用 `agentapi new-conversation` 触发处理，既防大文件上传半截误触发，又实现无事零 Token 消耗。
   - **状态目录隔离铁律**：`watch_inbox.py` 默认将 `seen_inbox.json` 写入 `ANTIGRAVITY_EXECUTABLE_DATA_DIR` 或系统临时目录（`groundwork_watcher_state`），**监听状态文件严禁落入项目业务目录**，防止污染归档索引或 MD5 重复组查重。

## 安装与卸载单个 Sidecar 配方（Antigravity App）

- **最简方式**：在 Antigravity App 对话框直接输入 `/automation`，参考对应 JSON 里的 Cron 与提示词让 Agent 引导生成并录制最小权限。
- **手动方式**：将目标 `*.sidecar.json` 复制为 `~/.gemini/config/sidecars/<你的任务ID>/sidecar.json`（若用事件监听，连同 `watch_inbox.py` 一起复制），在 App 左侧 **Automations** 审核权限并开启。
- **彻底卸载**：在 **Automations** 中停用，并删除 `~/.gemini/config/sidecars/<你的任务ID>/` 目录即可。

## v3.0 无头调度参考实现（CLI / Cron / 自主小机器人）

- 协议契约与退出码语义表见 [docs/HEADLESS_CONTRACT.md](../../docs/HEADLESS_CONTRACT.md)；
- 可直接运行的纯标准库无头参考脚手架见本目录 `headless_run_example.py`（支持 `--check-only` 只读体检与 `--worker-cmd` 受控执行）。
