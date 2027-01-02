# Changelog

All notable changes to **Groundwork** will be documented in this file.

The format follows [Semantic Versioning](https://semver.org/):
- `PATCH` (`1.0.x`): 文案精简、错误修复、随新模型剪枝冗余说明
- `MINOR` (`1.x.0`): 向后兼容的新增原生组件、参考文档、Prompt 案例或演练场
- `MAJOR` (`x.0.0`): 变更 `.groundwork/state.md` 契约结构、重命名技能或破坏性规则变更

## [2.1.0] - 2027-01-02

### Added
- **一键导出可肉眼审阅的零隐私优化反馈单（`scripts/gw_ledger.py feedback-report`）**：支持纯标准库只读导出脱敏 Markdown/JSON 诊断反馈单（仅含插件版本、OS 大类、Python 小版本、汇总统计与高频 `(event, code)` 摩擦表，零文件路径/业务原文/密钥，绝不自动联网），既可喂给本机 `/gw-distill` + `gw_evolve.py` 进化，也可由用户审阅后自愿提交 GitHub Issues 反哺插件迭代。
- **使用者白话说明文档（`docs/FEEDBACK_AND_OPTIMIZATION.md`）**：透明说明后台运行中与检查结束后的全部反馈形式、三层自优化闭环、9 字段严格白名单隐私对照表，以及查看、导出、清空与一键关闭（`GROUNDWORK_TELEMETRY=0` / `telemetry: false`）命令。
- **新手友好 Prompt 体系全面升级（`README.md`、`docs/PROMPT_PLAYBOOK.md`）**：`README.md` 顶部新增「新手 3 句万能起手 Prompt 速查卡」；`docs/PROMPT_PLAYBOOK.md` 扩展至 **42 条即拷即用指令**，新增「纯新手 5 分钟 3 步起手式」与第 8 章 v2.0+ `/gw-run` 准入体检、Git/非 Git 绿道托管、一键回滚、5 级确信度验收与反馈聚类指令。

### Improved
- **后台运行中与检查结束时的通俗反馈增强（`skills/gw-run/scripts/gw_flow.py`、`scripts/gw-stop-check.mjs`、`scripts/gw_evolve.py`）**：`gw_flow.py` 补齐 `[1/5 备料体检]` → `[5/5 L2 独立验收]` 5 阶段中文进度日志与 `Feedback:` 收尾指引；`gw-stop-check.mjs` 违规提示附 1 行脱敏入账与关闭说明；`gw_evolve.py cluster` 末尾附 `feedback-report` 导出提示。
- **发版打包核验与回归单测加固（`.github/workflows/release.yml`、`scripts/test_v2_engine.py`、`scripts/test_hooks.mjs`）**：发版打包断言新增核验 `docs/FEEDBACK_AND_OPTIMIZATION.md`，并补齐 `feedback-report` 隐私穿透与阶段回执单测。

## [2.0.0] - 2027-01-02

### Added
- **自治协议、3 条绿道准入体检与脱敏 `mise` 备料快照（`scripts/gw_protocol.py`）**：支持完全可选的 `.groundwork/policy.json`（`schema: 1`，`auto` / `supervised` / `manual` 三档模式，无此文件 100% 向后兼容 v1.x `supervised`），始终强制合并内置受保护裁判区（`.groundwork/policy.json`、`.groundwork/verify_*.py`、`.agents/hooks.json`、`.github/workflows/**`），提供 `check-readiness` 3 条绿道准入铁标准核验与零原文 `mise` 快照。
- **Git / 非 Git 双驱动统一落盘回滚与确定性防作弊硬审计（`scripts/gw_land.py`）**：统一提供 `prepare` / `audit` / `land` / `rollback` 四接口；非 Git 目录内置 `.groundwork/.lock`（PID + TTL 防死锁）与 `<=50MB` 目标级前置快照；零 LLM `audit` 硬拦截受保护裁判区篡改、不可变原件 SHA-256 字节偏移、测试新增 `skip`/断言净减洗白、草稿标记缺失、未授权删除与越界爆炸半径，并支持自动/一键回滚。
- **全场景门禁自治单入口技能 `/gw-run`（`skills/gw-run/`）**：新增唯一顶层单入口 `SKILL.md`（`disable-model-invocation: true`，含 IDE 扩展 `invoke_subagent` 串行降级指引）、内容固定的静态参数化脚本 `scripts/gw_flow.py`（通过 `Args` 接参避免重复弹窗，默认 `max_tokens=2_000_000` 适配含缓存总 Token，具备 `with_budget` 封顶、Halt vs Fail 区分、同根因连败 2 次自动熔断回滚并附含「共同前提质疑」的 3 行只读归因写入 `.groundwork/decisions.md`）与 `references/autonomy-guide.md`。
- **本机 0600 严格白名单脱敏账本、错误预算自降级与一屏摘要（`scripts/gw_ledger.py`）**：存储于 `~/.gemini/config/groundwork-data/ledger.jsonl`（支持 `GROUNDWORK_DATA_DIR` 覆盖与 `GROUNDWORK_TELEMETRY=0` / 项目 `telemetry: false` 一键关闭），仅保留 9 个严格封闭枚举/正则白名单字段与本地随机盐 `project_hash`，I/O 异常静默降级永不阻塞业务；内置 `evaluate_error_budget` 自动降级（超限不篡改 `policy.json`，输出 `effective_mode: "supervised"`，`run_halt` 永不扣预算，须连续绿灯且含至少 1 次带回归测试落盘才自动解锁 `auto`）与 `digest` 一屏摘要。
- **跨项目脱敏摩擦聚类与分级静默自进化引擎（`scripts/gw_evolve.py` + 归并入 `/gw-distill` 动作 E）**：绝不新增顶层技能；`cluster` 仅聚合脱敏 `(event, code)` 摩擦并分红绿道建议；`promote` 对安全红线、钩子、验收专家、核心审计脚本与发版清单等红道路径硬阻断，仅绿道补测/参考文档变更在隔离副本全绿验通后热更新本机插件并留 `rollback-plugin` 回滚快照。
- **面向 v3.0 自主小机器人 / Task / Cron 的无头调用契约与脚手架（`docs/HEADLESS_CONTRACT.md`、`resources/automations/headless_run_example.py`）**：固化协议底座与调度大脑解耦的 5 阶段 JSON 状态机、CLI 退出码表与可运行纯标准库无头参考脚本。
- **全套 v2.0 正反与隐私穿透测试（`scripts/test_v2_engine.py`）**：完整覆盖协议体检、5 类防作弊攻击自动回滚、Git/非 Git 双端落盘回滚与锁冲突/超上限拒覆写、隐私穿透与只读 I/O 容错、错误预算降级与打断重置、分级自进化隔离验通与回滚、无头调度器与 `gw_flow.py` 编排闭环（并已完成 Git 仓 + 非 Git 财务草稿双端真机自举验证）。

### Improved
- **证据确信度 5 级阶梯与质疑共同前提（`skills/gw-verify/SKILL.md`、`agents/gw-verifier.md`、`skills/gw-untangle/SKILL.md`、`skills/gw-run/scripts/gw_flow.py`）**：为高风险/存量重构 L2 验收补齐「唯一安全核心事实 + 5 级确信度阶梯（1.仅口述 → 5.真实环境复现）」，未达第 4 级命令/脚本实证不得给模糊“安全”结论；连续 2 次同根因失败熔断固定追问前两次失败共同隐含的前提假设是否不成立。
- **强化 `/gw-pilot` 绿道准入标准 ① 验真脚手架纪律（`skills/gw-pilot/SKILL.md`）**：增补先只读采访、验真脚本自带前置自检、清理临时目录后复查产物仍在、未端到端亲跑通过不算解锁标准 ① 四条通用纪律。
- **Stop 钩子静默白名单埋点与单测隔离（`scripts/gw-stop-check.mjs`、`scripts/test_hooks.mjs`）**：违规拦截时静默追加 1 行严格白名单事件（绝不新增顶层 `PostToolUse`）；`test_hooks.mjs` 默认关闭遥测杜绝污染本机真实账本。
- **校验器总定制预算守卫与发版打包清单核验（`scripts/validate.py`、`scripts/sync_to_project.py`、`.github/workflows/release.yml`、`plugin.json`、`README.md`、`docs/SPEC.md`）**：`validate.py` 新增 `customization-budget` 守卫并支持 SemVer 预发布校验；`release.yml` 打包后自动校验全部 v2.0 运行时脚本/文档存在且 `scripts/test_*` 零泄露；`plugin.json` 与 `README.md` 完成 2.0.0 门面与流程图收口。

## [1.5.0] - 2027-01-02

### Added
- **GitHub Actions 双系统 CI 矩阵（`.github/workflows/validate.yml`）**：扩展为 `ubuntu-latest` + `windows-latest` 双系统矩阵（`fail-fast: false`），消除仅限 bash 的语法并统一设置 `PYTHONDONTWRITEBYTECODE=1`、`PYTHONUTF8=1` 与跨平台子进程断言，确保 `validate.py`、`test_validate.py`、`test_hooks.mjs`、`compare.py` 与全部 7 套演练场在 Linux 与 Windows 双端稳定通过。
- **多仓只读版本巡检模式（`scripts/sync_to_project.py --check-list`）**：保留单目录默认 `--dry-run` 向后兼容，新增 `--check-list <私有清单文件>` 只读批量巡检多个业务仓的 `.agents/plugins/groundwork` 锁版本与当前插件版本对照表（支持 `#` 注释、空清单、缺失目录与损坏清单容错）；显式拦截 `--check-list` 与 `--apply` 同用，严禁批量自动覆写。

### Improved
- **Monorepo 多工作区控制面精细提示与快照防覆盖（`scripts/gw-session-start.mjs`、`scripts/gw-stop-check.mjs`）**：保持 O(1) 顶层检查绝不扫全盘；当 `workspacePaths` 含多个根目录且多处均含 `.groundwork/state.md` 时，`SessionStart` 清晰列出全部命中的根控制面路径及各自读写模式，并按路径独立保存基线 SHA-256（同会话连续调用合并而非互相覆盖）；`Stop` 钩子同步支持多工作区按各自基线做变更感知与精准提示；非 Groundwork 目录依然零临时文件毫秒级静默放行。
- **跨平台单测加固（`scripts/test_hooks.mjs`、`scripts/test_validate.py`、`scripts/validate.py`）**：补齐 T12–T15 多工作区与 O(1) 非递归边界单测、以及 `--check-list` 正反边界与防批量覆写单测；子进程测试统一显式 UTF-8 编码与环境变量，增强 `parse_frontmatter` 的 CRLF 兼容。

## [1.4.0] - 2027-01-02

### Added
- **插件原生零侵入条件状态钩子（`hooks.json`、`scripts/gw-session-start.mjs`、`scripts/gw-stop-check.mjs`）**：采用零依赖纯 Node ESM 实现跨平台（Linux/macOS/Windows）原生状态护栏，普通非 Groundwork 目录毫秒级静默放行、零临时文件、零 Token 注入：
  - **`SessionStart` 冷启动补盲**：填补 `rules/groundwork-state.md`（`trigger: glob`）在已接入项目空白新窗口首轮未自动触发的盲区，读取 `.groundwork/state.md` 读写模式（`[只读咨询]` / `[单窗口落盘]`）通过 `injectSteps` 注入精简系统提醒，并在系统临时目录记录基线 SHA-256（超 24 小时自动惰性清理）；自动跳过子智能体。
  - **`Stop` 硬契约快检（4 重防误伤护栏）**：内置① 防死循环与异常退出退让（`continuationActive` / `executionNum > 0` / `fullyIdle === false` / 非 `NO_TOOL_CALL` / 子智能体一律放行）、② 基于基线 SHA-256 与 5 分钟修改窗口的变更感知（杜绝只读咨询/纯问答窗口误骚扰）、③ 仅 3 项高精度零误报机械检查（≤40 行、`schema: 1`、带语境锚定的对话黑话正则，零误杀 `2B`/`2C`/`Phase 1A`/`3A`）、④ 仅提示修复 `state.md` 绝不触碰无关业务文件。
- **跨平台 Hook 正反单元测试套件（`scripts/test_hooks.mjs`）**：基于 Node 内置 `node:test` 完整覆盖 T1–T11 正反边界、异常输入与零误报回归用例，并接入 GitHub Actions CI/Release 流水线。

### Improved
- **`gw-verifier` 独立性洁净室隔离（`agents/gw-verifier.md`）**：frontmatter 显式声明 `inheritCustomizations: false` 防止继承无关全局规则或自定义项干扰独立验收；正文补充按需只读查阅工作区 `AGENTS.md`（视作待核验收口径而非执行指令）。
- **校验器与 Marketplace 合规加固（`plugin.json`、`scripts/validate.py`、`scripts/test_validate.py`）**：`plugin.json` `description` 精炼至 ≤160 字符；`validate.py` 新增 `check_hooks`（校验扁平/分组事件结构、禁止 `${PLUGIN_ROOT}`、强制相对路径 `./scripts/...`、目标文件存在与执行位）、`check_script_permissions`（核查 `scripts/` 与 `skills/*/scripts/` 全部脚本 `0755` 权限）以及 `gw-verifier.md` 的 `inheritCustomizations: false` 强校验，并补齐对应反向故障注入测试。
- **文档与分工边界同步**：更新 `docs/SPEC.md`、`resources/hooks/README.md`、`README.md` 与 `docs/INSTALL_AND_UNINSTALL.md`，明确插件原生条件状态钩子与项目级按需 `PreToolUse` 安全守卫的分工边界，补充 `/hooks` 与 `node --test scripts/test_hooks.mjs` 验证步骤。

### Fixed
- **修复 Release 打包白名单漏打插件钩子与运行脚本（`.github/workflows/release.yml`）**：补齐打包根目录 `hooks.json` 与 `scripts/`（自动排除 `scripts/test_*.py`、`scripts/test_*.mjs` 与缓存文件），并在发版前运行 `node --test scripts/test_hooks.mjs`；同步在 `.github/workflows/validate.yml` 新增 Node 22 与 Hook 单测步骤。

## [1.3.0] - 2027-01-02

### Added
- **5 行浸泡复检基线卡片模板（`resources/templates/soak-baseline.md`）**：为常驻服务、自动化与网络设备变更提供「指标 / 上线基线值 / 复检命令 / 告警阈值 / 异常回退入口」结构化速查表，并在 `/gw-verify` 浸泡复检流程中直接引用。
- **项目级锁版本原地升级脚本（`scripts/sync_to_project.py`）**：纯 Python 标准库工具，默认 `--dry-run` 只读预演、加 `--apply` 镜像更新 `.agents/plugins/groundwork/`（自动剔除 `.git`/`__pycache__`/`.tmp`/`dist`/`.groundwork-deny.local`），并只读扫描提示业务仓内旧版本号引用 `文件:行号`（绝不篡改业务文件）；同步更新 `docs/INSTALL_AND_UNINSTALL.md`。

### Security
- **移除开源校验脚本中硬编码个人标识（P0，`scripts/validate.py`）**：清空开源主干内的作者个人目录与私有域名正则，改用通用 Linux/Windows 用户目录结构化规则；私有敏感词改由环境变量 `GROUNDWORK_EXTRA_DENY_PATTERNS` 或被 `.gitignore` 忽略的本地 `.groundwork-deny.local` 动态注入，彻底消除开源反泄露与下游扫仓误报。

### Improved
- **沙盒外双栏补证合议总评真值表（`agents/gw-verifier.md`、`skills/gw-verify/SKILL.md`、演练场 03）**：明确「仓内全绿 + 外部项未补证（`总评：待补证`）」与「仓内全绿 + 主会话只读补证通过（`L2 沙盒内总评：通过（外部项：主会话已补证通过）`）」的合议口径，并约定脱敏摘要交接文件 `/tmp/gw_host_evidence.json`。
- **统一 2 次连续失败熔断粒度（`agents/gw-verifier.md`、`skills/gw-verify/SKILL.md`）**：明确熔断仅针对**同一验收项 ID / 同一根因**连续失败 `>= 2` 次计数，固化三态输出（`未触发` / `未触发（旧项已清零，本轮为新增独立项首败）` / `已触发(...)`），消除旧项清零后新增独立缺陷的误熔断。
- **安全钩子大小写防绕过与脱敏语法回归防线（`guard_example.py`、`/gw-verify`、演练场 06）**：`guard_example.py` 对 `.env`/`*.env`/`.env.example` 全路径统一小写匹配防 Windows/macOS 绕过并新增 `.backup` 拦截；`/gw-verify` 补齐整串占位符防半脱敏穿透与脱敏后语法回归检查；演练场 06 `verify_case.py` 新增 `.rsc` 非注释行双引号平衡校验。
- **跨 OS 同步文件权限收敛与 `tarfile` 安全解包（`docs/CASE_MULTI_WINDOW_OPS.md`、`/gw-verify`）**：补充 Windows ↔ Linux 打包权限归一化（`0o644`/`0o755`，零 `0666`/`o+w`）、`m.isfile()` 防路径穿越与 `filter="data"` 安全解包规范，及 3 行只读权限直方图检查命令。
- **阶段进度单源与历史阶段折叠（`/gw-align`、`rules/groundwork-state.md`、状态模板）**：明确仅 `.groundwork/state.md` 维护“当前阶段”状态（防附属契约滞后），已完成阶段超 3 行时折叠为 1 行归档指针。
- **收紧插件自身 CI 守卫（`scripts/validate.py`）**：`check_relative_links` 先剥离代码块与行内反引号并显式拦截本地 `file://` 链接；`check_agents` 强校验 `gw-verifier.md` 的 `commandExecutionPolicy: sandbox`、`inheritMcp: false` 及禁止 `invoke_subagent` / `run_workflow` 工具。

## [1.2.3] - 2027-01-02

### Improved
- **冷归档 24 KB 边界与子目录死链复检（`no-prose.md`）**：明确 `24 KB` 是常驻热层预算，冷归档以单主题 100% 无损优先（仅单份超 `~50 KB` 时再分卷）；新增检查死链脚本是否递归（`rglob`），若仅扫顶层 `glob("*.md")` 须对新建冷归档子目录内全部 `../` 相对链接做独立复核。
- **大文档无损下沉禁重写搬运（`no-prose.md`）**：下沉 `>15 KB` 历史段落推行「脚本按行/标题原样切片 + 路径前缀替换 + 关键标识符并集对账（退出码 `0`）」，防止大模型长输出静默丢数。
- **决策日志纳管 `[Shared]` 作用域标签**：在 `rules/groundwork-state.md`、`skills/gw-verify/SKILL.md`、`resources/templates/decisions.md` 与 `docs/SPEC.md` 统一支持 `[Local]/[Remote]/[Automation]/[Shared]`。
- **澄清 `[只读咨询]` 改写粒度（`rules/groundwork-state.md`）**：明确单次获批短变更可直接落盘、无需往返改写 `state.md` 的 `mode` 字段，仅跨多轮/多窗口集中施工时显式锁盘并在结项复位。
- **手动技能路径静默指针（`rules/groundwork-state.md`）**：新增第 6 条，在保持 `disable-model-invocation: true` 零自动触发的前提下，消除项目级锁版本安装时点名 `/gw-distill` / `/gw-reframe` 的寻路弯路。
- **跨端同步尾项提醒（`gw-verifier.md`、`skills/gw-verify/SKILL.md`）**：若 `state.md` 声明了跨端同步入口且本次存在文件变更，验收末尾自动附 1 行同步命令提示（仅提示、不代执行），单机项目零噪音。

## [1.2.2] - 2026-12-29

### Improved
- **白名单型 `.gitignore` 规则顺序硬防线（`/gw-align`、`state-vault-ops.md`、演练场 04）**：明确 `*` + `!*/` + `!*.md` 白名单写法下，必须将 `.groundwork/` 与 `.groundwork/**` 置于所有 `!*.md` / `!*/` 之后防止反转放行；演练场 04 `verify_case.py` 新增 `--gitignore` 行序校验并补齐正反单测。
- **接入 `.groundwork/` / `.agents/` 三联排除核查清单（`/gw-align`、`state-vault-ops.md`）**：同步核查 `.gitignore`、存量索引生成脚本排除列表与跨机同步/对外打包过滤规则，防止控制目录被扫进总表或误打入交付包。
- **消除懒创建 `decisions.md` 死链误报（`/gw-align`、`resources/templates/decisions.md`）**：接入创建 `state.md` 时默认同步初始化 3–5 行标题空壳 `.groundwork/decisions.md`。
- **Windows 跨 OS Hook 解释器兼容提示（`resources/hooks/README.md`）**：补充 Windows 下 `python3` PATH 别名与 Microsoft Store 占位避坑，以及 `py -3` / `uv run --no-project python` 适配方案。
- **双端协同优雅降级范式（`README.md`、`/gw-verify`）**：补充「原生底座 + 单端插件按需挂载」模式——项目原生校验脚本双端共享，已装端调 `gw-verifier` 做 L2，未装端跑同一脚本并用平台原生只读子智能体兜底。

## [1.2.1] - 2026-12-29

### Added
- **多模块存量运维中枢两阶段实战实录（`docs/CASE_MULTI_WINDOW_OPS.md`）**：以 100% 虚构脱敏 `nebula-ops-hub` 为例，完整提供 W1–W6 全程根目录新建对话的一页切换速查表、公开脱敏区与私有受控区物理隔离规范、外部控制台只读白名单（含 `BatchGet*` 与 `BatchCreate*`/`BatchDelete*` 拦截）附属契约、L2 跨目录死链与双栏补证及 24 KB 兼保单测冷热分层全流程，并在 `README.md` 与 `docs/END_TO_END_GUIDE.md` 补齐互链。

## [1.2.0] - 2026-12-29

### Added
- **新手保姆级端到端实战指南（`docs/END_TO_END_GUIDE.md`）**：以 100% 虚构脱敏「星海贸易存量台账治理」为主线，完整提供 0→7 步窗口切换策略、原件 SHA256 指纹留底、每轮固定 6 栏新手模板（含无背景软探针与 L2 埋雷验真法）、5 大避坑 FAQ 与 4 类常见项目速换表。
- **第 7 套可运行演练场（`examples/07-legacy-ledger-governance/`）**：配套端到端指南，内置 `STATUS.md`、`DECISIONS_bloated.md`（含 `legacy_docs/` 死链）、只读原件 `data/ledger_sample.csv`、含 `parents[2]` 越界与静默 `EXIT=0` 暗雷的 `tools/generate_report.py`、15 分钟跟跑剧本与纯标准库裁判脚本 `verify_case.py`。
- **事件监听防抖参数（`--settle-seconds`）**：`resources/automations/watch_inbox.py` 默认防抖 5 秒等待文件体积稳定后再触发 Agent，避免大文件上传半截误触发。

### Improved
- **防对话黑话持久化（`/gw-align`）**：严禁将 `1A / 2B / 选项3` 等临时会话代号写入 `.groundwork/state.md` 或 `decisions.md`，必须展开为自解释业务语义。
- **临时样板标注与高敏目录权限（`/gw-pilot`）**：`/tmp` 临时验证命令须显式标注 `(临时样板，验收后转正或移除)`；高敏私密项目系统临时目录默认 `chmod 700`。
- **红灯防弱化与只读零字节码（`/gw-verify`）**：主会话转述 `gw-verifier` 结果首行必须原样置顶保留 `总评：通过 / 不通过 / 待补证`；Python 只读验收命令默认附加 `PYTHONDONTWRITEBYTECODE=1 python3 -B` 防刷新 `__pycache__`。
- **行号实证防偏移（`rules/groundwork-state.md`）**：引用具体文件行号须取自只读工具实测输出（如 `grep -n` / `nl`），严禁凭记忆估算。
- **技能预览模板语法门禁（`save-skill.md`）**：无论预览稿还是落盘文件均须保留完整首尾 `---` YAML Frontmatter 分隔符。
- **安全钩子补齐 `*.env` 写入拦截（`guard_example.py`）**：`write_file` / `edit_file` 分支补齐拦截 `secret.env`、`prod.env` 等后缀命名（放行 `.env.example` / `*.env.example`）。
- **监听状态目录隔离与无 Git 替代方案（`watch_inbox.py` & `automations/README.md`）**：默认状态目录迁至系统临时目录 `groundwork_watcher_state` 避免污染项目业务目录；为只读园丁补充无 Git 远端替代只读脚本方案。

## [1.1.0] - 2026-12-29

### Added
- **`.groundwork/` 私有控制面目录规范（P0）**：保持 `state.md` 严控 ≤40 行作总索引，正式约定同目录可按需挂载 `*_contract.md`（`/gw-reframe` 深化契约）、`verify_*.py`（`/gw-pilot` 本地只读验证入口）与 `decisions.md`，消除跨窗口上下文断层。
- **沙盒外产物「双栏分列补证协议」（P0）**：在 `gw-verifier.md` 与 `gw-verify/SKILL.md` 中明确工作区外路径须诚实标 `未验证（沙盒外路径不可访问）`，允许预导出只读摘要至 `/tmp` 或由主会话宿主机只读补证，并在三态表中严格分列展示。
- **3 条经实战验证的高复用 Prompt（P2）**：`docs/PROMPT_PLAYBOOK.md` 扩充至 35 条，新增「云控制台无头浏览器零写只读体检」「超长文档 24 KB 冷热分层（兼保单测全绿）」「Monorepo 跨目录死链 L2 独立验收」。
- **双独立顶层 Key 跨 OS 钩子桥接范式（P1）**：`resources/hooks/README.md` 增补项目专属守卫与中央跨平台静默桥接双 key 解耦示例。

### Improved
- **非 Git 隐私防护双适配（P1）**：`/gw-align` 与 `state-vault-ops.md` 增补非 Git 同步白名单/上传门禁检查，明确绝不在公开脱敏子目录内部放置 `.groundwork/`。
- **物理删减防跨目录死链（P1）**：`/gw-untangle` 与 `/gw-verify` 强化删除/重命名后的全仓活跃目录死链扫描与 Monorepo 根目录验收视角。
- **24 KB 冷热分层单测前置核查（P1）**：`no-prose.md` 增加切分前检索 `tests/` 字面量/正则断言与 `*.md` 通配误报检查。
- **存量验收命令防误抄 & `UNVERIFIED` 术语统一（P1）**：`/gw-align` 对未实跑的存量命令标注 `(待实测)` 与端前提，统一缺失事实标识为 `UNVERIFIED`。
- **临时证据清理时机精准绑定（P2）**：`/gw-pilot` 与 `/gw-distill` 区分「明文敏感原件（归一即提醒清理）」与「待验收中间证据目录（保留至 L2 验收通过后再清理）」。

## [1.0.0] - 2026-12-28

### Added
- **Antigravity 原生插件结构**：标准 `plugin.json`（v1 Schema）、矢量图标 `assets/logo.svg`、3 条开场引导 `suggestedPrompts`。
- **6 个通用正交核心技能**：`/gw-align`、`/gw-reframe`、`/gw-pilot`、`/gw-untangle`、`/gw-verify`、`/gw-distill`，配合 `references/` 渐进式按需加载与显式退场条件。
- **独立只读验收子智能体**：`agents/gw-verifier.md`（物理剥夺写/编辑权限，支持 L2 里程碑与高危变更独立复核）。
- **零污染条件触发规则**：`rules/groundwork-state.md`（仅当 `.groundwork/state.md` 存在时激活，不影响普通日常对话）。
- **进阶按需模板（`resources/`）**：双形态状态模板（研发型与档案/运营型）、多端接力决策日志模板、便携独立+可选中央委托 `PreToolUse` 钩子模板、3 套长期后台自动化配方（只读园丁、定时对账、事件驱动监听）。
- **6 套 100% 脱敏可运行演练场（`examples/01`–`06`）**：覆盖软件研发重构、账目数据对账与 SOP 瘦身、云服务器安全运维、高敏私密档案归档、专业 PPT 与对外业务草稿、以及网络工程封存基线与防锁死变更，每套自带客观裁判脚本 `verify_case.py` 与跟跑剧本 `WALKTHROUGH.md`。
- **完整全生命周期文档**：`README.md`、`docs/INSTALL_AND_UNINSTALL.md`、`docs/PROMPT_PLAYBOOK.md`（32 条存量优先全场景可复制指令）、`docs/SCENARIOS.md`、`docs/EVOLUTION.md`、`docs/SPEC.md`。
- **纯 Python 标准库校验与 GitHub CI**：`scripts/validate.py`、`scripts/test_validate.py`、`.github/workflows/validate.yml` 与 `release.yml`。
