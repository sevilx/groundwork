# Groundwork · Antigravity 原生通用项目管理插件

> **把地基打牢再盖楼**：**不止给提示词，而是零侵入原生硬门禁 + Git/非 Git 双驱动安全落盘回滚 + 物理只读裁判**，同等覆盖软件研发与账目审计、PPT、云运维、网络工程、高敏档案、商务草稿、文档归档等 **8 大全场景**，零第三方依赖、跨 Linux / macOS / Windows 即装即用。

[![License: MIT](https://img.shields.io/badge/License-MIT-teal.svg)](LICENSE)

## 🚀 新手 3 句万能起手 Prompt（装完即用，直接复制）

1. **接手老项目 / 开启新事务（先对齐不乱改）**：
   > 用 `/gw-align` 以 `[只读咨询]` 模式先看懂当前目录在做什么，一次问我 1 个关键问题，把目标、红线和验真方式写入 `.groundwork/state.md`，确认前不改业务文件。
2. **达标项目交给门禁自治托管（Git 与非 Git 通用）**：
   > `/gw-run` 先做准入体检；达标后按 `.groundwork/policy.json` 自动完成 `〔一句话目标〕`，通过防作弊审计与 `gw-verifier` L2 验收后安全落盘，给我回滚命令与收据。
3. **核验交付物 / 查看战绩与插件优化反馈**：
   > 用 `/gw-verify` 按 5 级确信度阶梯委派 `gw-verifier` 查实物证据；或运行 `gw_ledger.py digest` / `feedback-report` 查看一屏摘要与零隐私优化反馈单。

> 更多 8 大领域场景指令见 **[42 条即拷即用实战 Prompt 库](docs/PROMPT_PLAYBOOK.md)**；后台运行反馈机制与隐私透明说明见 **[运行反馈、插件自优化与隐私透明说明书](docs/FEEDBACK_AND_OPTIMIZATION.md)**。

## 为什么做 Groundwork？

用 AI 管理长期项目时，真正的痛点不是模型不够聪明，而是四个永远不会因模型升级而消失的边界：**隐性意图没对齐、自己验收自己产生幻觉、同一错误反复犯、以及存量系统改 A 坏 B 或文档膨胀失控**。

Groundwork 不堆砌十几个记不住的零碎技能，而是把 Antigravity 原生组件与纯标准库确定性守门引擎编织成一套**极简外壳 + 幕后深模块**的闭环底座：
- **7 个高正交通用技能**（含可选单入口 `/gw-run` 门禁自治闭环；主文件精简 + `references/` 按需加载，由校验器硬守 20,000 token 定制预算）；
- **1 个物理只读的独立验收子智能体 `gw-verifier`**（无写/编辑权限，默认 `inheritCustomizations: false` 洁净室隔离，内置 5 级确信度阶梯与唯一安全核心事实，终结口头“已完成”）；
- **Git / 非 Git 双驱动安全落盘回滚 + 零 LLM 防作弊硬审计 + 错误预算自降级**：`gw_protocol.py` / `gw_land.py` / `gw_ledger.py` / `gw_evolve.py` 藏在底座运行，达标绿道 0 确认安全落盘、越界/篡改/洗白即刻自动回滚，本机 `0600` 严格白名单脱敏账本零业务原文上报；
- **1 条条件触发轻量规则 + 1 组零侵入条件状态钩子（`hooks.json`）**：仅当工作区存在 `.groundwork/state.md` 时激活，普通日常聊天与非 Groundwork 仓库毫秒级空放行零污染；`SessionStart` 保持 O(1) 顶层检查不扫全盘（支持 Monorepo 多工作区清晰列出全部命中控制面及各自读写模式），`Stop` 仅在本轮新建或改写了 `state.md` 时做 ≤40 行、`schema: 1` 与对话黑话快检（内置 4 重防误伤护栏，绝不挂顶层 `PostToolUse`）；
- **完整存量友好设计**：`Adopt-Existing` 自动兼容已有 `docs/SPEC.md` / `STATUS.md` / `DECISIONS.md`，绝不制造双真相源；支持双会话防覆盖与 24 KB 文档冷热分层瘦身。

```mermaid
flowchart LR
    U["新任务 / 存量项目维护"] --> T{"明确且5分钟完成?"}
    T -- "是" --> D["默认模型直接执行"]
    T -- "否" --> A["/gw-align 对齐与摸底"]
    U -. "手动破局" .-> R["/gw-reframe 重写深化"]
    R --> A
    A --> S[(".groundwork/state.md<br/>+ 可选 policy.json")]
    S --> P["/gw-pilot 最小试跑与验真脚手架"]
    P --> E["常规执行 / /plan / /swarm / /goal"]
    P --> RUN["/gw-run 门禁自治单入口 (手动)"]
    RUN --> GATE["确定性防作弊审计 + L2 只读裁判"]
    GATE -- "全绿 auto" --> LAND["Git / 非Git 双驱动安全落盘"]
    GATE -- "越界 / 连败2次" --> RB["自动回滚 + 质疑共同前提归因"]
    LAND -. "回滚/错误预算超限" .-> DEM["自动降级 supervised + 强制补测"]
    DEM -. "连续绿灯解锁" .-> RUN
    E -. "补丁/膨胀" .-> UN["/gw-untangle 根因与减法"]
    UN --> E
    E --> V["/gw-verify 5级确信度实物验收"]
    V --> DS["/gw-distill 沉淀瘦身与摩擦聚类 (手动)"]
    LAND --> DS
```

---

## 快速安装与卸载（详见 [完整安装与卸载指南](docs/INSTALL_AND_UNINSTALL.md)）

### 安装（推荐 CLI 一键安装）

```bash
# 1. 从 GitHub 一键安装 Groundwork 原生插件
agy plugin install https://github.com/sevilx/groundwork

# 2. 确认已启用与包含组件
agy plugin list
```

> 同样支持在 **Antigravity App**（`Plugins > Installed`）管理、复制到项目 `.agents/plugins/groundwork/` 随 Git 团队共享（兼容 Remote Agents），或手动安装至 `~/.gemini/config/plugins/groundwork/`。  
> **双端协同优雅降级（原生底座 + 单端插件按需挂载）**：若你在两台设备间协同且只有主工作站/云端安装了 Groundwork，可将纯标准库校验脚本沉淀在项目原生 `tools/`（或 `.groundwork/verify_*.py`）——已装端调用 `gw-verifier` 做 L2 独立验收，未装端直接运行同一脚本并用平台原生只读子智能体兜底，无需强迫所有设备同步安装插件。

### 停用与彻底卸载

```bash
# 临时停用（保留文件）
agy plugin disable groundwork

# 彻底卸载插件（不会误删你的业务代码或 .groundwork/ 数据）
agy plugin uninstall groundwork
```

> 关于项目级安装卸载、CLI `/skills reload` 热重载、以及按需清理 `.groundwork/`、`.agents/hooks.json` 与本地 `sidecar` 自动化任务的精确步骤，请查阅 [docs/INSTALL_AND_UNINSTALL.md](docs/INSTALL_AND_UNINSTALL.md)。

---

## 7 个核心技能 + 只读验收专家

| 入口 | 类型 | 核心作用 | 何时跳过 |
| :--- | :--- | :--- | :--- |
| [`/gw-align`](skills/gw-align/SKILL.md) | 按需协作 | 新项目对齐 / 存量先只读摸底 / 封存基线与禁区 / 自动化四盲区 / 状态图 / 写或链接 `.groundwork/state.md` | 5 分钟可完成的明确小任务 |
| [`/gw-reframe`](skills/gw-reframe/SKILL.md) | **仅手动** | 三档破局：补 8–12 专业术语重写 / 专家四问深化（区分客观与主观偏好）/ 设挑战目标破局 | 普通问词或直接执行请求 |
| [`/gw-pilot`](skills/gw-pilot/SKILL.md) | 按需协作 | 原件只读 + Draft-First 草稿优先，用现成工具跑通最小样板并建 4 类验证入口地图 | 成熟流程的常规修改 |
| [`/gw-untangle`](skills/gw-untangle/SKILL.md) | 按需协作 | 拒绝创可贴：追首个错误决策、按信任倒金字塔清理杂草、按证据做减法 | 孤立单点小修 |
| [`/gw-verify`](skills/gw-verify/SKILL.md) | 按需协作 | L1 主会话查实物 / L2 委派只读 [`gw-verifier`](agents/gw-verifier.md) 独立验收，支持正反双向与浸泡核验及 2 次失败熔断 | 尚无产物或仅写计划 |
| [`/gw-distill`](skills/gw-distill/SKILL.md) | **仅手动** | 沉淀项目技能至 `.agents/skills/`、审计规则瘦身与 24 KB 冷热分层、生成钩子/自动化配方、提醒清理大文件 | 流程尚未跑顺 |
| [`/gw-run`](skills/gw-run/SKILL.md) | **仅手动** | 全场景门禁自治单入口：基于可选 `.groundwork/policy.json` 与 3 条绿道铁标准，固定脚本编排执行、确定性防作弊审计、L2 洁净室验收、Git/非 Git 双驱动安全落盘与一键回滚 | 未达绿道标准、`manual` 模式或红道人工动作 |

---

## 拿来即用的 Prompt 与进阶手册

第一次上手不确定何时新开窗口、或隔了两周忘记命令细节？直接从下方入口按图索骥：
- **[🌟 新手保姆级端到端实战指南（窗口切换 · 模式切换 · 埋雷验真）](docs/END_TO_END_GUIDE.md)**（手把手 0→7 步走通存量台账治理，每轮自带 6 栏新手模板与纠偏口令）
- **[🧭 多模块存量运维中枢两阶段实战实录（多窗口切换保姆版）](docs/CASE_MULTI_WINDOW_OPS.md)**（100% 脱敏复盘两阶段 6 窗口节奏：何时留/切窗、旧窗处置、分区隔离、外部只读体检与 24 KB 兼保单测分层）
- **[存量优先 · 42 条全场景 Prompt 实战指令库](docs/PROMPT_PLAYBOOK.md)**（含纯新手 5 分钟 3 步起手式、v2.0+ `/gw-run` 托管与回滚、以及 70% 存量项目维护指令）
- **[🔍 运行反馈、插件自优化与隐私透明说明书](docs/FEEDBACK_AND_OPTIMIZATION.md)**（讲清后台运行中/检查结束后的反馈机制、9 字段白名单隐私边界、一键关闭与导出脱敏反馈单）
- **[8 大跨领域场景速查指南](docs/SCENARIOS.md)**（软件研发、财务审计核算、专业 PPT、云服务器运维、网络工程、高敏档案医疗、对外商务草稿、文员文档归档）
- **[按需安全钩子模板](resources/hooks/README.md)**（便携独立 + 可选中央委托 `PreToolUse` 守卫）
- **[4 层长期项目自动化与三步信任阶梯](resources/automations/README.md)**（`/goal`、`/automation`、`sidecar.json` 事件监听、Remote Agents 云端运行、`/swarm`）
- **[v3.0 无头调用契约（Headless Bot / Task / Cron）](docs/HEADLESS_CONTRACT.md)**（协议底座与调度大脑解耦契约、错误预算自动降级与无头参考脚手架）
- **[跨代模型演进与生产隔离指南](docs/EVOLUTION.md)**（短/长命层试金石、新模型剪枝 SOP、工作区锁版本）

---

## 7 套可运行演练场（100% 虚构脱敏 + 客观裁判）

克隆本仓库后，每套演练场均自带 `WALKTHROUGH.md` 跟跑剧本与纯 Python 标准库裁判脚本 `verify_case.py`：

| 演练场 | 覆盖场景 | 快速运行裁判脚本 |
| :--- | :--- | :--- |
| [`01-tool-project`](examples/01-tool-project/WALKTHROUGH.md) | 软件/工具存量重构（浮点精度、重复 ID 冲突、负数漏校验） | `python3 -B examples/01-tool-project/verify_case.py` |
| [`02-ops-automation`](examples/02-ops-automation/WALKTHROUGH.md) | 账目/订单高精度对账、行序保护与口水 SOP 瘦身 | `python3 -B examples/02-ops-automation/verify_case.py --self-check` |
| [`03-server-ops-safe`](examples/03-server-ops-safe/WALKTHROUGH.md) | 云服务器容器安全审计（拦公网端口、明文密钥、缺探针与回滚） | `python3 -B examples/03-server-ops-safe/verify_case.py` |
| [`04-privacy-vault-archive`](examples/04-privacy-vault-archive/WALKTHROUGH.md) | 高敏私密与文档归档（原件只读、MD5=0、0 字节=0、`UNVERIFIED`） | `python3 -B examples/04-privacy-vault-archive/verify_case.py --self-check` |
| [`05-ppt-and-outreach-draft`](examples/05-ppt-and-outreach-draft/WALKTHROUGH.md) | 专业 PPT 大纲与对外业务草稿（数据 100% 匹配、审美留人、Draft-First） | `python3 -B examples/05-ppt-and-outreach-draft/verify_case.py --self-check` |
| [`06-network-ops-safe`](examples/06-network-ops-safe/WALKTHROUGH.md) | 网络工程封存基线与防锁死（RFC 5737 虚构网段、规则顺序与正反隔离） | `python3 -B examples/06-network-ops-safe/verify_case.py` |
| [`07-legacy-ledger-governance`](examples/07-legacy-ledger-governance/WALKTHROUGH.md) | 星海贸易存量台账全链路治理（配保姆级指南：切窗口、软探针、埋雷 L2、死链清零） | `python3 -B examples/07-legacy-ledger-governance/verify_case.py --self-check` |

---

## 本地校验与自测（Linux / Windows 双系统 CI 保障）

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/validate.py
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s scripts -p 'test_*.py' -v
node --test scripts/test_hooks.mjs
# 多仓锁版本只读巡检（每行一个本地项目路径，严禁批量覆写）：
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/sync_to_project.py --check-list ~/my-groundwork-repos.txt
# 绿道准入体检、一屏摘要、脱敏反馈单与摩擦聚类（v2.1.0，可选）：
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/gw_protocol.py check-readiness <project_dir>
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/gw_ledger.py digest
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/gw_ledger.py feedback-report
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/gw_evolve.py cluster
# 若本机装有 Antigravity CLI，可再执行官方严格校验：
agy plugin validate --strict .
```

## 溯源与致谢

本项目由 **Ben**（[sevilx](https://github.com/sevilx)）面向 Google Antigravity 独立设计维护，部分方法论灵感汲取并诚挚致谢以下公开开源工作：
- [Chee-0806/potato-skills](https://github.com/Chee-0806/potato-skills)（MIT License）
- Lauren Tan（`@poteto`）的公开工程文章与 [Cursor pstack](https://github.com/cursor/plugins)

## License

[MIT](LICENSE)
