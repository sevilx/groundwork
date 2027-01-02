# Groundwork · Antigravity 原生通用项目管理插件技术规格书（SPEC）

> - **插件标识**：`name: "groundwork"` · `displayName: "Groundwork"` · 技能前缀：`/gw-*`
> - **作者与仓库**：`Ben` · `https://github.com/sevilx/groundwork` · **MIT License**
> - **语言与脱敏原则**：中文主力（`plugin.json` 保留英文规范关键词）；**100% 通用开源脱敏**，严禁包含任何真实主机名、域名、内网路径、真实 MAC/IP、密钥或隐私数据。

---

## 1. 项目定位与验收目标（Goal & Non-Goals）

### Goal（做什么）
打造一套**纯净、精简、全场景通用的 Antigravity 原生项目管理插件**，同时服务于**新建项目**与**占比 80% 的存量已建成项目维护/优化**：
1. **覆盖全领域工作与生活事务**：软件/工具研发、公司账目审计核算、专业 PPT 生成、云服务器安全运维、网络工程架构维护（路由器/防火墙/VLAN/基线封存）、高敏家庭医疗与个人档案维护、公司业务自动处理、文员文档归档及未来更多未列举场景。
2. **发挥 Antigravity 全组件原生能力且零默认侵入**：7 个高正交通用技能（含可选单入口 `/gw-run` 门禁驱动绿道自治闭环；主入口精简 + `references/` 按需分流，受总定制预算守卫约束）+ 独立只读验收子智能体 `gw-verifier`（`inheritCustomizations: false` 洁净室隔离）+ 仅在 `.groundwork/state.md` 存在时激活的条件规则与零侵入原生条件钩子 `hooks.json`（`SessionStart`/`Stop` 状态护栏）+ 放于 `resources/` 下按需启用的双形态状态模板、`PreToolUse` 安全钩子与长期后台自动化配方。
3. **融合实战级防翻车与跨框架兼容机制**：
   - `Adopt-Existing`：自动探测并轻量链接存量项目已有的 `docs/SPEC.md` / `STATUS.md` / `DECISIONS.md`，绝不制造双真相源；
   - **独立可用 + 柔性协同**：单装即用；环境已有领域专业技能时顶层管节奏与验收、执行交棒给专业技能；
   - **双会话模式**（`[只读咨询]` 默认 vs `[单窗口落盘]` 串行写入）+ **多端接力与共享标签**（`[Local]` / `[Remote]` / `[Automation]` / `[Shared]`）；
   - **4 类通用实物证据 + 5 级确信度阶梯**（高风险/存量重构锚定「唯一安全核心事实」，未实测达第 4 级命令/脚本实证不得给模糊“安全”结论）+ **隐私分级 × 4 级动作可逆性（含防锁死 Lockout Hazard）** + **已封存基线不变量 & 禁区提醒** + **正反双向验收 & 长时浸泡复检** + **原件只读 & Draft-First 草稿优先**；
   - **v2.0 门禁驱动自治闭环**：可选 `.groundwork/policy.json`（`auto` / `supervised` / `manual`）+ 3 条客观绿道铁标准 + Git/非 Git 双驱动统一落盘回滚与零 LLM 防作弊硬审计 + 错误预算自动降级与强制补回归测解锁 + 本机 `0600` 严格白名单脱敏账本 + 跨项目摩擦聚类分级进化 + v3.0 无头调用契约；
   - **4 项进阶工程防线**：同根因连续失败 2 次自动熔断并固定质疑共同隐含前提假设记日志、财务/医疗/合同事实零编造出处锚点（缺失标 `UNVERIFIED`）、交付收尾临时产物清理提醒、`.groundwork/` Git 隐私分层策略。
4. **配套全生命周期文档、存量优先 Prompt 指令库与 7 套可运行演练场**：
   - `docs/INSTALL_AND_UNINSTALL.md`（全端安装/停用/卸载/热重载/升级回滚/残留清理）；
   - `docs/END_TO_END_GUIDE.md`（新手保姆级 0→7 步端到端实战指南）与 `docs/CASE_MULTI_WINDOW_OPS.md`（多模块存量运维中枢两阶段 6 窗口实战实录）；
   - `docs/PROMPT_PLAYBOOK.md`（42 条场景直达可复制中文 Prompt，含纯新手 5 分钟 3 步起手式、v2.0+ `/gw-run`/回滚/反馈指令与存量维护指令）；
   - `docs/FEEDBACK_AND_OPTIMIZATION.md`（运行中/结束后反馈机制、三层自优化闭环、9 字段白名单隐私透明对照表与一键关闭/导出命令）；
   - `docs/SCENARIOS.md`（8 大跨领域速查表）与 `docs/EVOLUTION.md`（短/长命层试金石、新模型剪枝 SOP、生产锁版本隔离）；
   - `examples/01`–`07`（7 套 100% 脱敏可运行演练场，每套自带客观裁判脚本 `verify_case.py` 与 `WALKTHROUGH.md`）。

### Non-Goals（不做什么）
- 不兼容 `.claude-plugin/` / `.cursor-plugin/`；
- 不硬编码任何具体模型名或版本号；
- 不放重型全局 `always_on` 规则，不在插件顶层挂载会触发强制审批弹窗的 `sidecars/`，不在插件顶层内置全局工具阻断类 `PreToolUse` 钩子（`PreToolUse` 守卫留给项目按需启用，顶层 `hooks.json` 仅挂载零侵入条件 `SessionStart`/`Stop` 状态护栏）；
- 不按行业无限新增顶层技能，简单明确任务显式跳过。

---

## 2. 系统架构与闭环数据流

```mermaid
flowchart LR
    U["用户任务 / 存量项目维护"] --> T{"明确且5分钟可完成?"}
    T -- "是 (Escape Hatch)" --> D["默认模型直接执行"]
    T -- "否" --> A["/gw-align 对齐定界<br/>(采访/存量摸底/封存基线/盲区/状态图)"]
    U -. "补术语/专家四问/挑战破局 (手动)" .-> R["/gw-reframe 破局重写"]
    R --> A
    A --> S[(".groundwork/state.md<br/>schema: 1, <=40行<br/>(Adopt-Existing 兼容已有框架)")]
    S --> P["/gw-pilot 最小试跑<br/>(原件只读 + 草稿优先 + 验证入口地图)"]
    P --> E["执行与协同<br/>(/plan / /swarm / /goal / 领域专业技能)"]
    E -. "补丁失控/杂草/范围膨胀" .-> UN["/gw-untangle 根因与减法"]
    UN --> E
    E -. "连败2次熔断 / 过夜自治" .-> DL[(".groundwork/decisions.md<br/>多端标签 + 晨间审计日志")]
    E --> V["/gw-verify 分级实物验收<br/>(4类证据 / 正反双向 / 长时浸泡)"]
    V -- "L1 日常" --> V1["主会话查实物三态"]
    V -- "L2 里程碑/高危/高敏" --> V2["gw-verifier 独立只读子智能体"]
    V1 --> DS["/gw-distill 沉淀瘦身与收尾 (手动)"]
    V2 --> DS
    DS --> OUT[".agents/skills/ · .agents/hooks.json<br/>24KB冷热分层 · 自动化配方 · 清理提醒"]
```

---

## 3. 核心目录与模块边界

- `plugin.json` & `assets/logo.svg`：Antigravity 官方 v1 Schema 插件清单与 1:1 矢量图标。
- `skills/gw-{align,reframe,pilot,untangle,verify,distill,run}/`：7 个通用技能（每份 `SKILL.md` 均含退场条件与双场景可复制提示词；重分支下沉至 `references/`；`gw-pilot` 强化绿道标准 ① 验真脚手架 4 条纪律；`gw-distill/scripts/compare.py` 为分数核算脚本，`gw-run/scripts/gw_flow.py` 为内容固定的静态参数化自治工作流脚本，支持 `Args` 接参、`with_budget` 封顶、Halt/Fail 熔断回滚与质疑共同前提归因及 IDE 扩展 `invoke_subagent` 降级）。
- `agents/gw-verifier.md`：独立只读验收子智能体（`commandExecutionPolicy: sandbox`、`inheritMcp: false`、`inheritCustomizations: false`，仅 `read_file` / `run_command` / `manage_task` / `send_message`，内置唯一安全核心事实与 5 级确信度阶梯）。
- `rules/groundwork-state.md`：`trigger: glob`（`.groundwork/state.md, **/.groundwork/state.md`），≤20 行条件纪律。
- `hooks.json` & `scripts/gw-{session-start,stop-check}.mjs`：跨平台零依赖纯 Node ESM 条件状态钩子（O(1) 顶层检查不扫全盘，非 Groundwork 目录毫秒级静默放行、零临时文件且不拦截工具调用；已接入项目负责单仓及 Monorepo 多工作区冷启动提醒、按路径独立防覆盖基线快照，以及 4 重防误伤护栏下的 `state.md` 硬契约快检）。
- `resources/{templates,hooks,automations}/`：双形态状态模板、决策日志模板、便携+可选中央委托安全钩子、3 套长期后台自动化配方。
- `examples/01`–`07`：7 套 100% 脱敏可运行演练场（软件研发重构、账目对账与 SOP 瘦身、云服务器安全运维、高敏私密档案归档、专业 PPT 与对外草稿、网络工程封存基线与防锁死变更、存量台账全链路治理）。
- `docs/`：`SPEC.md`、`HEADLESS_CONTRACT.md`、`FEEDBACK_AND_OPTIMIZATION.md`、`INSTALL_AND_UNINSTALL.md`、`END_TO_END_GUIDE.md`、`CASE_MULTI_WINDOW_OPS.md`、`PROMPT_PLAYBOOK.md`、`SCENARIOS.md`、`EVOLUTION.md`。
- `scripts/{validate.py,test_validate.py,test_v2_engine.py,sync_to_project.py,gw_protocol.py,gw_land.py,gw_ledger.py,gw_evolve.py,gw-session-start.mjs,gw-stop-check.mjs,test_hooks.mjs}` & `.github/`：纯 Python 标准库校验器（含插件总定制预算守卫）、v2.0 自治协议与错误预算自动降级（`gw_protocol.py`）、Git/非 Git 双驱动统一落盘回滚与确定性防作弊硬审计（`gw_land.py`）、本机 0600 严格白名单脱敏账本/一屏摘要与一键零隐私反馈单（`gw_ledger.py` `digest` / `feedback-report`）、跨项目摩擦聚类与分级进化引擎（`gw_evolve.py`）、反向破坏与隐私穿透测试、项目镜像同步与多仓只读版本巡检脚本、跨平台条件钩子与 Node 单测，以及 Linux + Windows 双系统 GitHub Actions CI/Release。

---

## 4. 验收标准（Definition of Done）

1. `PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/validate.py` 全部检查项 `OK`（含 `plugin.json` 官方 v1 Schema 与 `description <= 160`、`hooks.json` 与脚本 `0755` 权限、7 个技能/子智能体/规则格式与插件总定制预算守卫、README 表格与链接同步、100% 脱敏扫描）。
2. `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s scripts -p 'test_*.py' -v` 与 `node --test scripts/test_hooks.mjs` 全部通过（含正反边界、多工作区控制面、只读多仓 `--check-list` 与故障注入测试），且 `.github/workflows/validate.yml` 覆盖 `ubuntu-latest` + `windows-latest` 双系统矩阵。
3. 若本机装有 Antigravity CLI，`agy plugin validate --strict --json .` 返回 `findings: []`。
4. `python3 -B skills/gw-distill/scripts/compare.py` 正向与异常用例实测通过，全部 7 套演练场 `verify_case.py` 在 Linux/Windows 均可运行并精准检出预期缺陷/规则。
