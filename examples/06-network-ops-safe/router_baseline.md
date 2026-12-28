# 虚构实验室路由器已封存基线（100% RFC 5737 测试网段）

> 状态：48 小时连续浸泡实测零报错封存版（**严禁套用冲突模板进行负优化**）

## 1. 网段映射（RFC 5737 文档专用测试网段）
- 主局域网 `bridge-lan`：`192.0.2.1/24`（仅允许来自 LAN 的 SSH/HTTPS 管理访问）
- 隔离实验网 `vlan56-lab`：`198.51.100.1/24`（测试机 MAC `02:00:00:00:00:10`）
- 模拟 WAN 出口 `ether-wan`：`203.0.113.1/24`

## 2. 已封存基线不变量（Do-Not-Regress）
1. **双栈 FastTrack 必须保持启用**（命中率 ≥98%）：上行整形仅允许挂载物理 WAN 接口级队列（如 `queue interface`），**严禁使用 `parent=global` Queue Tree**（否则会静默失效 FastTrack 并吃满 CPU）。
2. **管理面零公网暴露**：WAN 接口严禁放行 `22`（SSH）或 `443`（HTTPS 管理）。
3. **实验网单向隔离规则顺序铁律**：
   - `input` 链：`drop vlan56-lab` 阻断管理面必须存在；
   - `forward` 链：`drop in-interface=vlan56-lab out-interface=bridge-lan` **必须排在任何 `accept in-interface=vlan56-lab` 之前**。

## 3. 跨层防踩踏禁区（Footgun Warnings）
- 任何变更前必须在脚本顶部显式执行配置导出备份（`/export file=...`），并开启安全模式防锁死。
- 严禁通过宿主机高层 Web UI 直接覆盖虚拟机的底层 VLAN Tag 声明。
