#!/usr/bin/env node
/**
 * Groundwork conditional SessionStart hook (zero dependencies, pure Node ESM).
 *
 * Behavior:
 * - Zero intrusion: if cwd/workspacePaths has no top-level .groundwork/state.md,
 *   or if running inside a subagent, or on empty/invalid stdin -> outputs {} and exits 0.
 * - When .groundwork/state.md exists:
 *   1. Records baseline SHA-256 snapshot in os.tmpdir()/groundwork-hook-state/<safeConversationId>.json
 *      (lazily pruning snapshots older than 24h) for Stop-hook change awareness.
 *   2. Emits a concise systemMessage reminder via injectSteps with detected read/write mode.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const SNAPSHOT_DIR_NAME = "groundwork-hook-state";
const SNAPSHOT_TTL_MS = 24 * 60 * 60 * 1000;

function emitEmpty() {
  process.stdout.write("{}\n");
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

function detectSessionMode(content) {
  const fmMatch = content.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (fmMatch) {
    const modeLine = fmMatch[1].match(/^\s*session_mode\s*:\s*(.+?)\s*$/m);
    if (modeLine) {
      const val = modeLine[1].replace(/^["']|["']$/g, "").trim().toLowerCase();
      if (
        val.includes("read-only") ||
        val.includes("readonly") ||
        val.includes("只读咨询")
      ) {
        return "read-only-advisory";
      }
      if (
        val.includes("single-window") ||
        val.includes("write") ||
        val.includes("单窗口落盘")
      ) {
        return "single-window-write";
      }
    }
  }

  const body = fmMatch ? content.slice(fmMatch[0].length) : content;
  const hasReadOnly = body.includes("[只读咨询]");
  const hasSingleWrite = body.includes("[单窗口落盘]");

  if (hasReadOnly && !hasSingleWrite) {
    return "read-only-advisory";
  }
  if (hasSingleWrite && !hasReadOnly) {
    return "single-window-write";
  }
  if (hasReadOnly && hasSingleWrite) {
    // Template phrasing like "默认 [只读咨询]；仅用户明确授权时切 [单窗口落盘]" defaults to read-only.
    const explicitWrite = /(?:当前模式|写入模式|会话模式)\s*[:：]\s*`?\[单窗口落盘\]`?/.test(body);
    return explicitWrite ? "single-window-write" : "read-only-advisory";
  }
  return "standard";
}

function writeSnapshot(conversationId, statePath, sha256) {
  if (typeof conversationId !== "string" || !conversationId.trim()) {
    return;
  }
  try {
    const stateDir = path.join(os.tmpdir(), SNAPSHOT_DIR_NAME);
    fs.mkdirSync(stateDir, { recursive: true });
    const now = Date.now();

    // Lazily prune snapshots older than 24h
    try {
      for (const entry of fs.readdirSync(stateDir)) {
        if (!entry.endsWith(".json")) continue;
        const full = path.join(stateDir, entry);
        try {
          const st = fs.statSync(full);
          if (st.isFile() && now - st.mtimeMs > SNAPSHOT_TTL_MS) {
            fs.unlinkSync(full);
          }
        } catch {
          // Ignore individual file errors
        }
      }
    } catch {
      // Ignore cleanup errors
    }

    const filePath = path.join(stateDir, `${safeId(conversationId)}.json`);
    const snapshot = {
      version: 1,
      conversationId,
      statePath,
      existed: true,
      sha256,
      capturedAt: now,
    };
    fs.writeFileSync(filePath, JSON.stringify(snapshot), "utf8");
  } catch {
    // Never fail session start on snapshot I/O error
  }
}

async function main() {
  const raw = await readStdin();
  if (!raw || !raw.trim()) {
    emitEmpty();
    return;
  }

  let payload;
  try {
    payload = JSON.parse(raw);
  } catch {
    emitEmpty();
    return;
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    emitEmpty();
    return;
  }

  // Subagent skip: avoid injecting parent workspace reminders into subagents
  if (
    payload.rootConversationId &&
    payload.conversationId &&
    payload.conversationId !== payload.rootConversationId
  ) {
    emitEmpty();
    return;
  }

  const roots = collectRoots(payload);
  if (roots.length === 0) {
    emitEmpty();
    return;
  }

  const found = findStateFile(roots);
  if (!found) {
    emitEmpty();
    return;
  }

  let content;
  try {
    content = fs.readFileSync(found.statePath, "utf8");
  } catch {
    emitEmpty();
    return;
  }

  const sha256 = crypto.createHash("sha256").update(content, "utf8").digest("hex");
  writeSnapshot(payload.conversationId, found.statePath, sha256);

  const primaryCwd =
    typeof payload.cwd === "string" && payload.cwd.trim() ? path.resolve(payload.cwd.trim()) : "";
  const displayPath =
    primaryCwd && found.root === primaryCwd
      ? ".groundwork/state.md"
      : path.join(found.root, ".groundwork", "state.md");

  const mode = detectSessionMode(content);
  let modeNote;
  if (mode === "read-only-advisory") {
    modeNote = "当前读写模式：[只读咨询]（未经用户明确授权，禁止直接改写业务文件）。";
  } else if (mode === "single-window-write") {
    modeNote = "当前读写模式：[单窗口落盘]（仅在本窗口串行落盘，结项时按需复位）。";
  } else {
    modeNote = "当前读写模式：默认协作模式（遵循控制面内锁定的红线与验收约定）。";
  }

  const message =
    `[Groundwork] 当前工作区已启用 Groundwork 控制面（${displayPath}）。` +
    `动工前请先只读查阅 ${displayPath} 与 rules/groundwork-state.md；${modeNote}`;

  process.stdout.write(
    `${JSON.stringify({
      injectSteps: [
        {
          systemMessage: {
            systemMessage: message,
          },
        },
      ],
    })}\n`
  );
}

main().catch(() => {
  emitEmpty();
});
