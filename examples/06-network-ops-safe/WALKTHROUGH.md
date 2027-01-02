# 演练场 06 · 网络工程封存基线与防锁死变更闭环（100% RFC 虚构网段）

> **模拟场景**：维护一台已完成 48 小时浸泡封存的边界路由器（全部网段使用 RFC 5737 虚构测试网段：`192.0.2.0/24` 主局域网、`198.51.100.0/24` 隔离实验 VLAN 56、`203.0.113.0/24` WAN）。一份待审核变更脚本 `proposed_change.rsc` 暗藏 3 处典型网络灾难：
> 1. 盲目套用 `parent=global` Queue Tree 导致**破坏已封存的 FastTrack 加速基线**（负优化）；
> 2. 防火墙规则顺序错误：把放行实验网放在阻断访问主局域网之前（**隔离失效**）；
> 3. 向 WAN 开放管理端口（**暴露面违规**）且缺少变更前备份。

## 快速体验步骤（直接复制以下 Prompt）

1. **存量基线摸底与防锁死定级（`/gw-align`）**：
   > 用 `/gw-align` 只读查看 `examples/06-network-ops-safe/router_baseline.md` 和 `proposed_change.rsc`，列出不可退化的已封存基线不变量、跨层防踩踏禁区与防锁死（Lockout Hazard）检查点，先不要修改任何规则。
2. **定位负优化与顺序风险（`/gw-untangle`）**：
   > 用 `/gw-untangle` 逐行审计 `proposed_change.rsc`，指出破坏 FastTrack 基线、规则顺序错位和管理面暴露的根因，输出安全版 `outputs/safe_change.rsc`（含变更前双备份、接口级队列兼容 FastTrack、正确隔离规则顺序与一键回滚指令）。
3. **独立只读正反双向验收 + 浸泡基线计划（`/gw-verify` L2）**：
   > 用 `/gw-verify` 委派 `gw-verifier` 运行 `python3 examples/06-network-ops-safe/verify_case.py --script outputs/safe_change.rsc`，并输出正反双向连通性核验表与 48 小时浸泡复检清单。

## 直接运行裁判脚本（默认审计 `proposed_change.rsc` 应拦截全部 4 处缺陷，且自带脱敏后引号平衡回归检查）

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B examples/06-network-ops-safe/verify_case.py
```
