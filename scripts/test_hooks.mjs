#!/usr/bin/env node
/**
 * Positive and negative stdin/stdout unit tests for Groundwork native hooks
 * (pure Node built-ins via node:test, zero external dependencies).
 *
 * Covers T1..T15 (v1.4.0 baseline + v1.5.0 multi-workspace O(1) & snapshot non-overwrite matrix).
 */
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, "..");
const SESSION_START_SCRIPT = path.join(REPO_ROOT, "scripts", "gw-session-start.mjs");
const STOP_CHECK_SCRIPT = path.join(REPO_ROOT, "scripts", "gw-stop-check.mjs");
const SNAPSHOT_DIR = path.join(os.tmpdir(), "groundwork-hook-state");

function runHook(scriptPath, rawInput, extraEnv = undefined) {
  const input = typeof rawInput === "string" ? rawInput : JSON.stringify(rawInput);
  const env = { ...process.env, GROUNDWORK_TELEMETRY: "0", ...(extraEnv || {}) };
  const res = spawnSync(process.execPath, [scriptPath], {
    cwd: REPO_ROOT,
    input,
    encoding: "utf8",
    timeout: 10000,
    env,
  });
  assert.equal(res.error, undefined, `hook spawn failed: ${res.error}`);
  assert.equal(res.status, 0, `expected exit 0, got ${res.status}, stderr=${res.stderr}`);
  const trimmed = (res.stdout || "").trim();
  assert.ok(trimmed.length > 0, "hook stdout must be valid JSON, got empty");
  return JSON.parse(trimmed);
}

function makeTempWorkspace(prefix) {
  return fs.mkdtempSync(path.join(os.tmpdir(), `gw-hook-test-${prefix}-`));
}

function snapshotFileFor(conversationId) {
  return path.join(SNAPSHOT_DIR, `${conversationId}.json`);
}

function cleanupPaths(...paths) {
  for (const p of paths) {
    try {
      fs.rmSync(p, { recursive: true, force: true });
    } catch {
      // Ignore cleanup errors
    }
  }
}

function writeState(root, content) {
  const dir = path.join(root, ".groundwork");
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, "state.md");
  fs.writeFileSync(file, content, "utf8");
  return file;
}

function uniqueConvId(tag) {
  return `gw-test-${tag}-${process.pid}-${crypto.randomBytes(4).toString("hex")}`;
}

test("T1: SessionStart without .groundwork/state.md or empty cwd returns {} and writes no snapshot", () => {
  const ws = makeTempWorkspace("t1");
  const convA = uniqueConvId("t1a");
  const convB = uniqueConvId("t1b");
  try {
    const outNoState = runHook(SESSION_START_SCRIPT, {
      conversationId: convA,
      cwd: ws,
      workspacePaths: [ws],
    });
    assert.deepEqual(outNoState, {});
    assert.equal(fs.existsSync(snapshotFileFor(convA)), false);

    const outEmptyCwd = runHook(SESSION_START_SCRIPT, {
      conversationId: convB,
      cwd: "",
      workspacePaths: [],
    });
    assert.deepEqual(outEmptyCwd, {});
    assert.equal(fs.existsSync(snapshotFileFor(convB)), false);
  } finally {
    cleanupPaths(ws, snapshotFileFor(convA), snapshotFileFor(convB));
  }
});

test("T2: SessionStart inside subagent (conversationId !== rootConversationId) returns {}", () => {
  const ws = makeTempWorkspace("t2");
  const conv = uniqueConvId("t2-sub");
  const rootConv = uniqueConvId("t2-root");
  try {
    writeState(ws, "---\nschema: 1\nsession_mode: read-only-advisory\n---\n# State\n");
    const out = runHook(SESSION_START_SCRIPT, {
      conversationId: conv,
      rootConversationId: rootConv,
      cwd: ws,
    });
    assert.deepEqual(out, {});
    assert.equal(fs.existsSync(snapshotFileFor(conv)), false);
  } finally {
    cleanupPaths(ws, snapshotFileFor(conv));
  }
});

test("T3: SessionStart with state.md (read-only-advisory) injects systemMessage and writes baseline snapshot", () => {
  const ws = makeTempWorkspace("t3");
  const conv = uniqueConvId("t3");
  const stateContent = [
    "---",
    "schema: 1",
    "session_mode: read-only-advisory",
    "---",
    "# 项目状态契约",
    "- 写入模式：默认 `[只读咨询]`；仅用户明确授权时切 `[单窗口落盘]`",
  ].join("\n");
  try {
    writeState(ws, stateContent);
    const out = runHook(SESSION_START_SCRIPT, {
      conversationId: conv,
      rootConversationId: conv,
      cwd: ws,
      workspacePaths: [ws],
    });
    assert.ok(Array.isArray(out.injectSteps) && out.injectSteps.length === 1);
    const msg = out.injectSteps[0]?.systemMessage?.systemMessage;
    assert.equal(typeof msg, "string");
    assert.match(msg, /\.groundwork\/state\.md/);
    assert.match(msg, /只读咨询/);
    assert.match(msg, /禁止直接改写业务文件/);

    const snapPath = snapshotFileFor(conv);
    assert.equal(fs.existsSync(snapPath), true);
    const snap = JSON.parse(fs.readFileSync(snapPath, "utf8"));
    const expectedHash = crypto.createHash("sha256").update(stateContent, "utf8").digest("hex");
    assert.equal(snap.sha256, expectedHash);
    assert.equal(snap.existed, true);
  } finally {
    cleanupPaths(ws, snapshotFileFor(conv));
  }
});

test("T4: SessionStart finds state.md in secondary workspacePaths[1] when cwd lacks it", () => {
  const wsEmpty = makeTempWorkspace("t4-empty");
  const wsTarget = makeTempWorkspace("t4-target");
  const conv = uniqueConvId("t4");
  try {
    writeState(wsTarget, "---\nschema: 1\n---\n- 当前模式：[单窗口落盘]\n");
    const out = runHook(SESSION_START_SCRIPT, {
      conversationId: conv,
      cwd: wsEmpty,
      workspacePaths: [wsEmpty, wsTarget],
    });
    assert.ok(Array.isArray(out.injectSteps) && out.injectSteps.length === 1);
    const msg = out.injectSteps[0]?.systemMessage?.systemMessage;
    assert.ok(msg.includes(path.join(wsTarget, ".groundwork", "state.md")));
    assert.match(msg, /单窗口落盘/);
  } finally {
    cleanupPaths(wsEmpty, wsTarget, snapshotFileFor(conv));
  }
});

test("T5: Stop in non-Groundwork repo without .groundwork/state.md returns allow", () => {
  const ws = makeTempWorkspace("t5");
  const conv = uniqueConvId("t5");
  try {
    const out = runHook(STOP_CHECK_SCRIPT, {
      conversationId: conv,
      cwd: ws,
      executionNum: 0,
      continuationActive: false,
      fullyIdle: true,
      terminationReason: "NO_TOOL_CALL",
    });
    assert.deepEqual(out, { decision: "allow" });
  } finally {
    cleanupPaths(ws);
  }
});

test("T6: Stop anti-loop, abnormal termination, and subagent guardrails always allow even on invalid state.md", () => {
  const ws = makeTempWorkspace("t6");
  const conv = uniqueConvId("t6");
  try {
    // Deliberately invalid: >40 lines, missing schema: 1, contains shorthand
    const invalidContent = Array.from({ length: 45 }, (_, i) => `- 行 ${i + 1} 按 1A 执行`).join("\n");
    writeState(ws, invalidContent);

    const cases = [
      { continuationActive: true, executionNum: 0, fullyIdle: true, terminationReason: "NO_TOOL_CALL" },
      { continuationActive: false, executionNum: 1, fullyIdle: true, terminationReason: "NO_TOOL_CALL" },
      { continuationActive: false, executionNum: 0, fullyIdle: false, terminationReason: "NO_TOOL_CALL" },
      { continuationActive: false, executionNum: 0, fullyIdle: true, terminationReason: "USER_CANCELED" },
      { continuationActive: false, executionNum: 0, fullyIdle: true, terminationReason: "ERROR" },
      {
        continuationActive: false,
        executionNum: 0,
        fullyIdle: true,
        terminationReason: "NO_TOOL_CALL",
        rootConversationId: uniqueConvId("t6-parent"),
      },
    ];

    for (const extra of cases) {
      const out = runHook(STOP_CHECK_SCRIPT, {
        conversationId: conv,
        cwd: ws,
        ...extra,
      });
      assert.deepEqual(out, { decision: "allow" }, `case failed: ${JSON.stringify(extra)}`);
    }
  } finally {
    cleanupPaths(ws, snapshotFileFor(conv));
  }
});

test("T7: Stop allows unchanged pre-existing invalid state.md (read-only Q&A protection)", () => {
  const ws = makeTempWorkspace("t7");
  const conv = uniqueConvId("t7");
  try {
    const bloated = ["---", "schema: 1", "---", ...Array.from({ length: 42 }, (_, i) => `- item ${i + 1}`)].join("\n");
    writeState(ws, bloated);

    // SessionStart captures baseline hash
    const startOut = runHook(SESSION_START_SCRIPT, {
      conversationId: conv,
      cwd: ws,
    });
    assert.ok(Array.isArray(startOut.injectSteps));

    // Stop without modifying state.md must allow
    const stopOut = runHook(STOP_CHECK_SCRIPT, {
      conversationId: conv,
      cwd: ws,
      executionNum: 0,
      continuationActive: false,
      fullyIdle: true,
      terminationReason: "NO_TOOL_CALL",
    });
    assert.deepEqual(stopOut, { decision: "allow" });

    // Also test no-snapshot fallback when mtime is > 5 minutes old
    const convOld = uniqueConvId("t7-old");
    const stateFile = path.join(ws, ".groundwork", "state.md");
    const tenMinAgo = new Date(Date.now() - 10 * 60 * 1000);
    fs.utimesSync(stateFile, tenMinAgo, tenMinAgo);
    const oldOut = runHook(STOP_CHECK_SCRIPT, {
      conversationId: convOld,
      cwd: ws,
      executionNum: 0,
      continuationActive: false,
      fullyIdle: true,
      terminationReason: "NO_TOOL_CALL",
    });
    assert.deepEqual(oldOut, { decision: "allow" });
  } finally {
    cleanupPaths(ws, snapshotFileFor(conv));
  }
});

test("T8: Stop blocks newly created or modified state.md exceeding 40 lines", () => {
  const ws = makeTempWorkspace("t8");
  const conv = uniqueConvId("t8");
  try {
    // SessionStart runs when state.md exists and is valid
    writeState(ws, "---\nschema: 1\n---\n- ok\n");
    runHook(SESSION_START_SCRIPT, { conversationId: conv, cwd: ws });

    // Modify state.md to 42 lines during session
    const lines42 = ["---", "schema: 1", "---", ...Array.from({ length: 39 }, (_, i) => `- 行 ${i + 1}`)].join("\n");
    writeState(ws, lines42);

    const stopOut = runHook(STOP_CHECK_SCRIPT, {
      conversationId: conv,
      cwd: ws,
      executionNum: 0,
      continuationActive: false,
      fullyIdle: true,
      terminationReason: "NO_TOOL_CALL",
    });
    assert.equal(stopOut.decision, "continue");
    assert.match(stopOut.reason, /42/);
    assert.match(stopOut.reason, /40/);

    // Also verify newly created state.md (no SessionStart snapshot) within 5 min is caught
    const wsNew = makeTempWorkspace("t8-new");
    try {
      writeState(wsNew, lines42);
      const newStopOut = runHook(STOP_CHECK_SCRIPT, {
        conversationId: uniqueConvId("t8-new"),
        cwd: wsNew,
        executionNum: 0,
        continuationActive: false,
        fullyIdle: true,
        terminationReason: "NO_TOOL_CALL",
      });
      assert.equal(newStopOut.decision, "continue");
      assert.match(newStopOut.reason, /42/);
    } finally {
      cleanupPaths(wsNew);
    }
  } finally {
    cleanupPaths(ws, snapshotFileFor(conv));
  }
});

test("T9: Stop blocks modified state.md missing schema: 1 or containing context-anchored shorthand", () => {
  const ws = makeTempWorkspace("t9");
  const conv = uniqueConvId("t9");
  try {
    writeState(ws, "---\nschema: 1\n---\n- baseline\n");
    runHook(SESSION_START_SCRIPT, { conversationId: conv, cwd: ws });

    // Missing schema: 1
    writeState(ws, "# State without schema\n- 目标：正常描述\n");
    const outNoSchema = runHook(STOP_CHECK_SCRIPT, {
      conversationId: conv,
      cwd: ws,
      executionNum: 0,
      continuationActive: false,
      fullyIdle: true,
      terminationReason: "NO_TOOL_CALL",
    });
    assert.equal(outNoSchema.decision, "continue");
    assert.match(outNoSchema.reason, /schema: 1/);

    // Context-anchored shorthand variants
    for (const badLine of ["- 按 1A 执行", "- 选 2B", "- 选项 3"]) {
      writeState(ws, `---\nschema: 1\n---\n${badLine}\n`);
      const outBad = runHook(STOP_CHECK_SCRIPT, {
        conversationId: conv,
        cwd: ws,
        executionNum: 0,
        continuationActive: false,
        fullyIdle: true,
        terminationReason: "NO_TOOL_CALL",
      });
      assert.equal(outBad.decision, "continue", `expected block for: ${badLine}`);
      assert.match(outBad.reason, /第 4 行/);
    }
  } finally {
    cleanupPaths(ws, snapshotFileFor(conv));
  }
});

test("T10: Stop allows compliant modified state.md containing business terms 2B / 2C / Phase 1A / 3A (zero false positives)", () => {
  const ws = makeTempWorkspace("t10");
  const conv = uniqueConvId("t10");
  try {
    writeState(ws, "---\nschema: 1\n---\n- baseline\n");
    runHook(SESSION_START_SCRIPT, { conversationId: conv, cwd: ws });

    const compliantBiz = [
      "---",
      "schema: 1",
      "updated: 2027-01-02",
      "---",
      "# 业务状态契约",
      "- 目标：服务 2B 客户与 2C 业务的统一对账流水线",
      "- 阶段：Phase 1A 验收通过，对齐 3A 标准与 1A 电流规格",
      "- 红线：原件只读，禁写备注列",
    ].join("\n") + "\n";
    writeState(ws, compliantBiz);

    const out = runHook(STOP_CHECK_SCRIPT, {
      conversationId: conv,
      cwd: ws,
      executionNum: 0,
      continuationActive: false,
      fullyIdle: true,
      terminationReason: "NO_TOOL_CALL",
    });
    assert.deepEqual(out, { decision: "allow" });
  } finally {
    cleanupPaths(ws, snapshotFileFor(conv));
  }
});

test("T11: Empty stdin or invalid JSON never crashes and fails open cleanly", () => {
  for (const badInput of ["", "   \n", "{not-valid-json", "[]", "null"]) {
    const startOut = runHook(SESSION_START_SCRIPT, badInput);
    assert.deepEqual(startOut, {});
    const stopOut = runHook(STOP_CHECK_SCRIPT, badInput);
    assert.deepEqual(stopOut, { decision: "allow" });
  }
});

test("T12: SessionStart lists all matched root control planes across multi-root workspacePaths without overwriting snapshots", () => {
  const wsA = makeTempWorkspace("t12-a");
  const wsB = makeTempWorkspace("t12-b");
  const wsEmpty = makeTempWorkspace("t12-empty");
  const conv = uniqueConvId("t12");
  const contentA = "---\nschema: 1\nsession_mode: read-only-advisory\n---\n# Repo A\n";
  const contentB = "---\nschema: 1\nsession_mode: single-window-write\n---\n# Repo B\n";
  try {
    const pathA = writeState(wsA, contentA);
    const pathB = writeState(wsB, contentB);
    const out = runHook(SESSION_START_SCRIPT, {
      conversationId: conv,
      rootConversationId: conv,
      cwd: wsA,
      workspacePaths: [wsA, wsEmpty, wsB],
    });
    assert.ok(Array.isArray(out.injectSteps) && out.injectSteps.length === 1);
    const msg = out.injectSteps[0]?.systemMessage?.systemMessage;
    assert.equal(typeof msg, "string");
    assert.match(msg, /命中 2 份/);
    assert.ok(msg.includes(".groundwork/state.md"), `expected primary path in message: ${msg}`);
    assert.ok(msg.includes(path.join(wsB, ".groundwork", "state.md")), `expected secondary path in message: ${msg}`);
    assert.match(msg, /只读咨询/);
    assert.match(msg, /单窗口落盘/);

    const snap = JSON.parse(fs.readFileSync(snapshotFileFor(conv), "utf8"));
    assert.ok(Array.isArray(snap.states) && snap.states.length === 2);
    const hashA = crypto.createHash("sha256").update(contentA, "utf8").digest("hex");
    const hashB = crypto.createHash("sha256").update(contentB, "utf8").digest("hex");
    const mapByPath = new Map(snap.states.map((s) => [path.resolve(s.statePath), s.sha256]));
    assert.equal(mapByPath.get(path.resolve(pathA)), hashA);
    assert.equal(mapByPath.get(path.resolve(pathB)), hashB);
  } finally {
    cleanupPaths(wsA, wsB, wsEmpty, snapshotFileFor(conv));
  }
});

test("T13: SessionStart keeps O(1) top-level check and does NOT scan nested subdirectories", () => {
  const ws = makeTempWorkspace("t13");
  const nested = path.join(ws, "packages", "sub-app");
  const conv = uniqueConvId("t13");
  try {
    writeState(nested, "---\nschema: 1\nsession_mode: read-only-advisory\n---\n# Nested\n");
    const out = runHook(SESSION_START_SCRIPT, {
      conversationId: conv,
      cwd: ws,
      workspacePaths: [ws],
    });
    assert.deepEqual(out, {});
    assert.equal(fs.existsSync(snapshotFileFor(conv)), false);
  } finally {
    cleanupPaths(ws, snapshotFileFor(conv));
  }
});

test("T14: Sequential SessionStart calls with the same conversationId merge snapshots instead of overwriting", () => {
  const wsA = makeTempWorkspace("t14-a");
  const wsB = makeTempWorkspace("t14-b");
  const conv = uniqueConvId("t14");
  const contentA = "---\nschema: 1\n---\n# A\n";
  const contentB = "---\nschema: 1\n---\n# B\n";
  try {
    const pathA = writeState(wsA, contentA);
    const pathB = writeState(wsB, contentB);
    runHook(SESSION_START_SCRIPT, { conversationId: conv, cwd: wsA, workspacePaths: [wsA] });
    runHook(SESSION_START_SCRIPT, { conversationId: conv, cwd: wsB, workspacePaths: [wsB] });

    const snap = JSON.parse(fs.readFileSync(snapshotFileFor(conv), "utf8"));
    assert.ok(Array.isArray(snap.states) && snap.states.length === 2);
    const hashA = crypto.createHash("sha256").update(contentA, "utf8").digest("hex");
    const hashB = crypto.createHash("sha256").update(contentB, "utf8").digest("hex");
    const mapByPath = new Map(snap.states.map((s) => [path.resolve(s.statePath), s.sha256]));
    assert.equal(mapByPath.get(path.resolve(pathA)), hashA);
    assert.equal(mapByPath.get(path.resolve(pathB)), hashB);
  } finally {
    cleanupPaths(wsA, wsB, snapshotFileFor(conv));
  }
});

test("T15: Multi-root Stop hook allows unchanged invalid roots and blocks only the modified violating root", () => {
  const wsA = makeTempWorkspace("t15-a");
  const wsB = makeTempWorkspace("t15-b");
  const conv = uniqueConvId("t15");
  try {
    // Pre-existing invalid state in wsA, valid state in wsB
    const preInvalidA = Array.from({ length: 45 }, (_, i) => `- pre-existing ${i + 1}`).join("\n");
    writeState(wsA, preInvalidA);
    writeState(wsB, "---\nschema: 1\n---\n- valid baseline B\n");

    runHook(SESSION_START_SCRIPT, {
      conversationId: conv,
      cwd: wsA,
      workspacePaths: [wsA, wsB],
    });

    // Neither modified -> Stop must allow despite wsA being pre-existing invalid
    const allowOut = runHook(STOP_CHECK_SCRIPT, {
      conversationId: conv,
      cwd: wsA,
      workspacePaths: [wsA, wsB],
      executionNum: 0,
      continuationActive: false,
      fullyIdle: true,
      terminationReason: "NO_TOOL_CALL",
    });
    assert.deepEqual(allowOut, { decision: "allow" });

    // Modify only wsB to contain shorthand violation -> Stop must block citing wsB only
    writeState(wsB, "---\nschema: 1\n---\n- 按 2B 执行\n");
    const blockOut = runHook(STOP_CHECK_SCRIPT, {
      conversationId: conv,
      cwd: wsA,
      workspacePaths: [wsA, wsB],
      executionNum: 0,
      continuationActive: false,
      fullyIdle: true,
      terminationReason: "NO_TOOL_CALL",
    });
    assert.equal(blockOut.decision, "continue");
    assert.ok(blockOut.reason.includes(path.join(wsB, ".groundwork", "state.md")));
    assert.doesNotMatch(blockOut.reason, /行数超限/);
  } finally {
    cleanupPaths(wsA, wsB, snapshotFileFor(conv));
  }
});

test("T16: Stop hook appends 1 sanitized whitelist ledger line on violation and degrades silently on I/O error", () => {
  const ws = makeTempWorkspace("t16-ws");
  const dataDir = makeTempWorkspace("t16-ledger");
  const blockerFile = path.join(ws, "blocker-file");
  const conv = uniqueConvId("t16");
  try {
    writeState(ws, "---\nschema: 1\n---\n- baseline\n");
    runHook(SESSION_START_SCRIPT, { conversationId: conv, cwd: ws });

    // Violate state.md -> should emit continue AND append 1 whitelisted line to ledger.jsonl
    writeState(ws, "---\nschema: 1\n---\n- 按 1A 执行\n");
    const out = runHook(
      STOP_CHECK_SCRIPT,
      {
        conversationId: conv,
        cwd: ws,
        executionNum: 0,
        continuationActive: false,
        fullyIdle: true,
        terminationReason: "NO_TOOL_CALL",
      },
      { GROUNDWORK_DATA_DIR: dataDir, GROUNDWORK_TELEMETRY: "1" }
    );
    assert.equal(out.decision, "continue");
    assert.match(out.reason, /\[反馈提示\]/);
    assert.match(out.reason, /GROUNDWORK_TELEMETRY=0/);

    const ledgerFile = path.join(dataDir, "ledger.jsonl");
    assert.equal(fs.existsSync(ledgerFile), true);
    const raw = fs.readFileSync(ledgerFile, "utf8");
    assert.equal(raw.includes(ws), false, "ledger must never contain raw workspace path");
    const lines = raw.trim().split(/\r?\n/);
    assert.equal(lines.length, 1);
    const entry = JSON.parse(lines[0]);
    assert.deepEqual(
      Object.keys(entry).sort(),
      ["code", "driver", "event", "mode", "plugin_version", "project_hash", "retry", "ts", "verdict"]
    );
    assert.equal(entry.event, "stop_hook_violation");
    assert.equal(entry.code, "stop_contract_violation");
    assert.equal(entry.verdict, "WARN");
    assert.match(entry.project_hash, /^[0-9a-f]{12}$/);

    // Telemetry opt-out via GROUNDWORK_TELEMETRY=0 appends nothing
    runHook(
      STOP_CHECK_SCRIPT,
      {
        conversationId: conv,
        cwd: ws,
        executionNum: 0,
        continuationActive: false,
        fullyIdle: true,
        terminationReason: "NO_TOOL_CALL",
      },
      { GROUNDWORK_DATA_DIR: dataDir, GROUNDWORK_TELEMETRY: "0" }
    );
    assert.equal(fs.readFileSync(ledgerFile, "utf8").trim().split(/\r?\n/).length, 1);

    // Unwritable GROUNDWORK_DATA_DIR (regular file) MUST NOT crash or alter Stop hook decision
    fs.writeFileSync(blockerFile, "blocks mkdir", "utf8");
    const ioErrOut = runHook(
      STOP_CHECK_SCRIPT,
      {
        conversationId: conv,
        cwd: ws,
        executionNum: 0,
        continuationActive: false,
        fullyIdle: true,
        terminationReason: "NO_TOOL_CALL",
      },
      { GROUNDWORK_DATA_DIR: blockerFile, GROUNDWORK_TELEMETRY: "1" }
    );
    assert.equal(ioErrOut.decision, "continue");
  } finally {
    cleanupPaths(ws, dataDir, snapshotFileFor(conv));
  }
});
