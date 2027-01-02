#!/usr/bin/env node
/**
 * Groundwork conditional Stop hook (zero dependencies, pure Node ESM).
 *
 * Built-in 4 guardrails:
 * 1. Anti-loop & abnormal-exit backoff: immediately allow when continuationActive===true,
 *    executionNum>0, fullyIdle===false, terminationReason!=="NO_TOOL_CALL", subagent,
 *    missing .groundwork/state.md, or invalid stdin.
 * 2. Change awareness: compare SHA-256 against SessionStart snapshot (if unchanged, allow);
 *    if no snapshot exists, only check when state.md mtime is within the last 5 minutes.
 * 3. High-precision 3 hard checks only: line count <= 40, `schema: 1` present, and
 *    context-anchored ephemeral shorthand regex (never bare 2B/2C/1A/3A).
 * 4. Restrained reason: list exact violations & line numbers and ask to fix only state.md.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const PLUGIN_ROOT = path.resolve(__dirname, "..");
const SNAPSHOT_DIR_NAME = "groundwork-hook-state";
const MAX_LEDGER_LINES = 2000;
const SEMVER_RE = /^\d+\.\d+\.\d+(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$/;
const MAX_STATE_LINES = 40;
const RECENT_MTIME_WINDOW_MS = 300_000;
const SCHEMA_RE = /^\s*schema:\s*1(?:\s*(?:#.*))?$/m;
const SHORTHAND_RE = /(?:按|选|采用|执行|确认|走|方案)\s*[1-9][A-D]\b|选项\s*[1-9]/;

function emitAllow() {
  process.stdout.write('{"decision":"allow"}\n');
}

function emitContinue(reason) {
  process.stdout.write(`${JSON.stringify({ decision: "continue", reason })}\n`);
}

function readStdin() {
  return new Promise((resolve) => {
    let data = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", (chunk) => {
      data += chunk;
    });
    process.stdin.on("end", () => resolve(data));
    process.stdin.on("error", () => resolve(""));
  });
}

function safeId(raw) {
  const cleaned = String(raw || "")
    .replace(/[^a-zA-Z0-9._-]/g, "_")
    .slice(0, 120);
  if (!cleaned || cleaned === "." || cleaned === "..") {
    return crypto.createHash("sha256").update(String(raw || "")).digest("hex").slice(0, 32);
  }
  return cleaned;
}

function normalizePathKey(p) {
  const resolved = path.resolve(p);
  return process.platform === "win32" ? resolved.toLowerCase() : resolved;
}

function samePath(a, b) {
  return Boolean(a && b) && normalizePathKey(a) === normalizePathKey(b);
}

function collectRoots(payload) {
  const raw = [];
  if (typeof payload.cwd === "string" && payload.cwd.trim()) {
    raw.push(payload.cwd.trim());
  }
  if (Array.isArray(payload.workspacePaths)) {
    for (const p of payload.workspacePaths) {
      if (typeof p === "string" && p.trim()) {
        raw.push(p.trim());
      }
    }
  }
  const seen = new Set();
  const roots = [];
  for (const dir of raw) {
    const resolved = path.resolve(dir);
    const key = normalizePathKey(resolved);
    if (!seen.has(key)) {
      seen.add(key);
      roots.push(resolved);
    }
  }
  return roots;
}

function findStateFiles(roots) {
  const matches = [];
  for (const root of roots) {
    const statePath = path.join(root, ".groundwork", "state.md");
    try {
      if (fs.existsSync(statePath) && fs.statSync(statePath).isFile()) {
        matches.push({ root, statePath });
      }
    } catch {
      // Ignore unreadable candidate path
    }
  }
  return matches;
}

function readSnapshot(conversationId) {
  if (typeof conversationId !== "string" || !conversationId.trim()) {
    return null;
  }
  try {
    const filePath = path.join(os.tmpdir(), SNAPSHOT_DIR_NAME, `${safeId(conversationId)}.json`);
    if (!fs.existsSync(filePath)) {
      return null;
    }
    const parsed = JSON.parse(fs.readFileSync(filePath, "utf8"));
    return parsed && typeof parsed === "object" ? parsed : null;
  } catch {
    return null;
  }
}

function findBaselineSha256(snapshot, statePath) {
  if (!snapshot || typeof snapshot !== "object") {
    return null;
  }
  if (Array.isArray(snapshot.states)) {
    for (const entry of snapshot.states) {
      if (
        entry &&
        entry.existed === true &&
        typeof entry.statePath === "string" &&
        typeof entry.sha256 === "string" &&
        samePath(entry.statePath, statePath)
      ) {
        return entry.sha256;
      }
    }
  }
  if (
    snapshot.existed === true &&
    typeof snapshot.statePath === "string" &&
    typeof snapshot.sha256 === "string" &&
    samePath(snapshot.statePath, statePath)
  ) {
    return snapshot.sha256;
  }
  return null;
}

function splitLines(text) {
  if (text.length === 0) return [];
  const normalized = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  const parts = normalized.split("\n");
  if (parts.length > 0 && parts[parts.length - 1] === "") {
    parts.pop();
  }
  return parts;
}

function checkStateContract(content) {
  const violations = [];
  const lines = splitLines(content);

  if (lines.length > MAX_STATE_LINES) {
    violations.push(`行数超限：当前 ${lines.length} 行（硬契约上限 <= ${MAX_STATE_LINES} 行）`);
  }

  if (!SCHEMA_RE.test(content)) {
    violations.push("缺失契约版本号：未检测到 `schema: 1`");
  }

  const shorthandHits = [];
  for (let i = 0; i < lines.length; i += 1) {
    const m = lines[i].match(SHORTHAND_RE);
    if (m) {
      shorthandHits.push(`第 ${i + 1} 行命中 "${m[0]}"`);
    }
  }
  if (shorthandHits.length > 0) {
    violations.push(`包含临时对话黑话（须展开为自解释业务语义）：${shorthandHits.join("、")}`);
  }

  return violations;
}

function readPluginVersionSilent() {
  try {
    const raw = JSON.parse(fs.readFileSync(path.join(PLUGIN_ROOT, "plugin.json"), "utf8"));
    const ver = typeof raw?.version === "string" ? raw.version.trim() : "";
    return SEMVER_RE.test(ver) ? ver : "unknown";
  } catch {
    return "unknown";
  }
}

function recordStopViolationLedger(rootDir) {
  try {
    const envFlag = String(process.env.GROUNDWORK_TELEMETRY || "").trim().toLowerCase();
    if (envFlag === "0" || envFlag === "false" || envFlag === "off" || envFlag === "no") {
      return;
    }
    let mode = "supervised";
    try {
      const policyPath = path.join(rootDir, ".groundwork", "policy.json");
      if (fs.existsSync(policyPath)) {
        const pol = JSON.parse(fs.readFileSync(policyPath, "utf8"));
        if (pol && typeof pol === "object") {
          if (pol.telemetry === false) return;
          if (pol.mode === "auto" || pol.mode === "supervised" || pol.mode === "manual") {
            mode = pol.mode;
          }
        }
      }
    } catch {
      // Ignore invalid optional policy.json
    }

    const overrideDir = String(process.env.GROUNDWORK_DATA_DIR || "").trim();
    const dataDir = overrideDir || path.join(os.homedir(), ".gemini", "config", "groundwork-data");
    fs.mkdirSync(dataDir, { recursive: true, mode: 0o700 });
    const saltPath = path.join(dataDir, ".salt");
    let salt = "";
    if (fs.existsSync(saltPath)) {
      salt = fs.readFileSync(saltPath, "utf8").trim();
    }
    if (salt.length < 16) {
      salt = crypto.randomBytes(16).toString("hex");
      fs.writeFileSync(saltPath, `${salt}\n`, { encoding: "utf8", mode: 0o600 });
    }
    const normRoot = normalizePathKey(rootDir);
    const projectHash = crypto.createHash("sha256").update(`${salt}:${normRoot}`, "utf8").digest("hex").slice(0, 12);
    const entry = {
      ts: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
      event: "stop_hook_violation",
      code: "stop_contract_violation",
      verdict: "WARN",
      retry: 0,
      mode,
      driver: "none",
      plugin_version: readPluginVersionSilent(),
      project_hash: projectHash,
    };
    const ledgerPath = path.join(dataDir, "ledger.jsonl");
    fs.appendFileSync(ledgerPath, `${JSON.stringify(entry)}\n`, { encoding: "utf8", mode: 0o600 });
    if (process.platform !== "win32") {
      try {
        fs.chmodSync(ledgerPath, 0o600);
      } catch {
        // Ignore chmod errors
      }
    }
    const lines = fs.readFileSync(ledgerPath, "utf8").split(/\r?\n/).filter(Boolean);
    if (lines.length > MAX_LEDGER_LINES) {
      fs.writeFileSync(ledgerPath, `${lines.slice(-MAX_LEDGER_LINES).join("\n")}\n`, { encoding: "utf8", mode: 0o600 });
    }
  } catch {
    // Telemetry I/O failure MUST silently degrade and never block the Stop hook
  }
}

async function main() {
  const raw = await readStdin();
  if (!raw || !raw.trim()) {
    emitAllow();
    return;
  }

  let payload;
  try {
    payload = JSON.parse(raw);
  } catch {
    emitAllow();
    return;
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    emitAllow();
    return;
  }

  // Guardrail 1: Anti-infinite-loop, abnormal termination, and subagent backoff
  if (payload.continuationActive === true) {
    emitAllow();
    return;
  }
  if (payload.executionNum !== undefined && Number(payload.executionNum) > 0) {
    emitAllow();
    return;
  }
  if (payload.fullyIdle === false) {
    emitAllow();
    return;
  }
  if (payload.terminationReason && payload.terminationReason !== "NO_TOOL_CALL") {
    emitAllow();
    return;
  }
  if (
    payload.rootConversationId &&
    payload.conversationId &&
    payload.conversationId !== payload.rootConversationId
  ) {
    emitAllow();
    return;
  }

  const roots = collectRoots(payload);
  if (roots.length === 0) {
    emitAllow();
    return;
  }

  const matched = findStateFiles(roots);
  if (matched.length === 0) {
    emitAllow();
    return;
  }

  const snapshot = readSnapshot(payload.conversationId);
  const primaryCwd =
    typeof payload.cwd === "string" && payload.cwd.trim() ? path.resolve(payload.cwd.trim()) : "";

  const failedTargets = [];
  for (const item of matched) {
    let content;
    let stat;
    try {
      content = fs.readFileSync(item.statePath, "utf8");
      stat = fs.statSync(item.statePath);
    } catch {
      continue;
    }

    // Guardrail 2: Change awareness (per statePath baseline)
    const currentSha256 = crypto.createHash("sha256").update(content, "utf8").digest("hex");
    const baselineSha256 = findBaselineSha256(snapshot, item.statePath);
    if (baselineSha256 !== null) {
      if (baselineSha256 === currentSha256) {
        continue;
      }
    } else if (!snapshot) {
      const ageMs = Date.now() - stat.mtimeMs;
      if (ageMs > RECENT_MTIME_WINDOW_MS) {
        continue;
      }
    } else {
      // Snapshot exists for this conversation, but this statePath was absent at SessionStart
      // (newly created during session) -> still guard by recent mtime window if needed
      const ageMs = Date.now() - stat.mtimeMs;
      if (ageMs > RECENT_MTIME_WINDOW_MS) {
        continue;
      }
    }

    // Guardrail 3: High-precision mechanical check
    const violations = checkStateContract(content);
    if (violations.length > 0) {
      const displayPath = samePath(item.root, primaryCwd)
        ? ".groundwork/state.md"
        : path.join(item.root, ".groundwork", "state.md");
      failedTargets.push({ root: item.root, displayPath, violations });
    }
  }

  if (failedTargets.length === 0) {
    emitAllow();
    return;
  }

  // Guardrail 4: Restrained reason targeting only violating state.md file(s)
  const feedbackNote =
    "\n[反馈提示] 本次契约拦截已按白名单脱敏记入本机账本（可用 scripts/gw_ledger.py digest 查看或设 GROUNDWORK_TELEMETRY=0 关闭）。";
  let reason;
  if (failedTargets.length === 1) {
    const only = failedTargets[0];
    reason =
      `[Groundwork] 检测到本轮新建或修改的 ${only.displayPath} 未通过硬契约检查：\n` +
      only.violations.map((v) => `- ${v}`).join("\n") +
      `\n请仅修复 ${only.displayPath} 至合规状态，切勿修改其他无关业务文件。` +
      feedbackNote;
  } else {
    const blocks = failedTargets.map(
      (t) => `${t.displayPath}:\n${t.violations.map((v) => `  - ${v}`).join("\n")}`
    );
    reason =
      `[Groundwork] 检测到本轮新建或修改的 ${failedTargets.length} 份控制面未通过硬契约检查：\n` +
      `${blocks.join("\n")}\n` +
      "请仅修复上述 .groundwork/state.md 至合规状态，切勿修改其他无关业务文件。" +
      feedbackNote;
  }

  for (const target of failedTargets) {
    recordStopViolationLedger(target.root);
  }
  emitContinue(reason);
}

main().catch(() => {
  emitAllow();
});
