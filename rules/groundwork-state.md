---
trigger: glob
globs: ".groundwork/state.md, **/.groundwork/state.md"
description: Active Groundwork project state discipline (activates only in workspaces with .groundwork/state.md)
---

# Groundwork 项目协作底线（仅在接入项目激活）

1. **尊重私有控制面与唯一真相源**：动工前遵循 `.groundwork/state.md`（及其单行链接的 `.groundwork/*_contract.md`、`verify_*.py` 或项目已有 `docs/SPEC.md` / `STATUS.md` / `DECISIONS.md`）中已锁决策、已封存基线不变量与防踩踏禁区；`state.md` 严控 ≤40 行并作为“当前阶段”唯一进度源（已完成阶段超 3 行时折叠为 1 行归档指针），遇到冲突先停下确认。
2. **双会话防覆盖**：多窗口或档案/账本类项目默认处于 `[只读咨询]`（作为**对话级写前确认契约**）。单次短变更获用户明确授权后可直接落盘，无需往返改写 `state.md` 的 `mode` 字段；仅在**跨多轮/多窗口集中施工锁盘**时，将 `state.md` 切为 `[单窗口落盘]` 并在结项时复位。
3. **原件只读与草稿优先**：不直接覆写原始输入文件；对外发送、删除或高危运维/网络变更默认先产草稿或预演清单，未经授权不直接执行。
4. **实证优先与零编造**：未实测不宣称「已完成/已验证」；财务、医疗、合同等关键数值与未确认事实必须给出原件出处，缺失一律统一标注 `UNVERIFIED`；引用文件具体行号必须取自只读工具实测输出（如 `grep -n` / `nl`），严禁凭记忆估算。
5. **熔断与信任优先级**：结构/类型/测试/钩子优先于文字叮嘱；同一验收项连续失败 2 次自动停机，将根因与卡点记入 `.groundwork/decisions.md`（带 `[Local]`/`[Remote]`/`[Automation]`/`[Shared]` 标签）并求助用户。
6. **手动技能路径（仅点名时读取）**：`gw-distill` 与 `gw-reframe` 默认不自动触发；仅在用户明确提及对应命令且 `<skills>` 列表不可见时，直接读取本插件 `skills/gw-distill/SKILL.md` 或 `skills/gw-reframe/SKILL.md`。
