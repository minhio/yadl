#!/usr/bin/env sh
# Universal 4-harness PreToolUse / beforeShellExecution safety guard
# (Google Antigravity, Claude Code, OpenAI Codex, Cursor).
# Auto-detects the calling harness's stdin JSON schema (or --harness <agy|claude|codex|cursor>)
# and replies in its exact stdout decision contract.

set -eu

HARNESS_ARG=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --harness)
      if [ "$#" -ge 2 ]; then
        HARNESS_ARG="$2"
        shift 2
      else
        shift
      fi
      ;;
    --harness=*)
      HARNESS_ARG="${1#--harness=}"
      shift
      ;;
    *)
      shift
      ;;
  esac
done

PAYLOAD="$(cat || true)"

if [ -z "$PAYLOAD" ]; then
  exit 0
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "[yadl] Warning: python3 not found in PATH; destructive-command guard skipped." >&2
  exit 0
fi

printf '%s' "$PAYLOAD" | python3 -c '
import json, os, re, shlex, sys

REASON_RM_ROOT_HOME = "Blocked catastrophic recursive delete targeting root or home directory."
REASON_FORCE_PUSH_MAIN = "Blocked force-push to main/master branch."
REASON_GIT_RESET_HARD = "Destructive git reset --hard discards uncommitted work; confirm explicitly."
REASON_GIT_CLEAN = "Destructive git clean deletes untracked files; confirm explicitly."
REASON_FORCE_PUSH_BRANCH = "Force-pushing rewrites remote history; confirm explicitly."
REASON_SQL_DROP = "Destructive SQL DROP statement detected; confirm explicitly."
REASON_SQL_TRUNCATE = "Destructive SQL TRUNCATE TABLE statement detected; confirm explicitly."
REASON_DB_RESET = "Destructive database reset/drop CLI command detected; confirm explicitly."
REASON_PROD_DEPLOY = "Direct production deployment/migration CLI detected outside CI; confirm explicitly."
REASON_VERIFIER_READONLY = "Verifier agent is strictly read-only and cannot modify files or run mutating commands."

ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=.*$")
HOME_PARAM_RE = re.compile(r"^\$\{HOME(?:[:?=-][^}]*)?\}")
SQL_DROP_RE = re.compile(r"\bDROP\s+(?:DATABASE|SCHEMA|TABLE)\b", re.IGNORECASE)
SQL_TRUNCATE_RE = re.compile(r"\bTRUNCATE\s+TABLE\b", re.IGNORECASE)

HOME_OR_ROOT_TARGETS = {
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
}

GIT_GLOBAL_OPTS_WITH_ARG = {
    "-C",
    "-c",
    "--git-dir",
    "--work-tree",
    "--namespace",
    "--super-prefix",
    "--config-env",
}

GIT_PUSH_OPTS_WITH_ARG = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
SUDO_OPTS_WITH_ARG = {"-u", "-g", "-C", "-D", "-R", "-T", "-h", "-p", "-r", "-t"}
DOAS_OPTS_WITH_ARG = {"-u", "-C", "-a"}
XARGS_OPTS_WITH_ARG = {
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
}

SHELL_CONTROL_KEYWORDS = {"!", "{", "}", "then", "do", "else", "elif", "if", "while", "until"}

SQL_SAFE_NON_EXEC_CMDS = {"grep", "egrep", "fgrep", "rg", "ag", "ack", "git"}
DB_SQL_CLI_CMDS = {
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
}

VERIFIER_SAFE_GIT_SUBCOMMANDS = {
    "diff",
    "status",
    "log",
    "show",
    "rev-parse",
    "merge-base",
    "ls-files",
    "grep",
    "blame",
    "branch",
}

VERIFIER_SAFE_COMMANDS = {
    "rg",
    "grep",
    "egrep",
    "fgrep",
    "find",
    "ls",
    "cat",
    "head",
    "tail",
    "wc",
    "pwd",
    "stat",
    "file",
    "diff",
    "jq",
    "true",
}


def as_dict(val):
    return val if isinstance(val, dict) else {}


def coerce_command(val):
    if isinstance(val, str):
        return val
    if isinstance(val, list):
        parts = []
        for item in val:
            if isinstance(item, (str, int, float)):
                parts.append(shlex.quote(str(item)))
            else:
                return ""
        return " ".join(parts)
    return ""


def is_group_brace(cmd, idx):
    prev_ok = idx == 0 or cmd[idx - 1] in " \t\n\r;&|()"
    next_ok = idx + 1 == len(cmd) or cmd[idx + 1] in " \t\n\r;&|()"
    return prev_ok and next_ok


def scan_dollar_paren(cmd, inner_start):
    depth = 1
    j = inner_start
    n = len(cmd)
    sub_single = False
    sub_double = False
    sub_escaped = False

    while j < n and depth > 0:
        c = cmd[j]
        if sub_escaped:
            sub_escaped = False
            j += 1
            continue
        if c == "\\" and not sub_single:
            sub_escaped = True
            j += 1
            continue
        if c == "\x27" and not sub_double:
            sub_single = not sub_single
            j += 1
            continue
        if c == "\"" and not sub_single:
            sub_double = not sub_double
            j += 1
            continue
        if not sub_single and not sub_double:
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return cmd[inner_start:j], j + 1
        j += 1
    return cmd[inner_start:j], j


def scan_backtick(cmd, inner_start, in_double):
    j = inner_start
    n = len(cmd)
    chars = []
    while j < n:
        c = cmd[j]
        if c == "\\" and j + 1 < n:
            nxt = cmd[j + 1]
            if nxt in ("`", "\\", "$") or (in_double and nxt == "\""):
                chars.append(nxt)
                j += 2
                continue
        if c == "`":
            return "".join(chars), j + 1
        chars.append(c)
        j += 1
    return "".join(chars), j


def split_segments(cmd):
    segments = []
    buf = []
    in_single = False
    in_double = False
    escaped = False
    i = 0
    n = len(cmd)

    while i < n:
        ch = cmd[i]
        if escaped:
            buf.append(ch)
            escaped = False
            i += 1
            continue

        if ch == "\\" and not in_single:
            escaped = True
            buf.append(ch)
            i += 1
            continue

        if ch == "\x27" and not in_double:
            in_single = not in_single
            buf.append(ch)
            i += 1
            continue

        if ch == "\"" and not in_single:
            in_double = not in_double
            buf.append(ch)
            i += 1
            continue

        if not in_single:
            if ch == "$" and i + 1 < n and cmd[i + 1] == "(":
                inner, next_i = scan_dollar_paren(cmd, i + 2)
                inner_stripped = inner.strip()
                if inner_stripped:
                    segments.extend(split_segments(inner_stripped))
                buf.append("__SUBST__")
                i = next_i
                continue
            if ch == "`":
                inner, next_i = scan_backtick(cmd, i + 1, in_double)
                inner_stripped = inner.strip()
                if inner_stripped:
                    segments.extend(split_segments(inner_stripped))
                buf.append("__SUBST__")
                i = next_i
                continue

        if not in_single and not in_double:
            if ch in (";", "\n", "\r", "(", ")") or (ch in ("{", "}") and is_group_brace(cmd, i)):
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf = []
                i += 1
                continue
            if ch in ("&", "|"):
                if i + 1 < n and cmd[i + 1] == ch:
                    i += 2
                else:
                    i += 1
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf = []
                continue

        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        segments.append(tail)
    return segments


def tokenize_segment(seg):
    tokens = []
    cur = []
    has_token = False
    in_single = False
    in_double = False
    escaped = False

    for ch in seg:
        if escaped:
            cur.append(ch)
            has_token = True
            escaped = False
            continue
        if ch == "\\" and not in_single:
            escaped = True
            has_token = True
            continue
        if ch == "\x27" and not in_double:
            in_single = not in_single
            has_token = True
            continue
        if ch == "\"" and not in_single:
            in_double = not in_double
            has_token = True
            continue
        if not in_single and not in_double and ch in (" ", "\t"):
            if has_token:
                tokens.append("".join(cur))
                cur = []
                has_token = False
            continue
        cur.append(ch)
        has_token = True

    if has_token:
        tokens.append("".join(cur))
    return tokens


def basename_cmd(tok):
    return tok.rsplit("/", 1)[-1]


def strip_pkg_version(name):
    at_idx = name.find("@", 1)
    return name[:at_idx] if at_idx > 0 else name


def unwrap_prefixes(raw_tokens):
    tokens = list(raw_tokens)
    while tokens and tokens[-1] == "}":
        tokens.pop()

    idx = 0
    steps = 0
    while idx < len(tokens) and steps < 32:
        steps += 1
        n = len(tokens)
        tok = tokens[idx]
        if tok in SHELL_CONTROL_KEYWORDS or ENV_ASSIGN_RE.match(tok):
            idx += 1
            continue
        base = basename_cmd(tok)
        if base == "sudo":
            idx += 1
            while idx < n:
                t = tokens[idx]
                if t == "--":
                    idx += 1
                    break
                if t in SUDO_OPTS_WITH_ARG:
                    idx += 2
                    continue
                if t.startswith("-"):
                    idx += 1
                    continue
                break
            continue
        if base == "doas":
            idx += 1
            while idx < n:
                t = tokens[idx]
                if t == "--":
                    idx += 1
                    break
                if t in DOAS_OPTS_WITH_ARG:
                    idx += 2
                    continue
                if t.startswith("-"):
                    idx += 1
                    continue
                break
            continue
        if base == "env":
            idx += 1
            resumed = False
            while idx < n:
                t = tokens[idx]
                if t == "--":
                    idx += 1
                    break
                if t in ("-S", "--split-string"):
                    split_arg = tokens[idx + 1] if idx + 1 < n else ""
                    tokens = tokenize_segment(split_arg) + tokens[idx + 2 :]
                    idx = 0
                    resumed = True
                    break
                if t.startswith("--split-string="):
                    split_arg = t[len("--split-string=") :]
                    tokens = tokenize_segment(split_arg) + tokens[idx + 1 :]
                    idx = 0
                    resumed = True
                    break
                if t.startswith("-S") and len(t) > 2:
                    split_arg = t[2:]
                    tokens = tokenize_segment(split_arg) + tokens[idx + 1 :]
                    idx = 0
                    resumed = True
                    break
                if t in ("-u", "--unset", "-C", "--chdir"):
                    idx += 2
                    continue
                if t.startswith("-") or ENV_ASSIGN_RE.match(t):
                    idx += 1
                    continue
                break
            if resumed:
                continue
            continue
        if base == "exec":
            idx += 1
            while idx < n:
                t = tokens[idx]
                if t == "--":
                    idx += 1
                    break
                if t == "-a":
                    idx += 2
                    continue
                if t.startswith("-"):
                    idx += 1
                    continue
                break
            continue
        if base in ("timeout", "gtimeout"):
            idx += 1
            while idx < n:
                t = tokens[idx]
                if t == "--":
                    idx += 1
                    break
                if t in ("-k", "--kill-after", "-s", "--signal"):
                    idx += 2
                    continue
                if t.startswith("-"):
                    idx += 1
                    continue
                break
            if idx < n:
                idx += 1
            continue
        if base == "xargs":
            idx += 1
            while idx < n:
                t = tokens[idx]
                if t == "--":
                    idx += 1
                    break
                if t in XARGS_OPTS_WITH_ARG:
                    idx += 2
                    continue
                if t.startswith("-"):
                    idx += 1
                    continue
                break
            continue
        if base == "command":
            if idx + 1 < n and tokens[idx + 1] in ("-v", "-V"):
                return tokens[idx:]
            idx += 1
            while idx < n and tokens[idx] == "-p":
                idx += 1
            continue
        if base in ("nohup", "time"):
            idx += 1
            continue
        if base == "nice":
            idx += 1
            if idx < n and tokens[idx] == "-n":
                idx += 2
            elif idx < n and tokens[idx].startswith("-"):
                idx += 1
            continue
        break
    return tokens[idx:]


def skip_runner_flags(tokens, idx, opts_with_arg=("-p", "--package")):
    n = len(tokens)
    while idx < n:
        t = tokens[idx]
        if t == "--":
            idx += 1
            break
        if t in opts_with_arg:
            idx += 2
            continue
        if t.startswith("-"):
            idx += 1
            continue
        break
    return idx


def unwrap_pkg_runner(tokens):
    if not tokens:
        return tokens
    base = basename_cmd(tokens[0])
    idx = 1
    n = len(tokens)
    if base in ("npx", "pnpx", "bunx"):
        idx = skip_runner_flags(tokens, idx)
        return tokens[idx:]
    if base == "bun":
        while idx < n and tokens[idx].startswith("-"):
            idx += 1
        if idx < n and tokens[idx] in ("x", "run"):
            idx = skip_runner_flags(tokens, idx + 1)
            return tokens[idx:]
        return tokens
    if base == "pnpm":
        while idx < n:
            t = tokens[idx]
            if t in ("--filter", "-F", "--dir", "-C"):
                idx += 2
                continue
            if t.startswith("-"):
                idx += 1
                continue
            break
        if idx < n and tokens[idx] in ("dlx", "exec", "run"):
            idx = skip_runner_flags(tokens, idx + 1)
        return tokens[idx:] if idx < n else tokens
    if base == "yarn":
        while idx < n:
            t = tokens[idx]
            if t == "--cwd":
                idx += 2
                continue
            if t.startswith("-"):
                idx += 1
                continue
            break
        if idx < n and tokens[idx] in ("dlx", "exec", "run"):
            idx = skip_runner_flags(tokens, idx + 1)
        return tokens[idx:] if idx < n else tokens
    if base == "npm" and idx < n and tokens[idx] == "exec":
        idx = skip_runner_flags(tokens, idx + 1)
        return tokens[idx:]
    if base == "bundle" and idx < n and tokens[idx] == "exec":
        return tokens[idx + 1 :]
    return tokens


def normalize_rm_target(target):
    if not target:
        return ""
    norm = HOME_PARAM_RE.sub("$HOME", target)
    norm = re.sub(r"/+", "/", norm)
    return norm


def check_rm_deny(tokens):
    if not tokens or basename_cmd(tokens[0]) != "rm":
        return None
    has_recursive = False
    has_force = False
    targets = []
    after_double_dash = False

    for tok in tokens[1:]:
        if after_double_dash:
            targets.append(tok)
            continue
        if tok == "--":
            after_double_dash = True
            continue
        if tok.startswith("--") and len(tok) > 2:
            if tok == "--recursive":
                has_recursive = True
            elif tok == "--force":
                has_force = True
            continue
        if tok.startswith("-") and len(tok) > 1:
            flags = tok[1:]
            if "r" in flags or "R" in flags:
                has_recursive = True
            if "f" in flags:
                has_force = True
            continue
        targets.append(tok)

    if has_recursive and has_force:
        for t in targets:
            norm = normalize_rm_target(t)
            if norm in HOME_OR_ROOT_TARGETS:
                return REASON_RM_ROOT_HOME
    return None


def parse_git_subcommand(tokens):
    if not tokens or basename_cmd(tokens[0]) != "git":
        return None, []
    idx = 1
    n = len(tokens)
    while idx < n:
        t = tokens[idx]
        if t == "--":
            idx += 1
            break
        if t in GIT_GLOBAL_OPTS_WITH_ARG:
            idx += 2
            continue
        if t.startswith("-C") and len(t) > 2:
            idx += 1
            continue
        if t.startswith("-c") and len(t) > 2:
            idx += 1
            continue
        if t.startswith("--git-dir=") or t.startswith("--work-tree=") or t.startswith("--namespace=") or t.startswith("--exec-path"):
            idx += 1
            continue
        if t.startswith("-"):
            idx += 1
            continue
        return t, tokens[idx + 1 :]
    return None, []


def refspec_targets_main_or_master(ref):
    clean = ref[1:] if ref.startswith("+") else ref
    if not clean:
        return False
    dst = clean.split(":", 1)[1] if ":" in clean else clean
    if dst.startswith("refs/heads/"):
        dst = dst[len("refs/heads/") :]
    return dst in ("main", "master")


def check_git(tokens):
    sub, args = parse_git_subcommand(tokens)
    if not sub:
        return None, None

    if sub == "push":
        has_hard_force_flag = False
        has_any_force_flag = False
        positional = []
        after_dd = False
        i = 0
        while i < len(args):
            tok = args[i]
            if after_dd:
                positional.append(tok)
                i += 1
                continue
            if tok == "--":
                after_dd = True
                i += 1
                continue
            if tok in GIT_PUSH_OPTS_WITH_ARG:
                i += 2
                continue
            if any(tok.startswith(opt + "=") for opt in GIT_PUSH_OPTS_WITH_ARG if opt.startswith("--")):
                i += 1
                continue
            if tok == "--force":
                has_hard_force_flag = True
                has_any_force_flag = True
                i += 1
                continue
            if tok == "--force-with-lease" or tok.startswith("--force-with-lease=") or tok == "--force-if-includes":
                has_any_force_flag = True
                i += 1
                continue
            if tok.startswith("--"):
                i += 1
                continue
            if tok.startswith("-") and len(tok) > 1:
                if "f" in tok[1:]:
                    has_hard_force_flag = True
                    has_any_force_flag = True
                i += 1
                continue
            positional.append(tok)
            i += 1

        refspecs = positional[1:] if len(positional) >= 2 else (positional if len(positional) == 1 and positional[0] in ("main", "master", "+main", "+master") else [])
        plus_refspecs = [r for r in positional[1:] if r.startswith("+")] + (
            [positional[0]] if len(positional) == 1 and positional[0].startswith("+") else []
        )

        if has_hard_force_flag and any(refspec_targets_main_or_master(r) for r in refspecs):
            return "deny", REASON_FORCE_PUSH_MAIN
        if any(refspec_targets_main_or_master(r) for r in plus_refspecs):
            return "deny", REASON_FORCE_PUSH_MAIN
        if has_any_force_flag or bool(plus_refspecs):
            return "ask", REASON_FORCE_PUSH_BRANCH
        return None, None

    if sub == "reset":
        for tok in args:
            if tok == "--":
                break
            if tok == "--hard":
                return "ask", REASON_GIT_RESET_HARD
        return None, None

    if sub == "clean":
        has_force = False
        has_dry_run = False
        for tok in args:
            if tok == "--":
                break
            if tok == "--force":
                has_force = True
            elif tok in ("--dry-run", "-n"):
                has_dry_run = True
            elif tok.startswith("-") and not tok.startswith("--") and len(tok) > 1:
                if "f" in tok[1:]:
                    has_force = True
                if "n" in tok[1:]:
                    has_dry_run = True
        if has_force and not has_dry_run:
            return "ask", REASON_GIT_CLEAN
        return None, None

    return None, None


def check_db_and_deploy_ask(tokens):
    unwrapped = unwrap_pkg_runner(tokens)
    if not unwrapped:
        return None
    base = strip_pkg_version(basename_cmd(unwrapped[0])).lower()
    rest_lower = [t.lower() for t in unwrapped[1:]]

    if base == "prisma" and len(rest_lower) >= 2:
        if rest_lower[0] == "migrate" and rest_lower[1] == "reset":
            return REASON_DB_RESET
        if rest_lower[0] == "db" and rest_lower[1] == "push" and "--force-reset" in rest_lower:
            return REASON_DB_RESET
    if base == "supabase" and len(rest_lower) >= 2 and rest_lower[0] == "db":
        if rest_lower[1] == "reset":
            return REASON_DB_RESET
        if rest_lower[1] == "push" and "--dry-run" not in rest_lower and "--local" not in rest_lower:
            return REASON_PROD_DEPLOY
    if base == "drizzle-kit" and rest_lower and rest_lower[0] == "drop":
        return REASON_DB_RESET
    if base == "rails" and rest_lower and rest_lower[0] in ("db:drop", "db:reset"):
        return REASON_DB_RESET
    if base == "wrangler" and "--dry-run" not in rest_lower:
        if rest_lower and rest_lower[0] in ("deploy", "publish"):
            return REASON_PROD_DEPLOY
        if len(rest_lower) >= 2 and rest_lower[0] == "versions" and rest_lower[1] == "deploy":
            return REASON_PROD_DEPLOY
    if base == "vercel" and ("--prod" in rest_lower or "--production" in rest_lower):
        return REASON_PROD_DEPLOY
    if base in ("fly", "flyctl") and rest_lower and rest_lower[0] == "deploy":
        return REASON_PROD_DEPLOY
    return None


def extract_inner_command(tokens):
    if not tokens:
        return None
    base = basename_cmd(tokens[0])
    if base == "eval":
        start = 2 if len(tokens) > 1 and tokens[1] == "--" else 1
        joined = " ".join(tokens[start:]).strip()
        return joined or None
    if base not in ("sh", "bash", "zsh", "dash", "ksh"):
        return None
    i = 1
    while i < len(tokens):
        t = tokens[i]
        if t == "-c" and i + 1 < len(tokens):
            return tokens[i + 1]
        if t.startswith("-") and not t.startswith("--") and "c" in t[1:] and i + 1 < len(tokens):
            return tokens[i + 1]
        if t.startswith("-"):
            i += 1
            continue
        break
    return None


def evaluate_command(cmd, depth=0):
    if not cmd or not cmd.strip() or depth > 5:
        return "allow", ""

    ask_reason = ""
    segments = split_segments(cmd)
    parsed_segments = []
    has_db_cli_segment = False

    for seg in segments:
        tokens = unwrap_prefixes(tokenize_segment(seg))
        parsed_segments.append((seg, tokens))
        if tokens:
            cmd_base = strip_pkg_version(basename_cmd(tokens[0])).lower()
            pkg_tokens = unwrap_pkg_runner(tokens)
            pkg_base = strip_pkg_version(basename_cmd(pkg_tokens[0])).lower() if pkg_tokens else ""
            if cmd_base in DB_SQL_CLI_CMDS or pkg_base in DB_SQL_CLI_CMDS:
                has_db_cli_segment = True

    for seg, tokens in parsed_segments:
        if not tokens:
            continue

        inner = extract_inner_command(tokens)
        if inner:
            inner_level, inner_reason = evaluate_command(inner, depth + 1)
            if inner_level == "deny":
                return "deny", inner_reason
            if inner_level == "ask" and not ask_reason:
                ask_reason = inner_reason

        rm_reason = check_rm_deny(tokens)
        if rm_reason:
            return "deny", rm_reason

        git_level, git_reason = check_git(tokens)
        if git_level == "deny":
            return "deny", git_reason
        if git_level == "ask" and not ask_reason:
            ask_reason = git_reason

        if not ask_reason:
            db_deploy_reason = check_db_and_deploy_ask(tokens)
            if db_deploy_reason:
                ask_reason = db_deploy_reason

        if not ask_reason:
            cmd_base = basename_cmd(tokens[0]).lower()
            skip_sql_re = cmd_base in SQL_SAFE_NON_EXEC_CMDS or (
                cmd_base in ("echo", "printf") and not has_db_cli_segment
            )
            if not skip_sql_re:
                if SQL_DROP_RE.search(seg):
                    ask_reason = REASON_SQL_DROP
                elif SQL_TRUNCATE_RE.search(seg):
                    ask_reason = REASON_SQL_TRUNCATE

    if ask_reason:
        return "ask", ask_reason
    return "allow", ""


def has_unquoted_redirection(cmd):
    in_single = False
    in_double = False
    escaped = False
    for ch in cmd:
        if escaped:
            escaped = False
            continue
        if ch == "\\" and not in_single:
            escaped = True
            continue
        if ch == "\x27" and not in_double:
            in_single = not in_single
            continue
        if ch == "\"" and not in_single:
            in_double = not in_double
            continue
        if not in_single and not in_double and ch == ">":
            return True
    return False


def is_verifier_readonly_bash(cmd):
    if not cmd or not cmd.strip():
        return True
    if has_unquoted_redirection(cmd):
        return False
    segments = split_segments(cmd)
    if not segments:
        return True
    for seg in segments:
        if has_unquoted_redirection(seg):
            return False
        tokens = unwrap_prefixes(tokenize_segment(seg))
        if not tokens:
            continue
        base = basename_cmd(tokens[0])
        if base == "git":
            sub, args = parse_git_subcommand(tokens)
            if sub not in VERIFIER_SAFE_GIT_SUBCOMMANDS:
                return False
            if sub == "branch":
                for tok in args:
                    if tok in ("-d", "-D", "-m", "-M", "-c", "-C", "--delete", "--move", "--copy"):
                        return False
            if any(tok.startswith("--output") for tok in args):
                return False
            continue
        if base == "find":
            if any(t in ("-delete", "-exec", "-execdir", "-ok", "-okdir", "-fls", "-fprint", "-fprint0", "-fprintf") for t in tokens[1:]):
                return False
            continue
        if base in VERIFIER_SAFE_COMMANDS:
            continue
        return False
    return True


raw = sys.stdin.read() or "{}"
try:
    data = json.loads(raw)
except Exception:
    sys.exit(0)

if not isinstance(data, dict):
    sys.exit(0)

forced_harness = ((sys.argv[1] if len(sys.argv) > 1 else "") or os.environ.get("YADL_HARNESS") or "").strip().lower()
hook_event = str(data.get("hook_event_name") or data.get("hookEventName") or "")

if forced_harness in ("agy", "claude", "codex", "cursor"):
    harness = forced_harness
elif "toolCall" in data or "hookEventName" in data:
    harness = "agy"
elif hook_event in ("beforeShellExecution", "preToolUse") or (
    "command" in data and not hook_event and "tool_input" not in data
):
    harness = "cursor"
elif "turn_id" in data or "model" in data or (
    not (os.environ.get("CLAUDE_CODE") or os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_PLUGIN_ROOT"))
    and any(k.startswith("CODEX_") for k in os.environ)
):
    harness = "codex"
else:
    harness = "claude"


def respond(level, reason=""):
    if harness == "agy":
        if level == "deny":
            print(json.dumps({"decision": "deny", "reason": reason}))
        elif level == "ask":
            print(json.dumps({"decision": "force_ask", "reason": reason}))
        # On allow, output nothing (normal permission flow; avoids auto-approving via explicit "allow")
    elif harness == "cursor":
        if level == "deny":
            print(json.dumps({"permission": "deny", "user_message": reason, "agent_message": reason}))
        elif level == "ask":
            print(json.dumps({"permission": "ask", "user_message": reason, "agent_message": reason}))
        else:
            print("{}")
    elif harness == "codex":
        # Codex output_parser.rs only supports permissionDecision: "deny" (not "ask").
        # Map "ask" -> "deny" with an explicit instruction to ask the user first.
        if level == "deny":
            print(json.dumps({
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason or "Blocked by YADL destructive-command guard."
                }
            }))
        elif level == "ask":
            ask_msg = f"{reason} Ask the user for explicit confirmation before running this command.".strip()
            print(json.dumps({
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": ask_msg
                }
            }))
    else:
        if level == "deny":
            print(json.dumps({
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason
                }
            }))
        elif level == "ask":
            print(json.dumps({
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "ask",
                    "permissionDecisionReason": reason
                }
            }))


# Enforce read-only sandbox when firing inside the verifier subagent (Claude Code / Codex)
agent_type = str(data.get("agent_type") or "").strip()
tool_name = str(data.get("tool_name") or "").strip()
if harness in ("claude", "codex") and (agent_type == "verifier" or agent_type.endswith(":verifier")):
    if tool_name and tool_name not in ("Bash", "Read", "Grep", "Glob", "LS"):
        respond("deny", REASON_VERIFIER_READONLY)
        sys.exit(0)

if harness == "agy":
    tc = as_dict(data.get("toolCall"))
    args_obj = as_dict(tc.get("args"))
    cmd = coerce_command(args_obj.get("CommandLine")) or coerce_command(args_obj.get("command"))
elif harness == "cursor":
    ti = as_dict(data.get("tool_input"))
    cmd = coerce_command(data.get("command")) or coerce_command(ti.get("command"))
else:
    if tool_name and tool_name not in ("Bash", "Shell", "run_command"):
        respond("allow")
        sys.exit(0)
    ti = as_dict(data.get("tool_input"))
    cmd = coerce_command(ti.get("command")) or coerce_command(ti.get("cmd")) or coerce_command(data.get("command"))

if harness in ("claude", "codex") and (agent_type == "verifier" or agent_type.endswith(":verifier")):
    if not is_verifier_readonly_bash(cmd):
        respond("deny", REASON_VERIFIER_READONLY)
        sys.exit(0)

if not cmd:
    respond("allow")
    sys.exit(0)

level, reason = evaluate_command(cmd)
respond(level, reason)
' "$HARNESS_ARG"
