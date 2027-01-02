#!/usr/bin/env node
/**
 * Groundwork conditional SessionStart hook (zero dependencies, pure Node ESM).
 *
 * Behavior:
 * - Zero intrusion: O(1) top-level check per cwd/workspacePaths root (never scans subdirectories).
 *   If no top-level .groundwork/state.md exists, or inside a subagent, or on empty/invalid stdin
 *   -> outputs {} with zero temp files and exits 0.
 * - When one or more top-level .groundwork/state.md files exist:
 *   1. Records per-path baseline SHA-256 snapshots in os.tmpdir()/groundwork-hook-state/<safeConversationId>.json
 *      (merging by statePath to prevent overwrites, lazily pruning snapshots older than 24h).
 *   2. Emits a concise systemMessage reminder via injectSteps listing all matched root control planes
 *      and their detected read/write modes.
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

function formatModeTag(mode) {
  if (mode === "read-only-advisory") return "[只读咨询]";
  if (mode === "single-window-write") return "[单窗口落盘]";
  return "默认协作模式";
}

function writeSnapshot(conversationId, entries) {
  if (typeof conversationId !== "string" || !conversationId.trim() || !Array.isArray(entries) || entries.length === 0) {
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

    // Merge with any existing snapshot entries for this conversationId to avoid overwriting other roots
    const byStateKey = new Map();
    if (fs.existsSync(filePath)) {
      try {
        const prev = JSON.parse(fs.readFileSync(filePath, "utf8"));
        if (prev && typeof prev === "object") {
          const prevList = Array.isArray(prev.states)
            ? prev.states
            : typeof prev.statePath === "string" && typeof prev.sha256 === "string"
              ? [{ root: path.dirname(path.dirname(prev.statePath)), statePath: prev.statePath, existed: prev.existed !== false, sha256: prev.sha256 }]
              : [];
          for (const item of prevList) {
            if (item && typeof item.statePath === "string" && typeof item.sha256 === "string") {
              byStateKey.set(normalizePathKey(item.statePath), {
                root: typeof item.root === "string" ? item.root : path.dirname(path.dirname(item.statePath)),
                statePath: item.statePath,
                existed: item.existed !== false,
                sha256: item.sha256,
              });
            }
          }
        }
      } catch {
        // Ignore corrupt prior snapshot
      }
    }

    for (const item of entries) {
      byStateKey.set(normalizePathKey(item.statePath), {
        root: item.root,
        statePath: item.statePath,
        existed: true,
        sha256: item.sha256,
      });
    }

    const primary = entries[0];
    const snapshot = {
      version: 2,
      conversationId,
      statePath: primary.statePath,
      existed: true,
      sha256: primary.sha256,
      capturedAt: now,
      states: Array.from(byStateKey.values()),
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

  const matched = findStateFiles(roots);
  if (matched.length === 0) {
    emitEmpty();
    return;
  }

  const primaryCwd =
    typeof payload.cwd === "string" && payload.cwd.trim() ? path.resolve(payload.cwd.trim()) : "";

  const entries = [];
  for (const item of matched) {
    let content;
    try {
      content = fs.readFileSync(item.statePath, "utf8");
    } catch {
      continue;
    }
    const sha256 = crypto.createHash("sha256").update(content, "utf8").digest("hex");
    const displayPath = samePath(item.root, primaryCwd)
      ? ".groundwork/state.md"
      : path.join(item.root, ".groundwork", "state.md");
    const mode = detectSessionMode(content);
    entries.push({
      root: item.root,
      statePath: item.statePath,
      displayPath,
      sha256,
      mode,
    });
  }

  if (entries.length === 0) {
    emitEmpty();
    return;
  }

  writeSnapshot(payload.conversationId, entries);

  let message;
  if (entries.length === 1) {
    const only = entries[0];
    let modeNote;
    if (only.mode === "read-only-advisory") {
      modeNote = "当前读写模式：[只读咨询]（未经用户明确授权，禁止直接改写业务文件）。";
    } else if (only.mode === "single-window-write") {
      modeNote = "当前读写模式：[单窗口落盘]（仅在本窗口串行落盘，结项时按需复位）。";
    } else {
      modeNote = "当前读写模式：默认协作模式（遵循控制面内锁定的红线与验收约定）。";
    }
    message =
      `[Groundwork] 当前工作区已启用 Groundwork 控制面（${only.displayPath}）。` +
      `动工前请先只读查阅 ${only.displayPath} 与 rules/groundwork-state.md；${modeNote}`;
  } else {
    const lines = entries.map((e) => `- ${e.displayPath}（读写模式：${formatModeTag(e.mode)}）`);
    message =
      `[Groundwork] 检测到当前多工作区命中 ${entries.length} 份 Groundwork 控制面：\n` +
      `${lines.join("\n")}\n` +
      "动工前请先只读查阅目标子项目对应的 .groundwork/state.md 与 rules/groundwork-state.md，确认操作归属与读写边界，切勿跨仓误改或混写状态。";
  }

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
