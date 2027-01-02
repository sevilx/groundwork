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

const SNAPSHOT_DIR_NAME = "groundwork-hook-state";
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
    if (!seen.has(resolved)) {
      seen.add(resolved);
      roots.push(resolved);
    }
  }
  return roots;
}

function findStateFile(roots) {
  for (const root of roots) {
    const statePath = path.join(root, ".groundwork", "state.md");
    try {
      if (fs.existsSync(statePath) && fs.statSync(statePath).isFile()) {
        return { root, statePath };
      }
    } catch {
      // Ignore unreadable candidate path
    }
  }
  return null;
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

  const found = findStateFile(roots);
  if (!found) {
    emitAllow();
    return;
  }

  let content;
  let stat;
  try {
    content = fs.readFileSync(found.statePath, "utf8");
    stat = fs.statSync(found.statePath);
  } catch {
    emitAllow();
    return;
  }

  // Guardrail 2: Change awareness
  const currentSha256 = crypto.createHash("sha256").update(content, "utf8").digest("hex");
  const snapshot = readSnapshot(payload.conversationId);
  if (snapshot) {
    const sameTarget =
      typeof snapshot.statePath === "string" &&
      path.resolve(snapshot.statePath) === path.resolve(found.statePath);
    if (snapshot.existed === true && sameTarget && snapshot.sha256 === currentSha256) {
      emitAllow();
      return;
    }
  } else {
    const ageMs = Date.now() - stat.mtimeMs;
    if (ageMs > RECENT_MTIME_WINDOW_MS) {
      emitAllow();
      return;
    }
  }

  // Guardrail 3: High-precision mechanical check
  const violations = checkStateContract(content);
  if (violations.length === 0) {
    emitAllow();
    return;
  }

  // Guardrail 4: Restrained reason targeting only state.md
  const primaryCwd =
    typeof payload.cwd === "string" && payload.cwd.trim() ? path.resolve(payload.cwd.trim()) : "";
  const displayPath =
    primaryCwd && found.root === primaryCwd
      ? ".groundwork/state.md"
      : path.join(found.root, ".groundwork", "state.md");

  const reason =
    `[Groundwork] 检测到本轮新建或修改的 ${displayPath} 未通过硬契约检查：\n` +
    violations.map((v) => `- ${v}`).join("\n") +
    `\n请仅修复 ${displayPath} 至合规状态，切勿修改其他无关业务文件。`;

  emitContinue(reason);
}

main().catch(() => {
  emitAllow();
});
