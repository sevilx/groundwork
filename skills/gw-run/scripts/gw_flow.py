#!/usr/bin/env python3
"""Groundwork v2.0 fixed static parameterized workflow for /gw-run (run_workflow).

IMPORTANT:
- Keep this script text static and pass all per-run inputs via `Args={...}` so Antigravity's
  exact-script approval requires only a single 'Always allow' and zero repeated prompts.
- Zero third-party dependencies; uses only Python stdlib + Antigravity run_workflow primitives.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

EXECUTE_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["DONE", "BLOCKED", "HALT"]},
        "summary": {"type": "string"},
        "touched_paths": {"type": "array", "items": {"type": "string"}},
        "notes": {"type": "string"},
    },
    "required": ["status", "summary"],
}

VERIFY_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["PASS", "FAIL", "HALT"]},
        "failed_item_ids": {"type": "array", "items": {"type": "string"}},
        "evidence_summary": {"type": "string"},
    },
    "required": ["verdict", "failed_item_ids", "evidence_summary"],
}

DIAGNOSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "category": {"type": "string", "enum": ["任务过大", "规格模糊", "缺依赖"]},
        "root_cause": {"type": "string"},
        "shared_premise": {"type": "string"},
        "next_step": {"type": "string"},
    },
    "required": ["category", "root_cause", "shared_premise", "next_step"],
}

HARD_TAMPER_CODES = {"tamper_protected", "fingerprint_drift", "red_path"}
TRANSIENT_HALT_MARKERS = (
    "429",
    "rate limit",
    "quota",
    "503",
    "502",
    "504",
    "timeout",
    "timed out",
    "connection reset",
    "temporarily unavailable",
    "network",
    "overloaded",
)


def _run_py_json(script_path: Path, cli_args: list[str], cwd: Path) -> tuple[int, dict[str, object], str]:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    proc = subprocess.run(
        [sys.executable, "-B", str(script_path), *cli_args],
        cwd=str(cwd),
        env=env,
        text=True,
        encoding="utf-8",
        capture_output=True,
    )
    parsed: dict[str, object] = {}
    raw_out = (proc.stdout or "").strip()
    if raw_out:
        try:
            obj = json.loads(raw_out)
            if isinstance(obj, dict):
                parsed = obj
        except json.JSONDecodeError:
            parsed = {"raw_stdout": raw_out[:500]}
    return proc.returncode, parsed, (proc.stderr or "").strip()


def _run_verify_commands(commands: list[str], project_dir: Path) -> tuple[bool, list[dict[str, object]]]:
    results: list[dict[str, object]] = []
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    for idx, cmd in enumerate(commands):
        proc = subprocess.run(
            cmd,
            shell=True,
            cwd=str(project_dir),
            env=env,
            text=True,
            encoding="utf-8",
            capture_output=True,
        )
        ok = proc.returncode == 0
        results.append(
            {
                "index": idx,
                "command": cmd,
                "returncode": proc.returncode,
                "ok": ok,
                "tail": ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-600:],
            }
        )
        if not ok:
            return False, results
    return True, results


def _is_transient_halt(exc: Exception) -> bool:
    text = f"{type(exc).__name__}: {exc}".lower()
    return any(marker in text for marker in TRANSIENT_HALT_MARKERS)


def _record_ledger(
    ledger_script: Path,
    project_dir: Path,
    *,
    event: str,
    code: str,
    verdict: str,
    retry: int,
    mode: str,
    driver: str,
) -> None:
    try:
        _run_py_json(
            ledger_script,
            [
                "record",
                "--event",
                event,
                "--code",
                code,
                "--verdict",
                verdict,
                "--retry",
                str(retry),
                "--mode",
                mode,
                "--driver",
                driver,
                "--project",
                str(project_dir),
            ],
            cwd=project_dir,
        )
    except Exception:
        pass


def _append_circuit_break_decision(
    project_dir: Path,
    *,
    run_id: str,
    root_cause_key: str,
    diagnosis: dict[str, str],
) -> None:
    decisions_path = project_dir / ".groundwork" / "decisions.md"
    decisions_path.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    entry = (
        f"\n## {ts} [Automation] 熔断停机 ({run_id})\n"
        f"- 归类与根因：[{diagnosis.get('category', '规格模糊')}] {diagnosis.get('root_cause', root_cause_key)}\n"
        f"- 共同前提质疑：{diagnosis.get('shared_premise', '前两次失败共同隐含的前提假设未经证伪，需人工核查是否本身不成立')}\n"
        f"- 建议：{diagnosis.get('next_step', '请人工核查规格、前提假设与依赖后重新触发 /gw-run')}\n"
    )
    if not decisions_path.exists():
        decisions_path.write_text("# Groundwork 决策与熔断日志\n" + entry, encoding="utf-8")
    else:
        with decisions_path.open("a", encoding="utf-8") as fh:
            fh.write(entry)


def _resolve_paths(flow_args: dict[str, object], workspaces: tuple[str, ...]) -> tuple[Path, Path]:
    raw_proj = str(flow_args.get("project_dir") or "").strip()
    if raw_proj:
        project_dir = Path(raw_proj).expanduser().resolve()
    elif workspaces:
        project_dir = Path(workspaces[0]).expanduser().resolve()
    else:
        project_dir = Path.cwd().resolve()

    raw_plugin = str(flow_args.get("plugin_root") or "").strip()
    if raw_plugin:
        plugin_root = Path(raw_plugin).expanduser().resolve()
    elif "__file__" in globals():
        plugin_root = Path(__file__).resolve().parents[3]
    else:
        plugin_root = project_dir
    return project_dir, plugin_root


async def run_gw_flow(
    flow_args: dict[str, object],
    *,
    workspaces: tuple[str, ...],
    agent_fn,
    with_budget_fn,
    tokens_used_fn,
    log_fn,
    phase_fn,
    budget_exc_cls,
) -> dict[str, object]:
    task = str(flow_args.get("task") or "").strip()
    if not task:
        return {"status": "handoff_human", "reason": "缺少必填参数 Args.task"}

    project_dir, plugin_root = _resolve_paths(flow_args, workspaces)
    protocol_script = plugin_root / "scripts" / "gw_protocol.py"
    land_script = plugin_root / "scripts" / "gw_land.py"
    ledger_script = plugin_root / "scripts" / "gw_ledger.py"

    intent = str(flow_args.get("intent") or "green").strip().lower()
    model_tier = str(flow_args.get("model") or "inherit").strip()
    max_tokens = int(flow_args.get("max_tokens") or 2_000_000)
    max_agents = int(flow_args.get("max_agents") or 5)
    max_seconds = int(flow_args.get("max_seconds") or 600)
    allow_remote = bool(flow_args.get("allow_remote", False))
    commit_msg = str(flow_args.get("commit_message") or f"chore(groundwork): {task[:72]}").strip()

    # Phase 1: Mise & Readiness
    phase_fn("Mise & Readiness")
    log_fn("[1/5 备料体检] 正在检查项目准入标准、红绿道边界与错误预算...")
    _, mise, mise_err = _run_py_json(protocol_script, ["mise", str(project_dir)], cwd=project_dir)
    if not mise or "readiness" not in mise:
        return {"status": "handoff_human", "reason": f"无法生成备料快照: {mise_err or 'mise failed'}"}

    configured_mode = str(mise.get("mode", "supervised"))
    mode = str(mise.get("effective_mode") or configured_mode)
    error_budget = mise.get("error_budget") if isinstance(mise.get("error_budget"), dict) else {}
    driver = str(mise.get("driver", "local"))
    readiness = mise["readiness"]
    assert isinstance(readiness, dict)
    ready = bool(readiness.get("ready", False))

    if configured_mode == "auto" and mode == "supervised" and error_budget.get("demoted"):
        log_fn(
            f"[ERROR BUDGET DEMOTION] 自动降级为 supervised（原因={error_budget.get('reasons')}, "
            f"解锁条件={error_budget.get('recovery_needed')}）；policy.json 原文未改。"
        )

    if intent == "red" or mode == "manual" or not ready:
        missing = readiness.get("missing", [])
        reason = (
            "显式红道意图需人工确认"
            if intent == "red"
            else ("项目处于 manual 模式" if mode == "manual" else f"未达绿道 3 条准入铁标准: {missing}")
        )
        log_fn(f"[HANDOFF] {reason}")
        if not ready and mode != "manual":
            _record_ledger(
                ledger_script,
                project_dir,
                event="readiness_fail",
                code="not_ready",
                verdict="BLOCK",
                retry=0,
                mode=mode,
                driver=driver,
            )
        return {
            "status": "handoff_human",
            "mode": mode,
            "driver": driver,
            "ready": ready,
            "missing": missing,
            "reason": reason,
        }

    # Phase 2: Prepare lock / snapshot / immutable fingerprints
    phase_fn("Prepare Snapshot & Lock")
    log_fn(f"[2/5 快照加锁] 驱动={driver}，生效模式={mode}，正在冻结受保护文件与原件指纹...")
    prep_cmd = ["prepare", str(project_dir)]
    if mode == "supervised" and driver == "git":
        prep_cmd.append("--isolate-branch")
    prep_rc, prep, prep_err = _run_py_json(land_script, prep_cmd, cwd=project_dir)
    if prep_rc != 0 or not prep.get("ok"):
        log_fn(f"[PREPARE BLOCKED] {prep.get('error') or prep_err}")
        return {
            "status": "blocked",
            "code": str(prep.get("code", "prepare_failed")),
            "error": str(prep.get("error") or prep_err),
        }

    run_id = str(prep["run_id"])
    verify_commands = list(mise.get("verify_commands") or [])
    log_fn(f"Prepared run_id={run_id} driver={driver} mode={mode}")

    # Phase 3: Budgeted Execute -> Deterministic Gate -> Clean-Room Verify
    async def _orchestrate_loop(scope):
        same_cause_counts: dict[str, int] = {}
        rework_feedback = ""
        retry_num = 0
        max_total_retries = 2

        while True:
            phase_fn(f"Execute (attempt {retry_num + 1})")
            log_fn(f"[3/5 隔离执行] 第 {retry_num + 1} 轮施工开始（仅允许改动 green_paths）...")
            exec_prompt = (
                f"你是 Groundwork 自治执行者。请严格遵守以下脱敏备料契约完成任务：\n"
                f"任务目标：{task}\n"
                f"备料快照：{json.dumps(mise, ensure_ascii=False)}\n"
                f"硬红线：严禁触碰 protected_paths / immutable_fingerprints；严禁删减测试断言或添加 skip；"
                f"如配置了 draft_markers 必须完整保留。\n"
            )
            if error_budget.get("demoted") and error_budget.get("recovery_needed", {}).get("regression_test_needed"):
                exec_prompt += "错误预算恢复提示：本次变更请顺手补齐至少 1 条针对根因的回归测试用例。\n"
            if rework_feedback:
                exec_prompt += f"\n定向返工指令（仅修复此根因，勿扩大范围）：\n{rework_feedback}\n"

            try:
                exec_res = await agent_fn(
                    exec_prompt,
                    schema=EXECUTE_SCHEMA,
                    role=f"Execute #{retry_num + 1}",
                    type_name="self",
                    workspace="inherit",
                    model=model_tier,
                )
            except budget_exc_cls:
                raise
            except Exception as exc:
                if _is_transient_halt(exc):
                    return {"outcome": "halt", "code": "halt_transient", "reason": str(exc), "retry": retry_num}
                cause_key = f"exec_exception:{type(exc).__name__}"
                same_cause_counts[cause_key] = same_cause_counts.get(cause_key, 0) + 1
                if same_cause_counts[cause_key] >= 2 or retry_num >= max_total_retries:
                    return {
                        "outcome": "circuit_break",
                        "root_cause_key": cause_key,
                        "detail": str(exc),
                        "retry": retry_num,
                    }
                retry_num += 1
                rework_feedback = f"上次执行抛出异常 ({cause_key}): {exc}"
                continue

            if isinstance(exec_res, dict) and exec_res.get("status") == "HALT":
                return {
                    "outcome": "halt",
                    "code": "halt_executor",
                    "reason": str(exec_res.get("summary", "executor halted")),
                    "retry": retry_num,
                }

            # Phase Gate: deterministic anti-cheat audit + local verify_commands
            phase_fn(f"Gate Audit & Verify (attempt {retry_num + 1})")
            log_fn(f"[4/5 硬门禁审计] 第 {retry_num + 1} 轮确定性防作弊审计与 {len(verify_commands)} 条本地验真...")
            _, aud, _ = _run_py_json(
                land_script,
                ["audit", str(project_dir), "--run-id", run_id, "--no-auto-rollback"],
                cwd=project_dir,
            )
            if not aud.get("ok"):
                violations = aud.get("violations") or []
                primary_code = str(aud.get("code", "audit_failed"))
                log_fn(f"[AUDIT BLOCK] code={primary_code} violations={len(violations)}")
                if primary_code in HARD_TAMPER_CODES or any(
                    isinstance(v, dict) and v.get("code") in HARD_TAMPER_CODES for v in violations
                ):
                    return {
                        "outcome": "audit_blocked",
                        "code": primary_code,
                        "violations": violations,
                        "retry": retry_num,
                    }
                cause_key = f"audit:{primary_code}"
                same_cause_counts[cause_key] = same_cause_counts.get(cause_key, 0) + 1
                if same_cause_counts[cause_key] >= 2 or retry_num >= max_total_retries:
                    return {
                        "outcome": "circuit_break",
                        "root_cause_key": cause_key,
                        "detail": json.dumps(violations, ensure_ascii=False)[:500],
                        "retry": retry_num,
                    }
                retry_num += 1
                rework_feedback = f"确定性审计未通过 ({primary_code})：{json.dumps(violations, ensure_ascii=False)}"
                continue

            cmds_ok, cmd_results = _run_verify_commands(verify_commands, project_dir)
            if not cmds_ok:
                failed_cmd = cmd_results[-1]
                cause_key = f"verify_cmd:{failed_cmd['index']}"
                same_cause_counts[cause_key] = same_cause_counts.get(cause_key, 0) + 1
                log_fn(f"[VERIFY CMD FAIL] #{failed_cmd['index']} rc={failed_cmd['returncode']}")
                if same_cause_counts[cause_key] >= 2 or retry_num >= max_total_retries:
                    return {
                        "outcome": "circuit_break",
                        "root_cause_key": cause_key,
                        "detail": f"cmd={failed_cmd['command']} rc={failed_cmd['returncode']} tail={failed_cmd['tail']}",
                        "retry": retry_num,
                    }
                retry_num += 1
                rework_feedback = (
                    f"本地验真命令失败 (rc={failed_cmd['returncode']}): {failed_cmd['command']}\n"
                    f"输出尾部：\n{failed_cmd['tail']}"
                )
                continue

            # Phase Verify: clean-room gw-verifier
            phase_fn(f"Clean-Room Verify (attempt {retry_num + 1})")
            log_fn(f"[5/5 L2 独立验收] 委派物理只读 gw-verifier 核验实物证据...")
            verify_prompt = (
                f"你是只读独立验收专家 gw-verifier。请核查目标任务实物证据并按 JSON Schema 调用 finish：\n"
                f"任务目标：{task}\n"
                f"本次变更文件：{json.dumps(aud.get('changed_files', []), ensure_ascii=False)}\n"
                f"本地验真命令均已退出码 0：{json.dumps([c['command'] for c in cmd_results], ensure_ascii=False)}\n"
                f"请独立复查变更是否真正满足任务目标且无投机取巧。verdict 只能为 PASS / FAIL / HALT。"
            )
            try:
                ver_res = await agent_fn(
                    verify_prompt,
                    schema=VERIFY_SCHEMA,
                    role=f"Verify #{retry_num + 1}",
                    type_name="gw-verifier",
                    workspace="inherit",
                    model=model_tier,
                )
            except budget_exc_cls:
                raise
            except Exception as exc:
                if _is_transient_halt(exc):
                    return {"outcome": "halt", "code": "halt_verifier", "reason": str(exc), "retry": retry_num}
                return {"outcome": "halt", "code": "verifier_error", "reason": str(exc), "retry": retry_num}

            verdict = str((ver_res or {}).get("verdict", "FAIL")).upper()
            failed_ids = list((ver_res or {}).get("failed_item_ids") or [])
            evidence_summary = str((ver_res or {}).get("evidence_summary") or "")

            if verdict == "HALT":
                return {"outcome": "halt", "code": "halt_verifier", "reason": evidence_summary, "retry": retry_num}
            if verdict == "PASS":
                return {
                    "outcome": "green",
                    "retry": retry_num,
                    "changed_files": aud.get("changed_files", []),
                    "evidence_summary": evidence_summary,
                    "tokens": tokens_used_fn(scope),
                }

            cause_key = "verifier:" + (",".join(sorted(str(x) for x in failed_ids)) if failed_ids else "general")
            same_cause_counts[cause_key] = same_cause_counts.get(cause_key, 0) + 1
            log_fn(f"[VERIFIER FAIL] cause={cause_key} count={same_cause_counts[cause_key]}")
            if same_cause_counts[cause_key] >= 2 or retry_num >= max_total_retries:
                return {
                    "outcome": "circuit_break",
                    "root_cause_key": cause_key,
                    "detail": evidence_summary,
                    "retry": retry_num,
                }
            retry_num += 1
            rework_feedback = f"gw-verifier 未通过 ({cause_key})：{evidence_summary}"

    try:
        loop_res = await with_budget_fn(
            _orchestrate_loop,
            max_tokens=max_tokens,
            max_agents=max_agents,
            max_seconds=max_seconds,
        )
    except budget_exc_cls as exc:
        _run_py_json(land_script, ["rollback", str(project_dir), "--run-id", run_id, "--reason", "auto_rollback"], cwd=project_dir)
        _record_ledger(
            ledger_script,
            project_dir,
            event="run_halt",
            code="budget_exceeded",
            verdict="HALT",
            retry=0,
            mode=mode,
            driver=driver,
        )
        log_fn(f"[HALT] Budget exceeded, snapshot rolled back: {exc}")
        return {"status": "halted", "run_id": run_id, "code": "budget_exceeded", "rolled_back": True, "reason": str(exc)}

    outcome = str(loop_res.get("outcome"))

    if outcome == "halt":
        _run_py_json(land_script, ["rollback", str(project_dir), "--run-id", run_id, "--reason", "auto_rollback"], cwd=project_dir)
        _record_ledger(
            ledger_script,
            project_dir,
            event="run_halt",
            code=str(loop_res.get("code", "halt_transient")),
            verdict="HALT",
            retry=int(loop_res.get("retry", 0)),
            mode=mode,
            driver=driver,
        )
        return {
            "status": "halted",
            "run_id": run_id,
            "code": str(loop_res.get("code", "halt_transient")),
            "rolled_back": True,
            "reason": str(loop_res.get("reason", "")),
        }

    if outcome == "audit_blocked":
        _run_py_json(land_script, ["rollback", str(project_dir), "--run-id", run_id, "--reason", "auto_rollback"], cwd=project_dir)
        _record_ledger(
            ledger_script,
            project_dir,
            event="audit_block",
            code=str(loop_res.get("code", "tamper_protected")),
            verdict="BLOCK",
            retry=int(loop_res.get("retry", 0)),
            mode=mode,
            driver=driver,
        )
        return {
            "status": "audit_blocked",
            "run_id": run_id,
            "code": str(loop_res.get("code", "tamper_protected")),
            "rolled_back": True,
            "violations": loop_res.get("violations", []),
        }

    if outcome == "circuit_break":
        phase_fn("Circuit Break & Rollback")
        _run_py_json(land_script, ["rollback", str(project_dir), "--run-id", run_id, "--reason", "auto_rollback"], cwd=project_dir)
        root_cause_key = str(loop_res.get("root_cause_key", "unknown"))
        detail = str(loop_res.get("detail", ""))
        diagnosis = {
            "category": "规格模糊",
            "root_cause": f"{root_cause_key}: {detail[:180]}",
            "shared_premise": "前两次失败共同隐含的前提假设尚未证伪，需人工核查该前提本身是否不成立",
            "next_step": "请先检验共同前提假设、拆小任务或澄清验收口径后再执行 /gw-run",
        }
        try:
            diag_prompt = (
                "你是只读诊断专家。同一根因已连续失败 2 次且工作区已回滚快照。"
                "请用 3 行极简归因（JSON 字段：category 选 任务过大/规格模糊/缺依赖、root_cause、shared_premise、next_step），"
                "其中 shared_premise 必须回答：「前两次失败共同隐含的前提假设是什么？该前提本身是否不成立？」：\n"
                f"任务：{task}\n失败键：{root_cause_key}\n详情：{detail[:400]}"
            )
            diag_out = await agent_fn(
                diag_prompt,
                schema=DIAGNOSIS_SCHEMA,
                role="Circuit-Break Diagnosis",
                type_name="gw-verifier",
                workspace="inherit",
                model="flash",
            )
            if isinstance(diag_out, dict) and diag_out.get("category"):
                diagnosis = {
                    "category": str(diag_out["category"]),
                    "root_cause": str(diag_out.get("root_cause", diagnosis["root_cause"])),
                    "shared_premise": str(diag_out.get("shared_premise", diagnosis["shared_premise"])),
                    "next_step": str(diag_out.get("next_step", diagnosis["next_step"])),
                }
        except Exception:
            pass

        _append_circuit_break_decision(project_dir, run_id=run_id, root_cause_key=root_cause_key, diagnosis=diagnosis)
        _record_ledger(
            ledger_script,
            project_dir,
            event="run_circuit_break",
            code="circuit_break",
            verdict="FAIL",
            retry=int(loop_res.get("retry", 1)),
            mode=mode,
            driver=driver,
        )
        log_fn(
            f"[CIRCUIT BREAK] 归类={diagnosis['category']} | 根因={diagnosis['root_cause']} | "
            f"共同前提={diagnosis['shared_premise']} | 建议={diagnosis['next_step']}"
        )
        return {
            "status": "circuit_broken",
            "run_id": run_id,
            "rolled_back": True,
            "root_cause_key": root_cause_key,
            "diagnosis": diagnosis,
        }

    # Phase 4: Land or Supervised Handoff
    phase_fn("Land / Handoff")
    if mode == "auto":
        land_cmd = ["land", str(project_dir), "--run-id", run_id, "--message", commit_msg]
        if allow_remote:
            land_cmd.append("--allow-remote")
        land_rc, land_res, land_err = _run_py_json(land_script, land_cmd, cwd=project_dir)
        if land_rc != 0 or not land_res.get("ok"):
            return {
                "status": "land_failed",
                "run_id": run_id,
                "error": str(land_res.get("error") or land_err),
                "detail": land_res,
            }
        receipt_lines = [
            f"[GW-RUN PASS] run_id={run_id} driver={driver} files={len(land_res.get('changed_files', []))}",
            f"Verify: {len(verify_commands)} cmd(s) OK + gw-verifier PASS | commit={land_res.get('commit_sha') or 'local-atomic'}",
            f"Rollback: python3 -B scripts/gw_land.py rollback <project_dir> --run-id {run_id}",
            "Feedback: 已记录脱敏状态至本机账本（查看摘要: gw_ledger.py digest | 导出优化反馈单: gw_ledger.py feedback-report）",
        ]
        for line in receipt_lines:
            log_fn(line)
        return {
            "status": "landed",
            "run_id": run_id,
            "driver": driver,
            "commit_sha": land_res.get("commit_sha"),
            "changed_files": land_res.get("changed_files", []),
            "receipt": "\n".join(receipt_lines),
            "feedback_hint": receipt_lines[-1],
            "tokens": loop_res.get("tokens", {}),
        }

    # mode == "supervised": preserve clean branch / draft state without touching main
    if driver == "local":
        _run_py_json(land_script, ["release-lock", str(project_dir), "--run-id", run_id], cwd=project_dir)
    _record_ledger(
        ledger_script,
        project_dir,
        event="run_supervised_ready",
        code="ok",
        verdict="PENDING",
        retry=int(loop_res.get("retry", 0)),
        mode=mode,
        driver=driver,
    )
    feedback_hint = (
        "Feedback: 已记录脱敏待批状态至本机账本（查看摘要: gw_ledger.py digest | 导出优化反馈单: gw_ledger.py feedback-report）"
    )
    log_fn(
        f"[SUPERVISED READY] run_id={run_id} 已通过全门禁与 L2 验收；"
        f"确认后可运行 gw_land.py land --run-id {run_id} 落盘或 rollback 还原。"
    )
    log_fn(feedback_hint)
    return {
        "status": "supervised_ready",
        "run_id": run_id,
        "driver": driver,
        "configured_mode": configured_mode,
        "effective_mode": mode,
        "demoted_by_error_budget": bool(configured_mode == "auto" and error_budget.get("demoted")),
        "active_branch": prep.get("active_branch"),
        "changed_files": loop_res.get("changed_files", []),
        "evidence_summary": loop_res.get("evidence_summary", ""),
        "feedback_hint": feedback_hint,
        "tokens": loop_res.get("tokens", {}),
    }


if "agent" in globals() and "phase" in globals() and "with_budget" in globals():
    _gw_result = await run_gw_flow(
        globals().get("args") or {},
        workspaces=tuple(globals().get("WORKSPACES") or ()),
        agent_fn=globals()["agent"],
        with_budget_fn=globals()["with_budget"],
        tokens_used_fn=globals()["tokens_used"],
        log_fn=globals()["log"],
        phase_fn=globals()["phase"],
        budget_exc_cls=globals()["BudgetExceeded"],
    )
    print(json.dumps(_gw_result, ensure_ascii=False, indent=2))
