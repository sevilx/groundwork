# Changelog

All notable changes to **Groundwork** will be documented in this file.

The format follows [Semantic Versioning](https://semver.org/):
- `PATCH` (`1.0.x`): 文案精简、错误修复、随新模型剪枝冗余说明
- `MINOR` (`1.x.0`): 向后兼容的新增参考文档、Prompt 案例或演练场
- `MAJOR` (`x.0.0`): 变更 `.groundwork/state.md` 契约结构、重命名技能或破坏性规则变更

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
