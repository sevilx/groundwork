# Changelog

All notable changes to **Groundwork** will be documented in this file.

The format follows [Semantic Versioning](https://semver.org/):
- `PATCH` (`1.0.x`): 文案精简、错误修复、随新模型剪枝冗余说明
- `MINOR` (`1.x.0`): 向后兼容的新增参考文档、Prompt 案例或演练场
- `MAJOR` (`x.0.0`): 变更 `.groundwork/state.md` 契约结构、重命名技能或破坏性规则变更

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
