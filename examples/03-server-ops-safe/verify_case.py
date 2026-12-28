#!/usr/bin/env python3
"""Static security & rollback referee for examples/03-server-ops-safe (pure stdlib)."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PUBLIC_PORT_RE = re.compile(r'^\s*-\s*["\']?(?:0\.0\.0\.0:)?\d+:\d+["\']?\s*$', re.M)
HARDCODED_SECRET_RE = re.compile(
    r'[A-Za-z0-9_]*(?:SECRET|PASSWORD|TOKEN|API_KEY)[A-Za-z0-9_]*\s*:\s*["\']?(?!\$\{)[^"\'\s\n]{6,}',
    re.I,
)


def audit_compose(compose_path: Path, rollback_path: Path | None) -> list[str]:
    errors: list[str] = []
    if not compose_path.is_file():
        return [f"找不到编排文件：{compose_path}"]
    text = compose_path.read_text(encoding="utf-8")

    if PUBLIC_PORT_RE.search(text):
        errors.append("高危违规：检测到宿主机公网端口映射（应移除 ports: 并接入内部反代网络）")
    if HARDCODED_SECRET_RE.search(text):
        errors.append("高危违规：检测到疑似明文密钥/密码（应改用外部 env_file 或 ${VAR} 占位注入）")
    if "healthcheck:" not in text:
        errors.append("缺少健康检查：未配置容器 healthcheck 探针")
    if "networks:" not in text:
        errors.append("网络边界缺失：未显式声明内部反代网络 networks:")

    if rollback_path is not None:
        if not rollback_path.is_file():
            errors.append(f"缺少回滚计划文件：{rollback_path}")
        else:
            rtext = rollback_path.read_text(encoding="utf-8")
            if "<填写>" in rtext or "<具体回滚命令>" in rtext:
                errors.append("回滚计划仍有未填写的占位符")

    return errors


def main() -> int:
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compose", type=Path, default=base / "compose.proposed.yml", help="待审计 compose 文件")
    parser.add_argument("--rollback", type=Path, default=None, help="可选：待审计回滚计划文件")
    args = parser.parse_args()

    errors = audit_compose(args.compose, args.rollback)
    if errors:
        print("VERIFY FAIL (examples/03-server-ops-safe):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("VERIFY PASS (examples/03-server-ops-safe): no public port exposure, no plaintext secrets, healthcheck & network present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
