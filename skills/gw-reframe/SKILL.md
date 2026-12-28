---
name: gw-reframe
description: >-
  仅在用户明确调用 /gw-reframe 时使用。提供三档需求重写与破局：补专业术语重写、领域专家四问深化，或设挑战目标迫使重构方案。普通提问或直接执行任务不自动触发。
disable-model-invocation: true
---

# /gw-reframe 破局重写：更准、更深、或更大胆

> **退出条件（Escape Hatch）**：用户只是问某个术语的定义（如「页面吸顶叫什么」），直接一行回答，不启动本流程。

## 做法

1. **先识别用户需要哪一档（只选 1 档，绝不三档串台）**：
   - **档位 A · 补术语重写（Reframe）**：用户知道想要什么体验或结果，但说得太外行、叫不出专业名字 → 读取 [术语重框指南](references/reframe.md)。
   - **档位 B · 专家四问深化（Sharpen）**：已有方案太浅像通用套路（如 PPT、架构、报告、运营方案），想分清「可实验项」与「人的主观偏好」→ 读取 [专家深化指南](references/sharpen.md)。
   - **档位 C · 挑战破局（Delusional）**：常规做法只能小修小补，想用大胆但有约束与基线的目标逼出质变方案 → 读取 [量级挑战指南](references/delusional.md)。
   - 若用户未指定档位且意图模糊，只问一句：「你现在想**补专业词重写**、**按专家标准做深**，还是**定一个挑战目标逼出新方案**？」
2. **严格按对应参考文档执行，只交付改写后的需求/提示词**：
   - 停在改写与方案确认阶段，**未获明确授权不直接改代码、不改生产配置**。
   - 若改写产出高密度规格或工程契约，**不要硬塞进 ≤40 行的 `.groundwork/state.md`**；经确认后保存为 `.groundwork/<主题>_contract.md`，并在 `.groundwork/state.md` 中用单行指针链接，确保跨窗口无缝交接。

## 可复制提示词

- **新需求/外行描述补术语**：
  > `/gw-reframe` 从我的原始材料出发，帮我辨别真正的问题，教我 8–12 个能改变设计的专业术语并向相邻领域借词，重写一份高信号需求，暂不执行。
- **存量方案深化/破局**：
  > `/gw-reframe` 当前这份〔方案/PPT大纲/架构/流程〕太流于表面，请按领域专家四问帮我深化，把能通过小实验决定的部分和需要我拍板的主观偏好分开列清。

## 来源

整合 [Chee-0806/potato-skills](https://github.com/Chee-0806/potato-skills)（MIT）中的 `potato-reframe`、`potato-sharpen`、`potato-delusional` 及 Lauren Tan `@poteto` 的 `pstack` 原版思路，采用渐进式 `references/` 分流以节省 Antigravity 定制预算并防串台。
