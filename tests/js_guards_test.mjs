#!/usr/bin/env node
// Cross-runtime test suite for Pi (`extensions/pi-destructive-guard.ts`)
// and OpenCode 2.x (`plugins/opencode-destructive-guard.js`) against shared fixtures
// and PowerShell / runtime-$HOME edge cases.

import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import piGuardSetup from "../extensions/pi-destructive-guard.ts";
import * as opencodeModule from "../plugins/opencode-destructive-guard.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const fixtures = JSON.parse(fs.readFileSync(path.join(__dirname, "guard_fixtures.json"), "utf8"));

// 1. Validate OpenCode 2.x export shape (single default `{ id, setup }` object; no legacy V1 `server()`)
assert.deepEqual(
  Object.keys(opencodeModule),
  ["default"],
  "OpenCode 2.x plugin must only have a single default export (no duplicate named export)"
);
const opencodePlugin = opencodeModule.default;
assert.equal(typeof opencodePlugin, "object", "OpenCode 2.x default export must be a definition object");
assert.equal(opencodePlugin.id, "yadl-destructive-guard");
assert.equal(typeof opencodePlugin.setup, "function");
assert.equal(opencodePlugin.server, undefined, "Legacy OpenCode 1.x server() export must not exist");

// 2. Wire Pi handler
let piHandler = null;
piGuardSetup({
  on(event, handler) {
    if (event === "tool_call") piHandler = handler;
  },
});
assert.equal(typeof piHandler, "function", "Pi guard must register a tool_call listener");

// 3. Wire OpenCode 2.x hooks (`permission.evaluate` + `tool.execute.before`)
let permissionHook = null;
let toolBeforeHook = null;
await opencodePlugin.setup({
  permission: {
    async hook(name, fn) {
      if (name === "evaluate") permissionHook = fn;
    },
  },
  tool: {
    async hook(name, fn) {
      if (name === "execute.before") toolBeforeHook = fn;
    },
  },
});
assert.equal(typeof permissionHook, "function", "OpenCode 2.x setup must register ctx.permission.hook('evaluate')");
assert.equal(typeof toolBeforeHook, "function", "OpenCode 2.x setup must register ctx.tool.hook('execute.before')");

// Also wire a setup without ctx.permission to verify tool.execute.before ask-fallback
let toolOnlyBeforeHook = null;
await opencodePlugin.setup({
  tool: {
    async hook(name, fn) {
      if (name === "execute.before") toolOnlyBeforeHook = fn;
    },
  },
});

for (const { command, expected } of fixtures) {
  // --- Test Pi across BOTH `bash` and `powershell` ---
  for (const toolName of ["bash", "powershell"]) {
    // Headless mode (hasUI: false): both deny and ask block
    const headlessRes = await piHandler({ toolName, input: { command } }, { hasUI: false });
    if (expected === "allow") {
      assert.equal(headlessRes, undefined, `Pi (${toolName}, headless) should allow: ${command}`);
    } else {
      assert.equal(headlessRes?.block, true, `Pi (${toolName}, headless) should block (${expected}): ${command}`);
    }

    // Interactive TUI mode (hasUI: true)
    let confirmCalls = 0;
    const approveRes = await piHandler(
      { toolName, input: { command } },
      {
        hasUI: true,
        ui: {
          async confirm() {
            confirmCalls += 1;
            return true;
          },
        },
      }
    );
    if (expected === "deny") {
      assert.equal(approveRes?.block, true, `Pi (${toolName}, TUI) must hard-deny without confirming: ${command}`);
      assert.equal(confirmCalls, 0, `Pi must not prompt on hard-deny: ${command}`);
    } else if (expected === "ask") {
      assert.equal(confirmCalls, 1, `Pi (${toolName}, TUI) must prompt on ask: ${command}`);
      assert.equal(approveRes, undefined, `Pi (${toolName}, TUI) should allow when user confirms: ${command}`);

      const declineRes = await piHandler(
        { toolName, input: { command } },
        {
          hasUI: true,
          ui: {
            async confirm() {
              return false;
            },
          },
        }
      );
      assert.equal(declineRes?.block, true, `Pi (${toolName}, TUI) must block when user declines: ${command}`);
    } else {
      assert.equal(confirmCalls, 0);
      assert.equal(approveRes, undefined);
    }
  }

  // --- Test OpenCode 2.x permission.evaluate + tool.execute.before (`input` and `args`) ---
  const permEvent = { action: "shell", resources: [command], effect: "allow" };
  await permissionHook(permEvent);
  assert.equal(permEvent.effect, expected, `OpenCode 2.x permission.evaluate expected ${expected} for: ${command}`);
  if (expected !== "allow") {
    assert.ok(permEvent.message && !permEvent.message.includes("ALLOW_DESTRUCTIVE"));
  }

  if (expected === "deny") {
    await assert.rejects(
      () => toolBeforeHook({ tool: "shell", input: { command } }),
      /\[YADL Guard\]/,
      `OpenCode 2.x execute.before (input) must hard-reject deny command: ${command}`
    );
    await assert.rejects(
      () => toolBeforeHook({ tool: "shell", args: { command } }),
      /\[YADL Guard\]/,
      `OpenCode 2.x execute.before (args) must hard-reject deny command: ${command}`
    );
  } else {
    await toolBeforeHook({ tool: "shell", input: { command } });
    await toolBeforeHook({ tool: "shell", args: { command } });
  }

  // Tool-only fallback (when ctx.permission is absent) must block both deny and ask
  if (expected === "allow") {
    await toolOnlyBeforeHook({ tool: "shell", input: { command } });
  } else {
    let caught = null;
    try {
      await toolOnlyBeforeHook({ tool: "shell", input: { command } });
    } catch (err) {
      caught = err;
    }
    assert.ok(caught instanceof Error, `OpenCode 2.x tool-only fallback must throw for (${expected}): ${command}`);
    assert.ok(
      !caught.message.includes("ALLOW_DESTRUCTIVE"),
      `OpenCode error message must not advertise a bypass: ${caught.message}`
    );
  }
}

// 4. Dialect-specific PowerShell & expanded runtime $HOME cases
const runtimeHome = process.env.HOME || os.homedir();
const powershellCases = [
  { command: "git `\n  push --force origin main", expected: "deny" },
  { command: "Write-Host \"ok`n\"; rm -rf /", expected: "deny" },
  { command: "Write-Host \"a`nb`nc\"; Remove-Item -Recurse -Force ~", expected: "deny" },
  { command: "& \"C:\\Program Files\\Git\\cmd\\git.exe\" push --force origin main", expected: "deny" },
  { command: "C:\\Git\\cmd\\git.exe push --force origin main", expected: "deny" },
  { command: ".\\node_modules\\.bin\\prisma.cmd migrate reset", expected: "ask" },
  { command: `rm -rf "${runtimeHome}"`, expected: "deny" },
  { command: `rm -rf "${runtimeHome}/workspace/tmp-build"`, expected: "allow" },
];

for (const { command, expected } of powershellCases) {
  const piRes = await piHandler({ toolName: "powershell", input: { command } }, { hasUI: false });
  if (expected === "allow") {
    assert.equal(piRes, undefined, `Pi PowerShell dialect should allow: ${command}`);
  } else {
    assert.equal(piRes?.block, true, `Pi PowerShell dialect should block (${expected}): ${command}`);
  }

  let confirmations = 0;
  const interactive = await piHandler({ toolName: "powershell", input: { command } }, {
    hasUI: true, ui: { async confirm() { confirmations += 1; return true; } },
  });
  assert.equal(confirmations, expected === "ask" ? 1 : 0);
  assert.equal(Boolean(interactive?.block), expected === "deny");

  const ocEvent = { action: "powershell", resources: [command], effect: "allow" };
  await permissionHook(ocEvent);
  assert.equal(ocEvent.effect, expected, `OpenCode 2.x PowerShell dialect expected ${expected} for: ${command}`);
}

// Verify non-shell tools are ignored cleanly
assert.equal(await piHandler({ toolName: "read", input: { command: "rm -rf /" } }, { hasUI: false }), undefined);
await toolBeforeHook({ tool: "read", input: { command: "rm -rf /" } });

console.log(`✔ Passed all ${fixtures.length} shared fixtures + ${powershellCases.length} PowerShell/HOME checks across Pi and OpenCode 2.x.`);
