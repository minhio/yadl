// Zero-dependency Pi Coding Agent safety extension (`pi.dev`) for YADL (Yet Another Dev Loop).
// Hard-blocks catastrophic commands and gates destructive git/DB/prod-deploy commands
// across both `bash` and `powershell` via TUI confirmation (failing closed in headless `-p` mode).

interface ToolCallEvent {
  toolName?: string;
  tool?: string;
  input?: { command?: unknown; cmd?: unknown };
}

interface ExtensionUI {
  confirm(title: string, message: string): Promise<boolean>;
  notify?(message: string, level?: "info" | "warning" | "error"): void;
}

interface ExtensionContext {
  hasUI?: boolean;
  ui?: ExtensionUI;
}

interface PiExtensionAPI {
  on(
    event: "tool_call",
    handler: (
      ev: ToolCallEvent,
      ctx: ExtensionContext
    ) => Promise<{ block: boolean; reason: string } | undefined>
  ): void;
}

type GuardLevel = "allow" | "ask" | "deny";
type ShellDialect = "posix" | "powershell";

const REASON_RM_ROOT_HOME = "Blocked catastrophic recursive delete targeting root or home directory.";
const REASON_FORCE_PUSH_MAIN = "Blocked force-push to main/master branch.";
const REASON_DELETE_MAIN = "Blocked deleting remote main/master branch.";
const REASON_GIT_RESET_HARD = "Destructive git reset --hard discards uncommitted work.";
const REASON_GIT_CLEAN = "Destructive git clean deletes untracked files.";
const REASON_FORCE_PUSH_BRANCH = "Force-pushing rewrites remote history.";
const REASON_SQL_DROP = "Destructive SQL DROP statement detected.";
const REASON_SQL_TRUNCATE = "Destructive SQL TRUNCATE TABLE statement detected.";
const REASON_DB_RESET = "Destructive database reset/drop CLI command detected.";
const REASON_PROD_DEPLOY = "Direct production deployment/migration CLI detected outside CI.";

const ENV_ASSIGN_RE = /^[A-Za-z_][A-Za-z0-9_]*=.*$/;
const HOME_PARAM_RE = /^(?:\$\{HOME(?:[:?=-][^}]*)?\}|\$(?:env:(?:HOME|USERPROFILE)|\{env:(?:HOME|USERPROFILE)\}))/i;
const SQL_DROP_RE = /\bDROP\s+(?:DATABASE|SCHEMA|TABLE)\b/i;
const SQL_TRUNCATE_RE = /\bTRUNCATE\s+TABLE\b/i;
const SQL_PG_TRUNCATE_RE = /\bTRUNCATE\s+(?:ONLY\s+)?[A-Za-z_"][A-Za-z0-9_."$]*/i;

const HOME_OR_ROOT_TARGETS = new Set([
  "/",
  "/*",
  "/.",
  "/..",
  "~",
  "~/",
  "~/*",
  "~/.",
  "~/..",
  "$HOME",
  "$HOME/",
  "$HOME/*",
  "$HOME/.",
  "$HOME/..",
]);

const DRIVE_ROOT_TARGETS = new Set([
  "c:",
  "c:/",
  "c:/*",
  "c:/.",
  "c:/..",
  "$env:systemdrive",
  "$env:systemdrive/",
  "$env:systemdrive/*",
]);

const POWERSHELL_RM_CMDS = new Set(["remove-item", "ri", "rd", "rmdir", "del", "erase"]);

const GIT_GLOBAL_OPTS_WITH_ARG = new Set([
  "-C",
  "-c",
  "--git-dir",
  "--work-tree",
  "--namespace",
  "--super-prefix",
  "--config-env",
]);

const GIT_PUSH_OPTS_WITH_ARG = new Set(["-o", "--push-option", "--repo", "--receive-pack", "--exec"]);
const SUDO_OPTS_WITH_ARG = new Set(["-u", "-g", "-C", "-D", "-R", "-T", "-h", "-p", "-r", "-t"]);
const DOAS_OPTS_WITH_ARG = new Set(["-u", "-C", "-a"]);
const XARGS_OPTS_WITH_ARG = new Set([
  "-a",
  "--arg-file",
  "-d",
  "--delimiter",
  "-E",
  "-e",
  "-I",
  "-i",
  "-L",
  "-l",
  "--max-lines",
  "-n",
  "--max-args",
  "-P",
  "--max-procs",
  "-s",
  "--max-chars",
  "--process-slot-var",
]);

const POSIX_SHELL_OPTS_WITH_ARG = new Set(["-o", "+o", "-O", "+O", "--rcfile", "--init-file"]);
const PWSH_OPTS_WITH_ARG = new Set([
  "-executionpolicy",
  "-ep",
  "-ex",
  "-inputformat",
  "-if",
  "-outputformat",
  "-of",
  "-windowstyle",
  "-ws",
  "-configurationname",
  "-config",
  "-workingdirectory",
  "-wd",
]);

const SHELL_CONTROL_KEYWORDS = new Set(["!", "{", "}", "then", "do", "else", "elif", "if", "while", "until"]);
const SQL_SAFE_NON_EXEC_CMDS = new Set(["cat", "grep", "egrep", "fgrep", "rg", "ag", "ack", "git"]);
const DB_SQL_CLI_CMDS = new Set([
  "psql",
  "mysql",
  "mariadb",
  "sqlite3",
  "sqlcmd",
  "duckdb",
  "cockroach",
  "clickhouse-client",
  "snowsql",
  "usql",
]);

function shellQuote(arg: string): string {
  if (/^[A-Za-z0-9_./:@%+=-]+$/.test(arg)) return arg;
  return `'${arg.replace(/'/g, `'\\''`)}'`;
}

function coerceCommand(val: unknown): string {
  if (typeof val === "string") return val;
  if (Array.isArray(val)) {
    const parts: string[] = [];
    for (const item of val) {
      if (typeof item === "string" || typeof item === "number") {
        parts.push(shellQuote(String(item)));
      } else {
        return "";
      }
    }
    return parts.join(" ");
  }
  return "";
}

function isGroupBrace(cmd: string, idx: number): boolean {
  const prevOk = idx === 0 || " \t\n\r;&|()".includes(cmd[idx - 1]);
  const nextOk = idx + 1 === cmd.length || " \t\n\r;&|()".includes(cmd[idx + 1]);
  return prevOk && nextOk;
}

function isCommentStart(cmd: string, idx: number): boolean {
  return idx === 0 || " \t\n\r;&|()".includes(cmd[idx - 1]);
}

function scanDollarParen(cmd: string, innerStart: number, isPowerShell = false): [string, number] {
  let depth = 1;
  let j = innerStart;
  const n = cmd.length;
  let subSingle = false;
  let subDouble = false;
  let subEscaped = false;
  const escChar = isPowerShell ? "`" : "\\";

  while (j < n && depth > 0) {
    const c = cmd[j];
    if (subEscaped) {
      subEscaped = false;
      j += 1;
      continue;
    }
    if (c === escChar && !subSingle) {
      subEscaped = true;
      j += 1;
      continue;
    }
    if (c === "'" && !subDouble) {
      subSingle = !subSingle;
      j += 1;
      continue;
    }
    if (c === '"' && !subSingle) {
      subDouble = !subDouble;
      j += 1;
      continue;
    }
    if (!subSingle && !subDouble) {
      if (c === "#" && isCommentStart(cmd, j)) {
        while (j < n && cmd[j] !== "\n" && cmd[j] !== "\r") j += 1;
        continue;
      }
      if (c === "(") depth += 1;
      else if (c === ")") {
        depth -= 1;
        if (depth === 0) return [cmd.slice(innerStart, j), j + 1];
      }
    }
    j += 1;
  }
  return [cmd.slice(innerStart, j), j];
}

function scanBacktick(cmd: string, innerStart: number, inDouble: boolean): [string, number, boolean] {
  let j = innerStart;
  const n = cmd.length;
  let out = "";
  while (j < n) {
    const c = cmd[j];
    if (c === "\\" && j + 1 < n) {
      const nxt = cmd[j + 1];
      if (nxt === "`" || nxt === "\\" || nxt === "$" || (inDouble && nxt === '"')) {
        out += nxt;
        j += 2;
        continue;
      }
    }
    if (c === "`") return [out, j + 1, true];
    out += c;
    j += 1;
  }
  return [out, j, false];
}

function splitPipelines(cmd: string, dialect: ShellDialect = "posix"): string[][] {
  const isPowerShell = dialect === "powershell";
  const pipelines: string[][] = [];
  let segments: string[] = [];
  let buf = "";
  let inSingle = false;
  let inDouble = false;
  let escaped = false;
  let i = 0;
  const n = cmd.length;

  while (i < n) {
    const ch = cmd[i];
    if (escaped) {
      buf += ch;
      escaped = false;
      i += 1;
      continue;
    }
    if (!isPowerShell && ch === "\\" && !inSingle) {
      if (!inDouble && i + 1 < n && (cmd[i + 1] === "\n" || (cmd[i + 1] === "\r" && cmd[i + 2] === "\n"))) {
        i += cmd[i + 1] === "\r" ? 3 : 2;
        continue;
      }
      escaped = true;
      buf += ch;
      i += 1;
      continue;
    }
    if (ch === "'" && !inDouble) {
      inSingle = !inSingle;
      buf += ch;
      i += 1;
      continue;
    }
    if (ch === '"' && !inSingle) {
      inDouble = !inDouble;
      buf += ch;
      i += 1;
      continue;
    }
    if (!inSingle && !inDouble && ch === "#" && isCommentStart(cmd, i)) {
      while (i < n && cmd[i] !== "\n" && cmd[i] !== "\r") i += 1;
      continue;
    }
    if (!inSingle) {
      if (ch === "$" && i + 1 < n && cmd[i + 1] === "(") {
        const [inner, nextI] = scanDollarParen(cmd, i + 2, isPowerShell);
        const trimmed = inner.trim();
        if (trimmed) pipelines.push(...splitPipelines(trimmed, dialect));
        buf += "__SUBST__";
        i = nextI;
        continue;
      }
      if (ch === "`") {
        if (isPowerShell) {
          if (!inDouble && i + 1 < n && (cmd[i + 1] === "\n" || cmd[i + 1] === "\r")) {
            i += cmd[i + 1] === "\r" && cmd[i + 2] === "\n" ? 3 : 2;
            buf += " ";
            continue;
          }
          const [inner, nextI, closed] = scanBacktick(cmd, i + 1, inDouble);
          if (closed && !inner.includes("\n") && !inner.includes("\r") && /\s/.test(inner.trim())) {
            pipelines.push(...splitPipelines(inner.trim(), dialect));
            buf += "__SUBST__";
            i = nextI;
            continue;
          }
          escaped = true;
          buf += ch;
          i += 1;
          continue;
        }
        const [inner, nextI, closed] = scanBacktick(cmd, i + 1, inDouble);
        if (closed) {
          const trimmed = inner.trim();
          if (trimmed) pipelines.push(...splitPipelines(trimmed, dialect));
          buf += "__SUBST__";
          i = nextI;
          continue;
        }
      }
    }
    if (!inSingle && !inDouble) {
      if (
        ch === ";" ||
        ch === "\n" ||
        ch === "\r" ||
        ch === "(" ||
        ch === ")" ||
        ((ch === "{" || ch === "}") && isGroupBrace(cmd, i))
      ) {
        const seg = buf.trim();
        if (seg) segments.push(seg);
        if (segments.length && seg) {
          pipelines.push(segments);
          segments = [];
        }
        buf = "";
        i += 1;
        continue;
      }
      if (ch === "&" || ch === "|") {
        const doubled = i + 1 < n && cmd[i + 1] === ch;
        i += doubled ? 2 : 1;
        const seg = buf.trim();
        if (seg) segments.push(seg);
        if (segments.length && (doubled || ch === "&")) {
          pipelines.push(segments);
          segments = [];
        }
        buf = "";
        continue;
      }
    }
    buf += ch;
    i += 1;
  }

  const tail = buf.trim();
  if (tail) segments.push(tail);
  if (segments.length) pipelines.push(segments);
  return pipelines;
}

function tokenizeSegment(seg: string, dialect: ShellDialect = "posix"): string[] {
  const isPowerShell = dialect === "powershell";
  const escChar = isPowerShell ? "`" : "\\";
  const tokens: string[] = [];
  let cur = "";
  let hasToken = false;
  let inSingle = false;
  let inDouble = false;
  let escaped = false;

  for (const ch of seg) {
    if (escaped) {
      cur += ch;
      hasToken = true;
      escaped = false;
      continue;
    }
    if (ch === escChar && !inSingle) {
      escaped = true;
      hasToken = true;
      continue;
    }
    if (ch === "'" && !inDouble) {
      inSingle = !inSingle;
      hasToken = true;
      continue;
    }
    if (ch === '"' && !inSingle) {
      inDouble = !inDouble;
      hasToken = true;
      continue;
    }
    if (!inSingle && !inDouble && (ch === " " || ch === "\t")) {
      if (hasToken) {
        tokens.push(cur);
        cur = "";
        hasToken = false;
      }
      continue;
    }
    cur += ch;
    hasToken = true;
  }

  if (hasToken) tokens.push(cur);
  return tokens;
}

function basenameCmd(tok: string): string {
  const slashIdx = Math.max(tok.lastIndexOf("/"), tok.lastIndexOf("\\"));
  const base = slashIdx >= 0 ? tok.slice(slashIdx + 1) : tok;
  const lower = base.toLowerCase();
  for (const ext of [".exe", ".cmd", ".bat"]) {
    if (lower.endsWith(ext) && base.length > ext.length) {
      return base.slice(0, -ext.length);
    }
  }
  return base;
}

function stripPkgVersion(name: string): string {
  const atIdx = name.indexOf("@", 1);
  return atIdx > 0 ? name.slice(0, atIdx) : name;
}

function unwrapPrefixes(rawTokens: string[], dialect: ShellDialect = "posix"): string[] {
  let tokens = rawTokens.slice();
  while (tokens.length > 0 && tokens[tokens.length - 1] === "}") {
    tokens.pop();
  }

  let idx = 0;
  let steps = 0;
  while (idx < tokens.length && steps < 32) {
    steps += 1;
    const n = tokens.length;
    const tok = tokens[idx];
    if (SHELL_CONTROL_KEYWORDS.has(tok) || ENV_ASSIGN_RE.test(tok)) {
      idx += 1;
      continue;
    }
    const base = basenameCmd(tok).toLowerCase();
    if (base === "sudo") {
      idx += 1;
      while (idx < n) {
        const t = tokens[idx];
        if (t === "--") {
          idx += 1;
          break;
        }
        if (SUDO_OPTS_WITH_ARG.has(t)) {
          idx += 2;
          continue;
        }
        if (t.startsWith("-")) {
          idx += 1;
          continue;
        }
        break;
      }
      continue;
    }
    if (base === "doas") {
      idx += 1;
      while (idx < n) {
        const t = tokens[idx];
        if (t === "--") {
          idx += 1;
          break;
        }
        if (DOAS_OPTS_WITH_ARG.has(t)) {
          idx += 2;
          continue;
        }
        if (t.startsWith("-")) {
          idx += 1;
          continue;
        }
        break;
      }
      continue;
    }
    if (base === "env") {
      idx += 1;
      let resumed = false;
      while (idx < n) {
        const t = tokens[idx];
        if (t === "--") {
          idx += 1;
          break;
        }
        if (t === "-S" || t === "--split-string") {
          const splitArg = idx + 1 < n ? tokens[idx + 1] : "";
          tokens = [...tokenizeSegment(splitArg, dialect), ...tokens.slice(idx + 2)];
          idx = 0;
          resumed = true;
          break;
        }
        if (t.startsWith("--split-string=")) {
          const splitArg = t.slice("--split-string=".length);
          tokens = [...tokenizeSegment(splitArg, dialect), ...tokens.slice(idx + 1)];
          idx = 0;
          resumed = true;
          break;
        }
        if (t.startsWith("-S") && t.length > 2) {
          const splitArg = t.slice(2);
          tokens = [...tokenizeSegment(splitArg, dialect), ...tokens.slice(idx + 1)];
          idx = 0;
          resumed = true;
          break;
        }
        if (t === "-u" || t === "--unset" || t === "-C" || t === "--chdir") {
          idx += 2;
          continue;
        }
        if (t.startsWith("-") || ENV_ASSIGN_RE.test(t)) {
          idx += 1;
          continue;
        }
        break;
      }
      if (resumed) continue;
      continue;
    }
    if (base === "exec") {
      idx += 1;
      while (idx < n) {
        const t = tokens[idx];
        if (t === "--") {
          idx += 1;
          break;
        }
        if (t === "-a") {
          idx += 2;
          continue;
        }
        if (t.startsWith("-")) {
          idx += 1;
          continue;
        }
        break;
      }
      continue;
    }
    if (base === "timeout" || base === "gtimeout") {
      idx += 1;
      while (idx < n) {
        const t = tokens[idx];
        if (t === "--") {
          idx += 1;
          break;
        }
        if (t === "-k" || t === "--kill-after" || t === "-s" || t === "--signal") {
          idx += 2;
          continue;
        }
        if (t.startsWith("-")) {
          idx += 1;
          continue;
        }
        break;
      }
      if (idx < n) idx += 1;
      continue;
    }
    if (base === "xargs") {
      idx += 1;
      while (idx < n) {
        const t = tokens[idx];
        if (t === "--") {
          idx += 1;
          break;
        }
        if (XARGS_OPTS_WITH_ARG.has(t)) {
          idx += 2;
          continue;
        }
        if (t.startsWith("-")) {
          idx += 1;
          continue;
        }
        break;
      }
      continue;
    }
    if (base === "command") {
      if (idx + 1 < n && (tokens[idx + 1] === "-v" || tokens[idx + 1] === "-V")) {
        return tokens.slice(idx);
      }
      idx += 1;
      while (idx < n) {
        const t = tokens[idx];
        if (t === "--") {
          idx += 1;
          break;
        }
        if (t.startsWith("-") && t.length > 1) {
          if (t.slice(1).includes("v") || t.slice(1).includes("V")) {
            return tokens.slice(idx - 1);
          }
          idx += 1;
          continue;
        }
        break;
      }
      continue;
    }
    if (base === "nohup" || base === "time") {
      idx += 1;
      continue;
    }
    if (base === "nice") {
      idx += 1;
      if (idx < n && tokens[idx] === "-n") idx += 2;
      else if (idx < n && tokens[idx].startsWith("-")) idx += 1;
      continue;
    }
    break;
  }
  return tokens.slice(idx);
}

function skipRunnerFlags(tokens: string[], startIdx: number): number {
  let idx = startIdx;
  const n = tokens.length;
  while (idx < n) {
    const t = tokens[idx];
    if (t === "--") {
      idx += 1;
      break;
    }
    if (t === "-p" || t === "--package") {
      idx += 2;
      continue;
    }
    if (t.startsWith("-")) {
      idx += 1;
      continue;
    }
    break;
  }
  return idx;
}

function unwrapPkgRunner(tokens: string[]): string[] {
  if (tokens.length === 0) return tokens;
  const base = basenameCmd(tokens[0]).toLowerCase();
  let idx = 1;
  const n = tokens.length;
  if (base === "npx" || base === "pnpx" || base === "bunx") {
    idx = skipRunnerFlags(tokens, idx);
    return tokens.slice(idx);
  }
  if (base === "bun") {
    while (idx < n && tokens[idx].startsWith("-")) idx += 1;
    if (idx < n && (tokens[idx] === "x" || tokens[idx] === "run")) {
      idx = skipRunnerFlags(tokens, idx + 1);
      return tokens.slice(idx);
    }
    return tokens;
  }
  if (base === "pnpm") {
    while (idx < n) {
      const t = tokens[idx];
      if (t === "--filter" || t === "-F" || t === "--dir" || t === "-C") {
        idx += 2;
        continue;
      }
      if (t.startsWith("-")) {
        idx += 1;
        continue;
      }
      break;
    }
    if (idx < n && (tokens[idx] === "dlx" || tokens[idx] === "exec" || tokens[idx] === "run")) {
      idx = skipRunnerFlags(tokens, idx + 1);
    }
    return idx < n ? tokens.slice(idx) : tokens;
  }
  if (base === "yarn") {
    while (idx < n) {
      const t = tokens[idx];
      if (t === "--cwd") {
        idx += 2;
        continue;
      }
      if (t.startsWith("-")) {
        idx += 1;
        continue;
      }
      break;
    }
    if (idx < n && (tokens[idx] === "dlx" || tokens[idx] === "exec" || tokens[idx] === "run")) {
      idx = skipRunnerFlags(tokens, idx + 1);
    }
    return idx < n ? tokens.slice(idx) : tokens;
  }
  if (base === "npm" && idx < n && tokens[idx] === "exec") {
    idx = skipRunnerFlags(tokens, idx + 1);
    return tokens.slice(idx);
  }
  if (base === "bundle" && idx < n && tokens[idx] === "exec") {
    return tokens.slice(idx + 1);
  }
  return tokens;
}

function normalizeRmTarget(target: string): string {
  if (!target) return "";
  return target
    .replace(/\\/g, "/")
    .replace(HOME_PARAM_RE, "$HOME")
    .replace(/\/+/g, "/");
}

function isHomeOrRootTarget(target: string): boolean {
  const norm = normalizeRmTarget(target);
  if (!norm) return false;
  if (HOME_OR_ROOT_TARGETS.has(norm) || DRIVE_ROOT_TARGETS.has(norm.toLowerCase())) {
    return true;
  }
  const envObj = (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env ?? {};
  for (const rawHome of [envObj.HOME, envObj.USERPROFILE]) {
    if (!rawHome) continue;
    const h = String(rawHome).replace(/\\/g, "/").replace(/\/+/g, "/").replace(/\/$/, "");
    if (!h || h === "/") continue;
    const candidates = [h, `${h}/`, `${h}/*`, `${h}/.`, `${h}/..`];
    if (candidates.includes(norm) || candidates.map((c) => c.toLowerCase()).includes(norm.toLowerCase())) {
      return true;
    }
  }
  return false;
}

function checkRmDeny(tokens: string[]): string | null {
  if (tokens.length === 0) return null;
  const cmdLower = basenameCmd(tokens[0]).toLowerCase();
  const isPosixRm = cmdLower === "rm";
  const isPwshRm = POWERSHELL_RM_CMDS.has(cmdLower);
  if (!isPosixRm && !isPwshRm) return null;

  let hasRecursive = false;
  let hasForce = false;
  const targets: string[] = [];
  let afterDoubleDash = false;

  for (const tok of tokens.slice(1)) {
    if (afterDoubleDash) {
      targets.push(tok);
      continue;
    }
    if (tok === "--") {
      afterDoubleDash = true;
      continue;
    }
    const tokLower = tok.toLowerCase();
    if (
      tokLower === "-recurse" ||
      tokLower === "-recurse:$true" ||
      tokLower === "-recurse:true" ||
      (isPwshRm && (tokLower === "-r" || tokLower.startsWith("-rec")))
    ) {
      hasRecursive = true;
      continue;
    }
    if (
      tokLower === "-force" ||
      tokLower === "-fo" ||
      tokLower === "-force:$true" ||
      tokLower === "-force:true" ||
      (isPwshRm && tokLower.startsWith("-for"))
    ) {
      hasForce = true;
      continue;
    }
    if (isPosixRm) {
      if (tok.startsWith("--") && tok.length > 2) {
        if (tok === "--recursive") hasRecursive = true;
        else if (tok === "--force") hasForce = true;
        continue;
      }
      if (tok.startsWith("-") && tok.length > 1) {
        const flags = tok.slice(1);
        if (flags.includes("r") || flags.includes("R")) hasRecursive = true;
        if (flags.includes("f")) hasForce = true;
        continue;
      }
    } else if (tok.startsWith("-") && tok.length > 1) {
      continue;
    }
    targets.push(tok);
  }

  if (hasRecursive && hasForce) {
    for (const t of targets) {
      if (isHomeOrRootTarget(t)) return REASON_RM_ROOT_HOME;
    }
  }
  return null;
}

function parseGitSubcommand(tokens: string[]): [string | null, string[]] {
  if (tokens.length === 0 || basenameCmd(tokens[0]).toLowerCase() !== "git") return [null, []];
  let idx = 1;
  const n = tokens.length;
  while (idx < n) {
    const t = tokens[idx];
    if (t === "--") {
      idx += 1;
      break;
    }
    if (GIT_GLOBAL_OPTS_WITH_ARG.has(t)) {
      idx += 2;
      continue;
    }
    if ((t.startsWith("-C") || t.startsWith("-c")) && t.length > 2) {
      idx += 1;
      continue;
    }
    if (
      t.startsWith("--git-dir=") ||
      t.startsWith("--work-tree=") ||
      t.startsWith("--namespace=") ||
      t.startsWith("--exec-path")
    ) {
      idx += 1;
      continue;
    }
    if (t.startsWith("-")) {
      idx += 1;
      continue;
    }
    return [t, tokens.slice(idx + 1)];
  }
  return [null, []];
}

function refspecTargetsMainOrMaster(ref: string): boolean {
  const clean = ref.startsWith("+") ? ref.slice(1) : ref;
  if (!clean) return false;
  const colonIdx = clean.indexOf(":");
  let dst = colonIdx >= 0 ? clean.slice(colonIdx + 1) : clean;
  if (dst.startsWith("refs/heads/")) dst = dst.slice("refs/heads/".length);
  return dst === "main" || dst === "master";
}

function checkGit(tokens: string[]): [GuardLevel | null, string | null] {
  const [sub, args] = parseGitSubcommand(tokens);
  if (!sub) return [null, null];

  if (sub === "push") {
    // Only exempt explicit previews with unambiguous, value-free options.
    const previewFlags = new Set(["-n", "--dry-run", "-f", "--force", "--force-with-lease", "-d", "--delete"]);
    if (args.some((t) => t === "-n" || t === "--dry-run") &&
        args.every((t) => !t.startsWith("-") || previewFlags.has(t))) return [null, null];
    let hasHardForceFlag = false;
    let hasAnyForceFlag = false;
    let hasDeleteFlag = false;
    const positional: string[] = [];
    let afterDd = false;
    let i = 0;
    while (i < args.length) {
      const tok = args[i];
      if (afterDd) {
        positional.push(tok);
        i += 1;
        continue;
      }
      if (tok === "--") {
        afterDd = true;
        i += 1;
        continue;
      }
      if (GIT_PUSH_OPTS_WITH_ARG.has(tok)) {
        i += 2;
        continue;
      }
      if (
        tok.startsWith("--push-option=") ||
        tok.startsWith("--repo=") ||
        tok.startsWith("--receive-pack=") ||
        tok.startsWith("--exec=")
      ) {
        i += 1;
        continue;
      }
      if (tok === "--delete") {
        hasDeleteFlag = true;
        i += 1;
        continue;
      }
      if (tok === "--force") {
        hasHardForceFlag = true;
        hasAnyForceFlag = true;
        i += 1;
        continue;
      }
      if (tok === "--force-with-lease" || tok.startsWith("--force-with-lease=") || tok === "--force-if-includes") {
        hasAnyForceFlag = true;
        i += 1;
        continue;
      }
      if (tok.startsWith("--")) {
        i += 1;
        continue;
      }
      if (tok.startsWith("-") && tok.length > 1) {
        const shortFlags = tok.slice(1);
        if (shortFlags.includes("f")) {
          hasHardForceFlag = true;
          hasAnyForceFlag = true;
        }
        if (shortFlags.includes("d")) {
          hasDeleteFlag = true;
        }
        i += 1;
        continue;
      }
      positional.push(tok);
      i += 1;
    }

    const refspecs =
      positional.length >= 2
        ? positional.slice(1)
        : positional.length === 1 &&
            ["main", "master", "+main", "+master", ":main", ":master"].includes(positional[0])
          ? positional
          : [];
    const plusRefspecs = [
      ...positional.slice(1).filter((r) => r.startsWith("+")),
      ...(positional.length === 1 && positional[0].startsWith("+") ? [positional[0]] : []),
    ];
    const colonDeleteRefspecs = refspecs.filter((r) => {
      const stripped = r.startsWith("+") ? r.slice(1) : r;
      return stripped.startsWith(":") && stripped.length > 1;
    });

    if (
      (hasDeleteFlag && refspecs.some(refspecTargetsMainOrMaster)) ||
      colonDeleteRefspecs.some(refspecTargetsMainOrMaster)
    ) {
      return ["deny", REASON_DELETE_MAIN];
    }
    if (hasHardForceFlag && refspecs.some(refspecTargetsMainOrMaster)) {
      return ["deny", REASON_FORCE_PUSH_MAIN];
    }
    if (plusRefspecs.some(refspecTargetsMainOrMaster)) {
      return ["deny", REASON_FORCE_PUSH_MAIN];
    }
    if (hasAnyForceFlag || plusRefspecs.length > 0) {
      return ["ask", REASON_FORCE_PUSH_BRANCH];
    }
    return [null, null];
  }

  if (sub === "reset") {
    for (const tok of args) {
      if (tok === "--") break;
      if (tok === "--hard") return ["ask", REASON_GIT_RESET_HARD];
    }
    return [null, null];
  }

  if (sub === "clean") {
    let hasForce = false;
    let hasDryRun = false;
    for (const tok of args) {
      if (tok === "--") break;
      if (tok === "--force") hasForce = true;
      else if (tok === "--dry-run" || tok === "-n") hasDryRun = true;
      else if (tok.startsWith("-") && !tok.startsWith("--") && tok.length > 1) {
        if (tok.slice(1).includes("f")) hasForce = true;
        if (tok.slice(1).includes("n")) hasDryRun = true;
      }
    }
    if (hasForce && !hasDryRun) return ["ask", REASON_GIT_CLEAN];
    return [null, null];
  }

  return [null, null];
}

function stripLeadingCliOpts(argsLower: string[], optsWithArg: Set<string>): string[] {
  let i = 0;
  while (i < argsLower.length) {
    const t = argsLower[i];
    if (t === "--") {
      i += 1;
      break;
    }
    if (optsWithArg.has(t)) {
      i += 2;
      continue;
    }
    if (t.startsWith("-")) {
      i += 1;
      continue;
    }
    break;
  }
  return argsLower.slice(i);
}

function checkDbAndDeployAsk(tokens: string[]): string | null {
  const unwrapped = unwrapPkgRunner(tokens);
  if (unwrapped.length === 0) return null;
  const base = stripPkgVersion(basenameCmd(unwrapped[0])).toLowerCase();
  const restLower = unwrapped.slice(1).map((t) => t.toLowerCase());

  if (base === "wrangler" && unwrapped.length === 3 && unwrapped[1] === "deploy" && unwrapped[2] === "--help") return null;
  if (base === "supabase" && unwrapped.length === 4 &&
      unwrapped[1] === "db" && unwrapped[2] === "push" && unwrapped[3] === "--help") return null;
  if (base === "prisma") {
    const sub = stripLeadingCliOpts(restLower, new Set(["--schema"]));
    if (sub.length >= 2) {
      if (sub[0] === "migrate" && sub[1] === "reset") return REASON_DB_RESET;
      if (sub[0] === "db" && sub[1] === "push" && restLower.includes("--force-reset")) {
        return REASON_DB_RESET;
      }
    }
  }
  if (base === "supabase") {
    const sub = stripLeadingCliOpts(restLower, new Set(["--workdir", "--network-id"]));
    if (sub.length >= 2 && sub[0] === "db") {
      const dbSub = stripLeadingCliOpts(sub.slice(1), new Set(["--workdir", "--db-url"]));
      if (dbSub[0] === "reset") return REASON_DB_RESET;
      if (dbSub[0] === "push" && !restLower.includes("--dry-run") && !restLower.includes("--local")) {
        return REASON_PROD_DEPLOY;
      }
    }
  }
  if (base === "drizzle-kit") {
    const sub = stripLeadingCliOpts(restLower, new Set(["--config"]));
    if (sub[0] === "drop") return REASON_DB_RESET;
  }
  if (base === "rails" || base === "rake") {
    const sub = stripLeadingCliOpts(restLower, new Set(["-e", "--environment", "-f", "--rakefile"]));
    if (sub[0] === "db:drop" || sub[0] === "db:reset" || sub[0] === "db:migrate:reset") {
      return REASON_DB_RESET;
    }
  }
  if (base === "wrangler" && !restLower.includes("--dry-run")) {
    const sub = stripLeadingCliOpts(restLower, new Set(["-c", "--config", "-e", "--env", "--cwd"]));
    if (sub[0] === "deploy" || sub[0] === "publish") return REASON_PROD_DEPLOY;
    if (sub.length >= 2 && sub[0] === "versions" && sub[1] === "deploy") {
      return REASON_PROD_DEPLOY;
    }
    if (sub.length >= 2 && sub[0] === "pages" && (sub[1] === "deploy" || sub[1] === "publish")) {
      return REASON_PROD_DEPLOY;
    }
    if (
      sub.length >= 3 &&
      sub[0] === "d1" &&
      sub[1] === "migrations" &&
      sub[2] === "apply" &&
      restLower.includes("--remote")
    ) {
      return REASON_PROD_DEPLOY;
    }
  }
  if (base === "vercel" && (restLower.includes("--prod") || restLower.includes("--production"))) {
    return REASON_PROD_DEPLOY;
  }
  if (base === "fly" || base === "flyctl") {
    const sub = stripLeadingCliOpts(
      restLower,
      new Set(["-a", "--app", "-c", "--config", "-t", "--access-token", "--context", "-o", "--org", "-r", "--region"])
    );
    if (sub[0] === "deploy") return REASON_PROD_DEPLOY;
  }
  return null;
}

function extractInnerCommand(tokens: string[]): { cmd: string; dialect: ShellDialect | null } | null {
  if (tokens.length === 0) return null;
  const base = basenameCmd(tokens[0]).toLowerCase();
  if (base === "eval") {
    const start = tokens.length > 1 && tokens[1] === "--" ? 2 : 1;
    const joined = tokens.slice(start).join(" ").trim();
    return joined ? { cmd: joined, dialect: null } : null;
  }
  if (base === "pwsh" || base === "powershell") {
    let i = 1;
    while (i < tokens.length) {
      const t = tokens[i];
      const tl = t.toLowerCase();
      if (tl === "--") break;
      if (tl === "-c" || tl === "-command") {
        const joined = tokens.slice(i + 1).join(" ").trim();
        return joined ? { cmd: joined, dialect: "powershell" } : null;
      }
      if (PWSH_OPTS_WITH_ARG.has(tl)) {
        i += 2;
        continue;
      }
      if (tl.startsWith("-")) {
        i += 1;
        continue;
      }
      break;
    }
    return null;
  }
  if (!["sh", "bash", "zsh", "dash", "ksh"].includes(base)) return null;
  let i = 1;
  while (i < tokens.length) {
    const t = tokens[i];
    if (t === "--") break;
    if (POSIX_SHELL_OPTS_WITH_ARG.has(t)) {
      i += 2;
      continue;
    }
    if (t === "-c" && i + 1 < tokens.length) {
      return { cmd: tokens[i + 1], dialect: "posix" };
    }
    if (
      t.startsWith("-") &&
      !t.startsWith("--") &&
      !t.startsWith("-o") &&
      !t.startsWith("-O") &&
      t.slice(1).includes("c") &&
      i + 1 < tokens.length
    ) {
      return { cmd: tokens[i + 1], dialect: "posix" };
    }
    if (t.startsWith("-") || t.startsWith("+")) {
      i += 1;
      continue;
    }
    break;
  }
  return null;
}

function segmentInvokesDbCli(tokens: string[]): boolean {
  if (tokens.length === 0) return false;
  const cmdBase = stripPkgVersion(basenameCmd(tokens[0])).toLowerCase();
  const pkgTokens = unwrapPkgRunner(tokens);
  const pkgBase = pkgTokens.length > 0 ? stripPkgVersion(basenameCmd(pkgTokens[0])).toLowerCase() : "";
  if (DB_SQL_CLI_CMDS.has(cmdBase) || DB_SQL_CLI_CMDS.has(pkgBase)) return true;
  if (["docker", "podman", "kubectl", "docker-compose"].includes(cmdBase)) {
    const restBases = tokens.slice(1).map((t) => stripPkgVersion(basenameCmd(t)).toLowerCase());
    if (restBases.includes("exec") && restBases.some((b) => DB_SQL_CLI_CMDS.has(b))) {
      return true;
    }
  }
  return false;
}

function evaluateCommand(
  cmd: string,
  depth = 0,
  dialect: ShellDialect = "posix"
): { level: GuardLevel; reason: string } {
  if (!cmd || !cmd.trim() || depth > 5) return { level: "allow", reason: "" };

  let askReason = "";
  const parsedSegments: Array<[string, string[], boolean]> = [];
  for (const pipeline of splitPipelines(cmd, dialect)) {
    const parsed = pipeline.map((seg) => ({
      seg, tokens: unwrapPrefixes(tokenizeSegment(seg, dialect), dialect),
    }));
    const feedsDb = parsed.some(({ tokens }) => segmentInvokesDbCli(tokens));
    for (const { seg, tokens } of parsed) parsedSegments.push([seg, tokens, feedsDb]);
  }

  for (const [seg, tokens, hasDbCliSegment] of parsedSegments) {
    if (tokens.length === 0) continue;

    const inner = extractInnerCommand(tokens);
    if (inner) {
      const innerRes = evaluateCommand(inner.cmd, depth + 1, inner.dialect ?? dialect);
      if (innerRes.level === "deny") return innerRes;
      if (innerRes.level === "ask" && !askReason) askReason = innerRes.reason;
    }

    const rmReason = checkRmDeny(tokens);
    if (rmReason) return { level: "deny", reason: rmReason };

    const [gitLevel, gitReason] = checkGit(tokens);
    if (gitLevel === "deny" && gitReason) return { level: "deny", reason: gitReason };
    if (gitLevel === "ask" && gitReason && !askReason) askReason = gitReason;

    if (!askReason) {
      const dbDeployReason = checkDbAndDeployAsk(tokens);
      if (dbDeployReason) askReason = dbDeployReason;
    }

    if (!askReason) {
      const cmdBase = basenameCmd(tokens[0]).toLowerCase();
      const skipSqlRe =
        SQL_SAFE_NON_EXEC_CMDS.has(cmdBase) ||
        ((cmdBase === "echo" || cmdBase === "printf" || cmdBase === "write-output" || cmdBase === "write-host") &&
          !hasDbCliSegment);
      if (!skipSqlRe) {
        if (SQL_DROP_RE.test(seg)) askReason = REASON_SQL_DROP;
        else if (SQL_TRUNCATE_RE.test(seg) || (hasDbCliSegment && cmdBase !== "truncate" && SQL_PG_TRUNCATE_RE.test(seg))) {
          askReason = REASON_SQL_TRUNCATE;
        }
      }
    }
  }

  if (askReason) return { level: "ask", reason: askReason };
  return { level: "allow", reason: "" };
}

export default function yadlGuard(pi: PiExtensionAPI): void {
  pi.on("tool_call", async (event, ctx) => {
    const tool = String(event?.toolName ?? event?.tool ?? "").toLowerCase();
    if (tool !== "bash" && tool !== "powershell") return undefined;

    const cmd = coerceCommand(event?.input?.command ?? event?.input?.cmd);
    if (!cmd) return undefined;

    const dialect: ShellDialect = tool === "powershell" ? "powershell" : "posix";
    const { level, reason } = evaluateCommand(cmd, 0, dialect);
    if (level === "deny") {
      ctx?.ui?.notify?.(reason, "error");
      return { block: true, reason };
    }

    if (level === "ask") {
      if (!ctx?.hasUI || !ctx?.ui?.confirm) {
        return {
          block: true,
          reason: `${reason} Blocked automatically because Pi is running without an interactive TUI.`,
        };
      }
      const approved = await ctx.ui.confirm("YADL Safety Gate", `${reason}\n\nAllow: ${cmd}`);
      if (!approved) {
        return { block: true, reason: `${reason} Declined by user.` };
      }
      return undefined;
    }

    return undefined;
  });
}
