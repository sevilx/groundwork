# 按项目启用的确定性安全钩子模板（`.agents/hooks.json`）

为了避免全局插件更新意外拦截无关项目，**Groundwork 不在插件顶层强行挂载全局 `hooks.json`**，而是提供这套按项目按需安装的确定性门禁模板。

## 启用步骤（30 秒）

1. 将本目录下的 `hooks.template.json` 与 `guard_example.py` 复制到你的**具体项目**：
   ```bash
   mkdir -p .agents/scripts
   cp resources/hooks/hooks.template.json .agents/hooks.json
   cp resources/hooks/guard_example.py .agents/scripts/guard_example.py
   chmod +x .agents/scripts/guard_example.py
   ```
2. 按你的项目红线微调 `guard_example.py` 中的禁止扩展名、高危命令或路径规则。
3. 验证钩子在本地生效（应返回 `"decision": "deny"`）：
   ```bash
   echo '{"toolCall":{"name":"run_command","args":{"CommandLine":"git add secret.env"}}}' \
     | python3 .agents/scripts/guard_example.py
   ```

## 可选进阶 1：单脚本中央委托 + 离线便携兜底

如果你在同一台机器维护多个项目、希望统一升级安全规则：
- 将公共守卫脚本放在你自己的固定路径，并通过环境变量 `GROUNDWORK_CENTRAL_GUARD=/abs/path/to/your_guard.py` 指向它；
- `guard_example.py` 检测到该环境变量且目标文件存在时会自动委托执行；
- 当项目同步到另一台未配置中央脚本的电脑时，自动无缝回退到内置便携兜底规则，零报错断链。

## 可选进阶 2：双独立顶层 Key（项目专属守卫 + 跨 OS 中央静默桥接）

在同时跨 Linux/macOS 开发机与 Windows 本地电脑协同的复杂项目中，推荐在 `.agents/hooks.json` 使用**两个独立的顶层 Hook Key**，解耦项目专属规则（如不可变历史快照目录保护）与全局中央守卫：

```json
{
  "project-immutable-docs-guard": {
    "PreToolUse": [
      {
        "matcher": "write_file|edit_file|run_command",
        "hooks": [{ "type": "command", "command": "python3 ./scripts/immutable_guard.py", "timeout": 5 }]
      }
    ]
  },
  "central-guard-bridge": {
    "PreToolUse": [
      {
        "matcher": "run_command|write_file|edit_file",
        "hooks": [{ "type": "command", "command": "python3 ./scripts/central_bridge.py", "timeout": 5 }]
      }
    ]
  }
}
```

其中 `central_bridge.py` 检测本机是否存在目标中央守卫脚本：存在即委托执行，在无中央脚本的另一操作系统（如 Windows 本地端）上静默返回 `{"decision": "allow"}` 或走本地精简兜底，做到跨 OS 零报错解耦。

## 卸载方式

直接删除项目内的 `.agents/hooks.json` 与 `.agents/scripts/guard_example.py` 即可，不影响任何业务代码。
