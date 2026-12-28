---
schema: 1
updated: YYYY-MM-DD
source: "[Local]"
domain: software
privacy: internal
reversibility: draft-first
---
# 项目状态契约（研发/工具/系统变更型，严控 <=40 行）

## 1. 目标与非目标
- 目标：<一句话可验证结果>
- 非目标：<明确本次不做的事项>
- 控制面与已有真相源指针（Adopt-Existing）：`docs/SPEC.md` / `.groundwork/<topic>_contract.md`（如有）

## 2. 已锁决策、封存基线与禁区
- 隐私与防泄策略：`公开/内部`（可入 Git）或 `高敏私密`（已入 `.gitignore` / 同步与上传门禁拦截；禁放于公开外发子目录内）
- 封存基线不变量：<不可退化的性能、吞吐、隔离或兼容红线>
- 防踩踏禁区：<禁止触碰的配置、Web UI 开关或高危命令>

## 3. 验证入口与验收清单
- 验证命令/功能地图：`<pytest / .groundwork/verify_local.py / dry-run>`（未实跑须标 `(待实测)` 与端前提）
- [ ] 核心功能/正向行为达标（附可复查命令）
- [ ] 反向隔离/边界异常通过（附实证）
- [ ] 浸泡复检（如适用，24–48h 后核对基线指标）

## 4. 未决问题与叫停边界
- 必须停下问用户：原地删改、对外发送、防锁死网络/权限变更、同项连败 2 次
- 未决项：无
