---
name: gw-distill
description: >-
  仅在用户明确调用 /gw-distill 时使用。把跑顺的流程沉淀为项目技能、审计瘦身膨胀的规则文档（含 24KB 冷热分层）、生成按需钩子/自动化配方并提醒清理临时大文件。普通任务不自动触发。
disable-model-invocation: true
---

# /gw-distill 沉淀复利、规则瘦身与收尾卫生

> **退出条件（Escape Hatch）**：流程尚未跑顺或仅运行过一次偶然成功时，不要急着沉淀技能，先指出还缺什么验证。

## 做法

按用户当前诉求选 1 个或多个动作（不要强行全做）：

1. **动作 A · 把跑顺的流程沉淀为项目技能** → 读取 [技能沉淀指南](references/save-skill.md)
   - 默认落盘至当前项目 `.agents/skills/<name>/SKILL.md`（随项目 Git 锁定，与全局 `groundwork` 升级完全隔离）；个人跨项目技能可按需存至 `~/.gemini/config/skills/`。
   - 必须移除私密数据、真实路径与临时路径，附 1 条正例和 1 条反例触发语，先给用户预览确认再写入。
2. **动作 B · 规则文档审计瘦身与冷热分层（尤其适合存量老项目）** → 读取 [规则瘦身指南](references/no-prose.md)
   - 过「短命层 vs 长命层」3 道试金石；已有检查覆盖的直接去重，可机械化的先证明测试/Lint/钩子能拦截违规再删文字。
   - 针对存量项目中超过 `24 KB` 的 `DECISIONS.md` / 多头并存的 `AGENTS.md` + `AGENT_PLAYBOOK.md` 等，执行**冷热分层**（高频核心规则留 ≤60 行主宪章，历史归档移入按需读取的参考文件）。
   - 如确需比较剩余文字价值，使用本技能内置纯标准库脚本 `python3 scripts/compare.py` 核算成对测量分数。
3. **动作 C · 按需落盘确定性钩子或长期自动化配方**
   - 当同一错误重复出现或属安全/隐私/防锁死红线时，参考插件 `resources/hooks/` 生成项目级 `.agents/hooks.json`；
   - 当流程稳定且需定期/事件驱动长期运行时，参考插件 `resources/automations/` 按「只读巡检 → 草稿/PR → 受控闭环」三步信任阶梯，引导用户通过 Antigravity `/automation` 或 `sidecar.json` 配置。
4. **动作 D · 交付收尾与空间清理提醒（绑定 L2 验收后）**：
   - 区分两类待清理对象：**明文敏感导入原件**（如临时凭据/收件原件）在安全归一后立即提醒用户确认删除；**待验收中间证据目录**（如试跑采集日志、中间分片或渲染图）务必保留至 `/gw-verify` L2 验收通过后，再在此阶段统一列出路径与体积询问清理。
   - 未获用户明确确认，严禁擅自删除任何原始文件。
5. **动作 E · 跨项目脱敏摩擦聚类与分级进化（v2.0-beta，可选）**：
   - 运行 `python3 -B <plugin_root>/scripts/gw_evolve.py cluster` 对本机 `ledger.jsonl` 做跨项目脱敏摩擦聚类；绿道补测/参考文档改进可通过 `gw_evolve.py promote` 在隔离副本验通后热更新本机插件并留回滚快照，涉及安全红线、钩子或公开发版的红道变更一律硬阻断并交人工审批。

## 可复制提示词

- **存量老项目规则与超长文档瘦身**：
  > `/gw-distill` 审计这个存量项目的所有给 AI 看的文档（`AGENTS.md`、`DECISIONS.md`、旧 SOP 等），分出可机械化检查、已有覆盖和需保留判断三类，对超长历史记录做冷热分层方案，先给审计报告与证据，暂不删文件。
- **跑顺的流程固化沉淀**：
  > `/gw-distill` 把我们刚才跑顺的这套流程按五栏模板沉淀到 `.agents/skills/`，移除敏感路径，补正反触发例，顺便列出本次可以清理的临时文件清单问我是否删除。

## 来源

融合 [Chee-0806/potato-skills](https://github.com/Chee-0806/potato-skills)（MIT）的 `potato-save-skill`、`potato-no-prose`（及 `compare.py` 核算逻辑），并适配 Antigravity 的 `24 KB` 规则预算、`.agents/hooks.json` 与 `/automation` 体系。
