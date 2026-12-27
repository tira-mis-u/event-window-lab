"""A small, forgiving PowerShell-subset interpreter that operates on the EVTX lab dataset.

Supported: pipelines, variables, comparison/Where-Object script blocks, Get-WinEvent (Path / LogName /
FilterHashtable / FilterXPath / MaxEvents / Oldest), Get-ChildItem, Select-Object, Where-Object,
Sort-Object, Group-Object, Measure-Object, Format-Table, Format-List, ConvertTo-Json, Select-String,
Export-Csv, Get-Help, Get-Command, Get-Date, Write-Output/Host, Clear-Host, Out-Null.
"""
import csv
import io
import json
import os
import re
import datetime

# ------------------------------------------------------------------ tokenizer

OPS = ["-eq", "-ne", "-gt", "-ge", "-lt", "-le", "-like", "-notlike", "-match", "-notmatch",
       "-contains", "-notcontains", "-in", "-notin", "-is", "-isnot", "-and", "-or", "-not"]


def split_top_level(text, seps=("|", ";")):
    out, buf, depth, quote = [], "", 0, None
    for ch in text:
        if quote:
            buf += ch
            if ch == quote:
                quote = None
            continue
        if ch in ("'", '"'):
            quote = ch
            buf += ch
            continue
        if ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth -= 1
        if ch in seps and depth == 0:
            out.append(buf)
            buf = ""
            continue
        buf += ch
    if buf.strip():
        out.append(buf)
    return out


def split_args(text):
    """Split a command line into tokens, keeping {scriptblocks} and @{hashtables} together."""
    tokens, i, n = [], 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch in "'\"":
            q, j = ch, i + 1
            buf = ""
            while j < n:
                if text[j] == "`" and j + 1 < n and q == '"':
                    buf += text[j + 1]
                    j += 2
                    continue
                if text[j] == q:
                    break
                buf += text[j]
                j += 1
            tokens.append(("str", buf))
            i = j + 1
            continue
        if ch == "{" or (ch == "@" and i + 1 < n and text[i + 1] in "{("):
            start = i + (1 if ch == "@" else 0)
            open_ch = text[start]
            close_ch = {"{": "}", "(": ")"}[open_ch]
            depth, j = 0, start
            while j < n:
                if text[j] == open_ch:
                    depth += 1
                elif text[j] == close_ch:
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            inner = text[start + 1:j]
            kind = ("hashtable" if open_ch == "{" else "subexpr") if ch == "@" else "scriptblock"
            tokens.append((kind, inner))
            i = j + 1
            continue
        # word (may be -Name, -Name:value, or plain value)
        j = i
        while j < n and not text[j].isspace() and text[j] not in ";|":
            j += 1
        if j == i:
            j = i + 1
        word = text[i:j]
        tokens.append(("word", word))
        i = j
    return tokens


# ------------------------------------------------------------------ value helpers

def to_number(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return v
    s = str(v).strip().replace(",", "")
    try:
        return int(s)
    except Exception:
        pass
    try:
        return float(s)
    except Exception:
        return None


def ps_eq(a, b):
    na, nb = to_number(a), to_number(b)
    if na is not None and nb is not None:
        return na == nb
    return str(a).strip().lower() == str(b).strip().lower()


def wildcard_to_re(w):
    out = ""
    for ch in str(w):
        if ch == "*":
            out += ".*"
        elif ch == "?":
            out += "."
        else:
            out += re.escape(ch)
    return "^" + out + "$"


def get_prop(obj, name):
    """PowerShell-ish property lookup on our dict items (case-insensitive)."""
    if obj is None:
        return None
    if name in ("$", "this"):
        return obj
    if isinstance(obj, dict):
        if name in obj:
            return obj[name]
        low = name.lower()
        for k, v in obj.items():
            if str(k).lower() == low:
                return v
        # aliases onto event data
        data = obj.get("data")
        if isinstance(data, dict):
            for k, v in data.items():
                if str(k).lower() == low:
                    return v
    if isinstance(obj, (list, tuple)) and name.lower() == "count":
        return len(obj)
    if isinstance(obj, str) and name.lower() in ("length", "count"):
        return len(obj)
    return None


class ScriptBlockError(Exception):
    pass


# ------------------------------------------------------------------ expression evaluator

class Expr:
    def __init__(self, text, env):
        self.toks = self._lex(text)
        self.i = 0
        self.env = env

    @staticmethod
    def _lex(text):
        toks, i, n = [], 0, len(text)
        while i < n:
            ch = text[i]
            if ch.isspace() or ch == ";":
                i += 1
                continue
            if ch == "(":
                depth, j = 0, i
                while j < n:
                    if text[j] == "(":
                        depth += 1
                    elif text[j] == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    j += 1
                toks.append(("sub", text[i + 1:j]))
                i = j + 1
                continue
            if ch in "'\"":
                q, j, buf = ch, i + 1, ""
                while j < n and text[j] != q:
                    buf += text[j]
                    j += 1
                toks.append(("lit", buf))
                i = j + 1
                continue
            if ch == "$":
                j = i + 1
                while j < n and (text[j].isalnum() or text[j] in "_:"):
                    j += 1
                var = text[i + 1:j]
                props = []
                while j < n and text[j] == ".":
                    k = j + 1
                    while k < n and (text[k].isalnum() or text[k] in "_"):
                        k += 1
                    props.append(text[j + 1:k])
                    j = k
                toks.append(("var", (var, props)))
                i = j
                continue
            if ch == ",":
                toks.append(("comma", ","))
                i += 1
                continue
            if ch == "-" and i + 1 < n and text[i + 1].isalpha() and not (i + 2 < n and text[i + 2].isalpha() and False):
                j = i + 1
                while j < n and (text[j].isalnum()):
                    j += 1
                op = text[i:j]
                if op.lower() in OPS:
                    toks.append(("op", op.lower()))
                    i = j
                    continue
            j = i
            while j < n and not text[j].isspace() and text[j] not in ",()'\"$":
                j += 1
            toks.append(("lit", text[i:j]))
            i = j
        return toks

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def take(self):
        t = self.peek()
        self.i += 1
        return t

    def parse(self):
        v = self.or_expr()
        return v

    def or_expr(self):
        v = self.and_expr()
        while self.peek()[0] == "op" and self.peek()[1] == "-or":
            self.take()
            r = self.and_expr()
            v = bool(v) or bool(r)
        return v

    def and_expr(self):
        v = self.not_expr()
        while self.peek()[0] == "op" and self.peek()[1] == "-and":
            self.take()
            r = self.not_expr()
            v = bool(v) and bool(r)
        return v

    def not_expr(self):
        if self.peek()[0] == "op" and self.peek()[1] == "-not":
            self.take()
            return not bool(self.not_expr())
        return self.cmp_expr()

    def cmp_expr(self):
        left = self.unary()
        if self.peek()[0] == "op" and self.peek()[1] in OPS and self.peek()[1] not in ("-and", "-or", "-not"):
            op = self.take()[1]
            right = self.unary()
            return self.compare(left, op, right)
        return left

    def unary(self):
        kind, val = self.peek()
        if kind == "sub":
            self.take()
            return Expr(val, self.env).parse()
        kind, val = self.take()
        if kind == "lit":
            return val
        if kind == "var":
            name, props = val
            base = self.env.get(name) if name not in ("_", "args", "PSItem") else self.env.get("_")
            for p in props:
                base = get_prop(base, p)
            return base
        return None

    def compare(self, a, op, b):
        try:
            if op == "-eq":
                return ps_eq(a, b)
            if op == "-ne":
                return not ps_eq(a, b)
            if op in ("-gt", "-ge", "-lt", "-le"):
                na, nb = to_number(a), to_number(b)
                if na is None or nb is None:
                    na, nb = str(a), str(b)
                return {"-gt": na > nb, "-ge": na >= nb, "-lt": na < nb, "-le": na <= nb}[op]
            if op in ("-like", "-notlike"):
                m = re.match(wildcard_to_re(b), str(a), re.I | re.S) is not None
                return m if op == "-like" else not m
            if op in ("-match", "-notmatch"):
                m = re.search(str(b), str(a), re.I) is not None
                return m if op == "-match" else not m
            if op in ("-contains", "-notcontains"):
                seq = a if isinstance(a, (list, tuple)) else [a]
                m = any(ps_eq(x, b) for x in seq)
                return m if op == "-contains" else not m
            if op in ("-in", "-notin"):
                seq = b if isinstance(b, (list, tuple)) else [b]
                m = any(ps_eq(a, x) for x in seq)
                return m if op == "-in" else not m
            if op == "-is":
                return str(a).lower() == str(b).lower()
        except Exception:
            return False
        return False


def eval_expr(text, env):
    return Expr(text, env).parse()


# ------------------------------------------------------------------ rendering

def friendly_time(iso):
    if not iso:
        return ""
    try:
        s = iso.replace("Z", "+00:00")
        dt = datetime.datetime.fromisoformat(s)
        dt = dt.astimezone(datetime.timezone(datetime.timedelta(hours=7)))
        return dt.strftime("%-m/%-d/%Y %-I:%M:%S %p")
    except Exception:
        return iso


INTERESTING = ["Image", "CommandLine", "ParentImage", "TargetImage", "GrantedAccess", "ImageLoaded",
               "TargetObject", "TargetFilename", "Details", "ServiceName", "ImagePath", "IpAddress",
               "TargetUserName", "LogonType", "DestAddress", "Destination", "QueryName", "PipeName",
               "ProviderName", "Name", "RelativeTargetName", "ShareName", "EventType", "ScriptBlockText"]


def default_columns(items):
    if not items or not isinstance(items[0], dict):
        return None
    keys = set()
    for it in items[:40]:
        keys.update(str(k) for k in it.keys())
    if "EventID" in keys:
        cols = ["TimeCreated", "Id", "ProviderName"]
        for cand in INTERESTING:
            if cand in keys and cand not in cols:
                cols.append(cand)
            if len(cols) >= 7:
                break
        return cols
    return [k for k in items[0].keys()][:6]


def render_table(items, props=None, max_rows=2000):
    if not items:
        return ""
    if isinstance(items[0], str) or not isinstance(items[0], dict):
        return "\n".join(str(x) for x in items[:max_rows])
    cols = props or default_columns(items)
    width_cap = {3: 42, 4: 46, 5: 46, 6: 40, 7: 36}
    rows = []
    for it in items[:max_rows]:
        row = []
        for c in cols:
            v = get_prop(it, c)
            if v is None:
                v = ""
            if c == "TimeCreated" and isinstance(v, str) and "T" in v:
                v = friendly_time(v)
            v = str(v).replace("\r", " ").replace("\n", " ")
            row.append(v)
        rows.append(row)
    widths = []
    for ci, c in enumerate(cols):
        w = max([len(str(c))] + [len(r[ci]) for r in rows])
        cap = 60 if ci == 0 else (56 if ci == len(cols) - 1 else 34)
        widths.append(min(w, cap))
    def fmt(row):
        cells = []
        for ci, cell in enumerate(row):
            if len(cell) > widths[ci]:
                cell = cell[: widths[ci] - 1] + "\u2026"
            cells.append(cell.ljust(widths[ci]))
        return " ".join(cells).rstrip()
    lines = [fmt([str(c) for c in cols]), fmt(["-" * widths[i] for i in range(len(cols))])]
    lines += [fmt(r) for r in rows]
    if len(items) > max_rows:
        lines.append(f"... ({len(items)} total objects, showing {max_rows})")
    return "\n".join(lines)


def render_list(items, props=None, max_rows=400):
    if not items:
        return ""
    if isinstance(items[0], str):
        return "\n".join(items[:max_rows])
    cols = props or list(items[0].keys())
    out = []
    for it in items[:max_rows]:
        w = max(len(str(p)) for p in cols) if cols else 4
        for p in cols:
            v = get_prop(it, p)
            if p == "TimeCreated" and isinstance(v, str) and "T" in v:
                v = friendly_time(v)
            out.append(f"{str(p).rjust(w)} : {v if v is not None else ''}")
        out.append("")
    if len(items) > max_rows:
        out.append(f"... ({len(items)} total objects, showing {max_rows})")
    return "\n".join(out)


# ------------------------------------------------------------------ main interpreter

HELP = {
    "get-winevent": "Get-WinEvent [-Path <file.evtx|pattern>] [-LogName <channel>] "
                    "[-FilterHashtable @{Path=..;Id=..;LogName=..;ProviderName=..}] "
                    "[-FilterXPath <xpath>] [-MaxEvents n] [-Oldest]\n  Read Windows event logs (in this lab: the .evtx files of the dataset).",
    "get-childitem": "Get-ChildItem [-Path <folder>] [-Recurse]\n  List .evtx files of the dataset (aliases: gci, ls, dir).",
    "where-object": "Where-Object { $_.<Property> -op <value> }   (alias: ?, where)\n  Filter pipeline objects. Operators: -eq -ne -like -match -gt -lt -ge -le -in -and -or -not.",
    "select-object": "Select-Object [-Property a,b] [-First n] [-Last n] [-ExpandProperty p] [-Unique]  (alias: select)",
    "sort-object": "Sort-Object [-Property p[,...]] [-Descending]   (alias: sort)",
    "group-object": "Group-Object [-Property p]   (alias: group)  -> Name / Count / Group",
    "measure-object": "Measure-Object   (alias: measure)  -> Count",
    "format-table": "Format-Table [-Property a,b] [-AutoSize]   (alias: ft)",
    "format-list": "Format-List [-Property a,b]   (alias: fl)",
    "export-csv": "Export-Csv -Path out.csv [-NoTypeInformation]",
    "convertto-json": "ConvertTo-Json [-Depth n]",
    "select-string": "Select-String -Pattern <regex>",
    "get-help": "Get-Help <command>",
    "get-command": "Get-Command  -> list every supported command",
    "get-date": "Get-Date",
    "clear-host": "Clear-Host (alias: cls, clear)",
}


class PSContext:
    def __init__(self, store, case_ids=None):
        self.store = store
        self.case_ids = case_ids or []
        self.vars = {}
        self.notes = []


def run_line(ctx, line):
    """Execute one (possibly multi-statement) line. Returns (text_lines, note) tuple."""
    blocks = []
    statements = split_top_level(line, (";",))
    for stmt in statements:
        stmt = stmt.strip()
        if not stmt:
            continue
        if stmt.startswith("#"):
            continue
        res = run_statement(ctx, stmt)
        if res is not None:
            blocks.append(res)
    return blocks


def run_statement(ctx, stmt):
    # assignment
    m = re.match(r"^\$([A-Za-z_][\w]*)\s*=\s*(.+)$", stmt, re.S)
    if m and not re.match(r"^\$[A-Za-z_]\w*\s*-[a-z]", stmt):
        name, rhs = m.group(1), m.group(2).strip()
        val = run_pipeline(ctx, rhs)
        # if RHS produced a single item, store that item
        ctx.vars[name.lower()] = val
        if name.lower() == "events":
            pass
        return None
    val = run_pipeline(ctx, stmt)
    if val is None:
        return None
    return val


def run_pipeline(ctx, text):
    stages = [s.strip() for s in split_top_level(text, ("|",)) if s.strip()]
    if not stages:
        return None
    piped = None
    for idx, stage in enumerate(stages):
        piped = run_stage(ctx, stage, piped)
        # an error in any stage aborts the rest of the pipeline (like a real shell)
        if isinstance(piped, dict) and "__error__" in piped:
            return piped
    return piped


def run_stage(ctx, stage, piped):
    tokens = split_args(stage)
    if not tokens:
        return piped
    cmd_tok = tokens[0]
    cmd = (cmd_tok[1] if cmd_tok[0] == "word" else str(cmd_tok[1])).strip().lower()
    rest = tokens[1:]

    # bare expression (e.g. "$events.Count")
    if cmd.startswith("$") or cmd.startswith("'"):
        env = ctx.vars
        env["_"] = piped[-1] if isinstance(piped, list) and piped else piped
        v = eval_expr(cmd if cmd.startswith("$") else cmd_tok[1], env)
        return v if isinstance(v, list) else [v]

    args = parse_args(rest)

    # ---- aliases
    ALIAS = {
        "gci": "get-childitem", "ls": "get-childitem", "dir": "get-childitem", "get-childitem": "get-childitem",
        "?": "where-object", "where": "where-object", "where-object": "where-object", "filter": "where-object",
        "%": "foreach-object", "foreach-object": "foreach-object", "foreach": "foreach-object",
        "select": "select-object", "select-object": "select-object",
        "sort": "sort-object", "sort-object": "sort-object", "group": "group-object", "group-object": "group-object",
        "measure": "measure-object", "measure-object": "measure-object",
        "ft": "format-table", "format-table": "format-table",
        "fl": "format-list", "format-list": "format-list",
        "gw": "get-winevent", "get-winevent": "get-winevent", "get-eventlog": "get-winevent", "gev": "get-winevent",
        "cat": "get-content", "gc": "get-content", "type": "get-content", "get-content": "get-content",
        "echo": "write-output", "write-output": "write-output", "write": "write-output",
        "write-host": "write-output", "export-csv": "export-csv", "convertto-json": "convertto-json",
        "select-string": "select-string", "sls": "select-string", "get-help": "get-help", "help": "get-help",
        "man": "get-help", "get-command": "get-command", "get-date": "get-date",
        "clear-host": "clear-host", "cls": "clear-host", "clear": "clear-host", "out-null": "out-null",
        "out-string": "out-string", "out-file": "out-file", "unique": "sort-object-unique",
        "get-member": "get-member", "gm": "get-member", "set-variable": "set-variable",
    }
    cmd = ALIAS.get(cmd, cmd)

    try:
        if cmd == "get-winevent":
            return cmd_get_winevent(ctx, args, piped)
        if cmd == "get-childitem":
            files = ctx.store.ls(pv(args.get_str("path") or args.pos(0)) or "", bool(args.get("recurse", False)))
            return files
        if cmd == "where-object":
            return cmd_where(ctx, args, piped)
        if cmd == "select-object":
            return cmd_select(ctx, args, piped)
        if cmd == "sort-object":
            return cmd_sort(ctx, args, piped)
        if cmd == "group-object":
            return cmd_group(ctx, args, piped)
        if cmd == "measure-object":
            n = len(piped or [])
            return [{"Count": n}]
        if cmd == "format-table":
            props = props_of(args)
            return {"__text__": render_table(piped or [], props)}
        if cmd == "format-list":
            props = props_of(args)
            return {"__text__": render_list(piped or [], props)}
        if cmd == "foreach-object":
            sb = args.get("process") or args.pos(0)
            out = []
            for it in (piped or []):
                env = dict(ctx.vars)
                env["_"] = it
                if isinstance(sb, tuple) and sb[0] == "scriptblock":
                    out.append(eval_expr(sb[1].strip(), env))
            return out
        if cmd == "convertto-json":
            return {"__text__": json.dumps(piped if isinstance(piped, list) else [piped], indent=2, ensure_ascii=False)[:200000]}
        if cmd == "select-string":
            pat = pv(args.get_str("pattern") or args.pos(0)) or ""
            out = []
            for it in (piped or []):
                if re.search(pat, str(it), re.I):
                    out.append(str(it))
            return out
        if cmd == "get-content":
            return cmd_get_content(ctx, args)
        if cmd == "export-csv":
            path = pv(args.get_str("path") or args.pos(0)) or "out.csv"
            return cmd_export_csv(ctx, args, piped, path)
        if cmd == "out-file":
            path = pv(args.get_str("filepath") or args.pos(0)) or "out.txt"
            text = render_table(piped or []) if not (piped and isinstance(piped[0], str)) else "\n".join(piped)
            ctx.store.write_text(path, text)
            return {"__text__": f"Saved to lab/work/{os.path.basename(path)}"}
        if cmd == "out-null":
            return None
        if cmd == "out-string":
            return {"__text__": render_table(piped or [])}
        if cmd == "get-help":
            target = str(pv(args.pos(0)) or "").lower()
            if target in HELP:
                return {"__text__": HELP[target]}
            return {"__text__": "Supported commands:\n  " + "\n  ".join(sorted(HELP.keys()))}
        if cmd == "get-command":
            return {"__text__": "CommandType  Name\n-----------  ----\n" + "\n".join(
                f"Cmdlet       {k}" for k in sorted(set(HELP.keys())))}
        if cmd == "get-date":
            return [{"DateTime": datetime.datetime.now().isoformat(timespec="seconds")}]
        if cmd == "write-output":
            v = pv(args.pos(0))
            if v is None and piped is not None:
                return piped
            return [v if v is not None else ""]
        if cmd == "get-member":
            if piped and isinstance(piped[0], dict):
                return [{"Name": k, "TypeName": type(v).__name__} for k, v in piped[0].items()]
            return None
        if cmd == "set-variable":
            name = pv(args.get_str("name") or args.pos(0))
            val = args.get("value") or pv(args.pos(1))
            if name:
                ctx.vars[name.lower()] = val
            return None
        if cmd == "clear-host":
            return {"__clear__": True}
        if cmd == "sort-object-unique":
            return cmd_sort(ctx, args, piped)
    except Exception as ex:
        return {"__error__": f"{type(ex).__name__}: {ex}"}

    # unknown command
    plain = re.sub(r"^['\"]|['\"]$", "", stage.strip())
    return {"__error__": f"The term '{plain.split()[0]}' is not recognized as the name of a cmdlet in this lab shell.\n"
                         f"Type  Get-Command  to see what is supported, or  Get-Help Get-WinEvent  for examples."}


# ------------------------------------------------------------------ arg parsing

class Args:
    def __init__(self, named, positional):
        self.named = named
        self.pos_list = positional

    def get(self, name, default=None):
        v = self.named.get(name, default)
        if isinstance(v, tuple) and v[0] in ("word", "str"):
            return v[1]
        return v

    def get_str(self, name):
        v = self.named.get(name)
        if isinstance(v, tuple):
            return v[1]
        return v if isinstance(v, str) else None

    def get_list(self, name):
        v = self.named.get(name)
        if v is None:
            return None
        if isinstance(v, list):
            return v
        if isinstance(v, tuple):
            v = v[1]
        return [x.strip().strip("'\"") for x in str(v).split(",") if x.strip()]

    def pos(self, i):
        if i < len(self.pos_list):
            return self.pos_list[i]
        return None


def pv(v):
    """Unwrap a (kind, value) token for plain values."""
    if isinstance(v, tuple):
        return v[1]
    return v


def props_of(args):
    """-Property a,b  OR positional  a,b  (PowerShell allows both)."""
    lst = args.get_list("property")
    if lst:
        return lst
    out = []
    for kind, val in args.pos_list:
        if kind in ("word", "str"):
            out += [x.strip() for x in str(val).split(",") if x.strip()]
        else:
            break
    return out or None


SWITCHES = {"oldest", "recurse", "autosize", "wrap", "descending", "unique", "notypeinformation", "force",
            "asjob", "none", "full", "wait", "append", "noclobber", "confirm", "verbose", "debug",
            "list", "includeequal", "casesensitive", "raw", "simplematch"}


def parse_args(tokens):
    named, positional = {}, []
    i = 0
    bare = []
    while i < len(tokens):
        kind, val = tokens[i]
        if kind == "word" and val.startswith("-") and len(val) > 1 and not val[1].isdigit():
            name = val[1:].lower()
            if ":" in name:
                name, inline = name.split(":", 1)
                named[name] = inline
                i += 1
                continue
            if name.split(":")[0] not in SWITCHES and i + 1 < len(tokens) and tokens[i + 1][0] in (
                    "str", "word", "scriptblock", "hashtable", "subexpr"):
                named[name] = tokens[i + 1]
                i += 2
            else:
                named[name] = True
                i += 1
            continue
        positional.append((kind, val))
        i += 1
    return Args(named, positional)


# ------------------------------------------------------------------ cmdlets

def resolve_paths(ctx, spec):
    """Map a -Path value onto dataset file ids."""
    if not spec:
        return ctx.case_ids or []
    spec = str(spec).strip().strip("'\"")
    return ctx.store.resolve(spec)


def cmd_get_winevent(ctx, args, piped):
    oldest = bool(args.get("oldest", False))
    maxn = args.get("maxevents")
    maxn = to_number(maxn) if maxn not in (None, True) else None
    ids = []
    path_spec = pv(args.get_str("path") or args.get_str("filepath") or args.pos(0))
    logname = args.get_str("logname") or args.get_str("channel")
    fh = args.get("filterhashtable")
    fx = args.get_str("filterxpath") or args.get_str("filterxml")
    f_chan, f_ids, f_prov, f_level, f_start, f_end, f_data = None, [], None, None, None, None, []
    f_path = None

    if path_spec:
        ids = resolve_paths(ctx, path_spec)
        if not ids:
            return {"__error__": f"Get-WinEvent : No .evtx file matched '{path_spec}'.\n"
                                 f"Try:  Get-ChildItem | Select-Object -First 20   then  Get-WinEvent -Path \"<path>\" -Oldest"}
    else:
        ids = ctx.case_ids

    if fh and isinstance(fh, tuple):
        for part in split_top_level(fh[1], (";",)):
            if "=" not in part:
                continue
            k, v = part.split("=", 1)
            k, v = k.strip().lower(), v.strip().strip("'\"")
            if k in ("id", "eventid"):
                f_ids = [to_number(x) for x in re.split(r"[,\s]+", v) if x]
            elif k in ("logname", "channel"):
                f_chan = v
            elif k in ("path", "file", "filename", "logfile"):
                f_path = v
            elif k in ("providername", "provider"):
                f_prov = v
            elif k == "level":
                f_level = to_number(v)
            elif k in ("starttime",):
                f_start = v
            elif k in ("endtime",):
                f_end = v
            elif k == "data":
                f_data.append(v)

    if fx:
        m = re.search(r"EventID\s*=\s*(\d+)", fx)
        if m:
            f_ids = [int(m.group(1))]
        m = re.search(r"Provider\s+Name\s*=\s*'([^']+)'", fx) or re.search(r'Provider\s+Name="([^"]+)"', fx)
        if m:
            f_prov = m.group(1)
        m = re.search(r"Channel\s*=\s*'([^']+)'", fx) or re.search(r'Channel="([^"]+)"', fx)
        if m:
            f_chan = m.group(1)
        for dm in re.finditer(r"Data\s+Name\s*=\s*'([^']+)'\s*>\s*([^<]+)<", fx):
            f_data.append(f"{dm.group(1)}={dm.group(2)}")

    if logname:
        f_chan = logname

    if f_path:                      # -FilterHashtable @{Path='evtx/…'; Id=…}
        ids = resolve_paths(ctx, f_path)
        if not ids:
            return {"__error__": f"Get-WinEvent : no .evtx file matched Path='{f_path}' in the FilterHashtable."}

    if not ids and not f_chan and not f_ids:
        return {"__error__": "Get-WinEvent : no log selected. Use -Path <file.evtx>, -LogName <channel> or "
                             "-FilterHashtable @{LogName='Security'; Id=4624}.\n"
                             "Tip: open a case file in Event Viewer first, then -LogName works inside that case."}

    if not ids:
        ids = ctx.store.ids_for_channel(f_chan) if f_chan else [f["id"] for f in ctx.store.files]

    def pred(tup):
        t, eid, lvl, prov, chan = tup[0], tup[1], tup[2], tup[3], tup[4]
        data = tup[8]
        if f_chan and str(chan).lower() != f_chan.lower():
            return False
        if f_ids and eid not in f_ids:
            return False
        if f_prov and f_prov.lower() not in str(prov).lower():
            return False
        if f_level is not None and lvl != f_level:
            return False
        if f_start and str(t) < str(f_start):
            return False
        if f_end and str(t) > str(f_end):
            return False
        for item in f_data:
            if "=" in item:
                k, v = item.split("=", 1)
                if str(get_prop(data, k) or "").lower() != v.lower():
                    return False
            elif not any(str(v).lower() == item.lower() for v in data.values()):
                return False
        return True

    filtered = ctx.store.scan(ids, pred, cap=(int(maxn) * 4 if maxn else 60000))
    filtered.sort(key=lambda e: (str(e.get("t", "")), e.get("i", 0)), reverse=not oldest)
    if maxn:
        filtered = filtered[: int(maxn)]
    if not filtered:
        return {"__text__": "Get-WinEvent : no events matched the filter. (0 events)"}
    return filtered


def cmd_where(ctx, args, piped):
    if piped is None:
        piped = []
    sb = args.get("filterscript")
    if sb is None:
        sb = args.get("property")
        # shorthand:  Where-Object EventID -eq 4624
        if sb is not None and isinstance(sb, tuple) and sb[0] == "word":
            sb = None
    if sb is not None and isinstance(sb, tuple):
        # shorthand Where-Object <prop> <op> <value> style:  -Property X -EQ Y
        if sb[0] in ("scriptblock",):
            expr = sb[1]
        elif sb[0] == "word":
            expr = sb[1]
        else:
            expr = str(sb[1])
        out = []
        for it in piped:
            env = dict(ctx.vars)
            env["_"] = it
            try:
                if eval_expr(expr, env):
                    out.append(it)
            except Exception:
                pass
        return out
    # positional shorthand
    p0 = args.pos(0)
    if p0 is not None:
        if isinstance(p0, tuple) and p0[0] == "scriptblock":
            expr = p0[1]
            out = []
            for it in piped:
                env = dict(ctx.vars)
                env["_"] = it
                try:
                    if eval_expr(expr, env):
                        out.append(it)
                except Exception:
                    pass
            return out
        # Where-Object EventID -eq 1
        name = p0[1] if isinstance(p0, tuple) else str(p0)
        op = pv(args.pos(1))
        val = pv(args.pos(2))
        if op and val is not None:
            expr = f"$_.{name} {op} '{val}'"
            out = []
            for it in piped:
                env = dict(ctx.vars)
                env["_"] = it
                if eval_expr(expr, env):
                    out.append(it)
            return out
    return piped


def cmd_select(ctx, args, piped):
    items = piped or []
    props = props_of(args)
    expand = args.get_str("expandproperty")
    unique = bool(args.get("unique", False))
    first = to_number(args.get("first")) if args.get("first") not in (None, True) else None
    last = to_number(args.get("last")) if args.get("last") not in (None, True) else None
    skip = to_number(args.get("skip")) if args.get("skip") not in (None, True) else None
    if expand:
        items = [get_prop(it, expand) for it in items]
    elif props:
        out = []
        for it in items:
            d = {}
            for p in props:
                d[p] = get_prop(it, p)
            out.append(d)
        items = out
    if skip:
        items = items[int(skip):]
    if first:
        items = items[: int(first)]
    if last:
        items = items[-int(last):] if int(last) <= len(items) else items
    if unique:
        seen, out = set(), []
        for it in items:
            key = json.dumps(it, sort_keys=True, default=str)
            if key not in seen:
                seen.add(key)
                out.append(it)
        items = out
    return items


def cmd_sort(ctx, args, piped):
    props = props_of(args) or ["Count"]
    desc = bool(args.get("descending", False))
    items = list(piped or [])

    def key(it):
        vals = []
        for p in props:
            v = get_prop(it, p)
            n = to_number(v)
            vals.append((0, n) if n is not None else (1, str(v)))
        return vals

    try:
        items.sort(key=key, reverse=desc)
    except Exception:
        pass
    return items


def cmd_group(ctx, args, piped):
    props = props_of(args) or ["Name"]
    buckets = {}
    for it in (piped or []):
        name = " | ".join(str(get_prop(it, p)) for p in props)
        buckets.setdefault(name, []).append(it)
    out = [{"Count": len(v), "Name": k, "Group": v} for k, v in buckets.items()]
    out.sort(key=lambda x: -x["Count"])
    return out


def cmd_get_content(ctx, args):
    path = pv(args.get_str("path") or args.pos(0))
    if not path:
        return {"__error__": "Get-Content : supply -Path <file>"}
    text = ctx.store.read_text(str(path))
    if text is None:
        return {"__error__": f"Get-Content : cannot find '{path}' in lab/work or the dataset."}
    return text.splitlines()


def cmd_export_csv(ctx, args, piped, path):
    items = piped or []
    if not items:
        return {"__text__": "Export-Csv : nothing to export."}
    buf = io.StringIO()
    if isinstance(items[0], dict):
        cols = list(items[0].keys())
        w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for it in items:
            w.writerow({c: get_prop(it, c) for c in cols})
    else:
        buf.write("Value\n")
        for it in items:
            buf.write(f'"{it}"\n')
    saved = ctx.store.write_text(str(path), buf.getvalue())
    return {"__text__": f"Exported {len(items)} objects to {saved}"}
