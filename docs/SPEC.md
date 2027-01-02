# Groundwork · Antigravity 原生通用项目管理插件技术规格书（SPEC）

> - **插件标识**：`name: "groundwork"` · `displayName: "Groundwork"` · 技能前缀：`/gw-*`
> - **作者与仓库**：`Ben` · `https://github.com/sevilx/groundwork` · **MIT License**
> - **语言与脱敏原则**：中文主力（`plugin.json` 保留英文规范关键词）；**100% 通用开源脱敏**，严禁包含任何真实主机名、域名、内网路径、真实 MAC/IP、密钥或隐私数据。

---

## 1. 项目定位与验收目标（Goal & Non-Goals）

### Goal（做什么）
打造一套**纯净、精简、全场景通用的 Antigravity 原生项目管理插件**，同时服务于**新建项目**与**占比 80% 的存量已建成项目维护/优化**：
1. **覆盖全领域工作与生活事务**：软件/工具研发、公司账目审计核算、专业 PPT 生成、云服务器安全运维、网络工程架构维护（路由器/防火墙/VLAN/基线封存）、高敏家庭医疗与个人档案维护、公司业务自动处理、文员文档归档及未来更多未列举场景。
2. **发挥 Antigravity 全组件原生能力且零默认侵入**：6 个高正交通用技能（精简主入口 + `references/` 按需分流）+ 独立只读验收子智能体 `gw-verifier` + 仅在 `.groundwork/state.md` 存在时激活的条件规则 + 放于 `resources/` 下按需启用的双形态状态模板、安全钩子与长期后台自动化配方。
3. **融合实战级防翻车与跨框架兼容机制**：
   - `Adopt-Existing`：自动探测并轻量链接存量项目已有的 `docs/SPEC.md` / `STATUS.md` / `DECISIONS.md`，绝不制造双真相源；
   - **独立可用 + 柔性协同**：单装即用；环境已有领域专业技能时顶层管节奏与验收、执行交棒给专业技能；
   - **双会话模式**（`[只读咨询]` 默认 vs `[单窗口落盘]` 串行写入）+ **多端接力与共享标签**（`[Local]` / `[Remote]` / `[Automation]` / `[Shared]`）；
   - **4 类通用实物证据** + **隐私分级 × 4 级动作可逆性（含防锁死 Lockout Hazard）** + **已封存基线不变量 & 禁区提醒** + **正反双向验收 & 长时浸泡复检** + **原件只读 & Draft-First 草稿优先**；
   - **4 项进阶工程防线**：连续失败 2 次自动熔断记日志、财务/医疗/合同事实零编造出处锚点（缺失标 `UNVERIFIED`）、交付收尾临时产物清理提醒、`.groundwork/` Git 隐私分层策略。
4. **配套全生命周期文档、存量优先 Prompt 指令库与 6 套可运行演练场**：
   - `docs/INSTALL_AND_UNINSTALL.md`（全端安装/停用/卸载/热重载/升级回滚/残留清理）；
   - `docs/PROMPT_PLAYBOOK.md`（35 条场景直达可复制中文 Prompt，70% 聚焦存量项目维护）；
   - `docs/SCENARIOS.md`（8 大跨领域速查表）与 `docs/EVOLUTION.md`（短/长命层试金石、新模型剪枝 SOP、生产锁版本隔离）；
   - `examples/01`–`06`（6 套 100% 脱敏可运行演练场，每套自带客观裁判脚本 `verify_case.py` 与 `WALKTHROUGH.md`）。

### Non-Goals（不做什么）
- 不兼容 `.claude-plugin/` / `.cursor-plugin/`；
- 不硬编码任何具体模型名或版本号；
- 不放重型全局 `always_on` 规则，不在插件顶层挂载会触发强制审批弹窗的 `sidecars/`，不内置全局强制阻断 `hooks.json`；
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
    DS --> OUT[".agents/skills/ · hooks.json<br/>24KB冷热分层 · 自动化配方 · 清理提醒"]
```

---

## 3. 核心目录与模块边界

- `plugin.json` & `assets/logo.svg`：Antigravity 官方 v1 Schema 插件清单与 1:1 矢量图标。
- `skills/gw-{align,reframe,pilot,untangle,verify,distill}/`：6 个通用技能（每份 `SKILL.md` 均含退场条件与双场景可复制提示词；重分支下沉至 `references/`；`gw-distill/scripts/compare.py` 为纯标准库分数核算脚本）。
- `agents/gw-verifier.md`：独立只读验收子智能体（仅 `read_file` / `run_command` / `manage_task` / `send_message`）。
- `rules/groundwork-state.md`：`trigger: glob`（`.groundwork/state.md, **/.groundwork/state.md`），≤20 行条件纪律。
- `resources/{templates,hooks,automations}/`：双形态状态模板、决策日志模板、便携+可选中央委托安全钩子、3 套长期后台自动化配方。
- `examples/01`–`06`：6 套 100% 脱敏可运行演练场（软件研发重构、账目对账与 SOP 瘦身、云服务器安全运维、高敏私密档案归档、专业 PPT 与对外草稿、网络工程封存基线与防锁死变更）。
- `docs/`：`SPEC.md`、`INSTALL_AND_UNINSTALL.md`、`PROMPT_PLAYBOOK.md`、`SCENARIOS.md`、`EVOLUTION.md`。
- `scripts/{validate.py,test_validate.py}` & `.github/`：纯 Python 标准库校验器、反向破坏测试、社区模板与 GitHub Actions CI/Release。

---

## 4. 验收标准（Definition of Done）

1. `python3 scripts/validate.py` 全部检查项 `OK`（含 `plugin.json` 官方 v1 Schema、6 个技能/子智能体/规则格式与体积限制、README 表格与链接同步、100% 脱敏扫描）。
2. `python3 -m unittest discover -s scripts -p 'test_*.py' -v` 全部通过（含反向故障注入测试）。
3. `python3 skills/gw-distill/scripts/compare.py` 正向与异常用例实测通过。
4. 全部 6 套 `examples/01`–`06` 的 `verify_case.py` 均实测可运行并精准检出预期缺陷/规则。
5. 独立只读核对全仓文件、MIT 溯源与脱敏红线，完成本地 `git init` 与干净初始提交（不自动 push）。
