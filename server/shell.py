"""Linux shell execution for the lab (real bash inside the sandbox)."""
import os
import re
import subprocess

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CWD = BASE
MAX_OUT = 60000

DENY = [
    r"rm\s+-rf?\s+/(\s|$)", r"rm\s+-rf?\s+/\*", r"mkfs", r"dd\s+if=/dev/(zero|random)\s+of=/dev",
    r":\(\)\s*\{", r"shutdown", r"reboot", r"init\s+0", r">\s*/etc/", r"chmod\s+-R\s+777\s+/",
    r"killall", r"pkill", r"rm\s+-rf?\s+~(\s|$)", r"rm\s+-rf?\s+/home/user(\s|$)",
]
DENY_RX = [re.compile(p) for p in DENY]

BANNER_HINT = """evtx_dump, evtx_dump_json and python3 (+ evtx / Evtx modules) are available.
The dataset is mounted at ./evtx  (e.g. ls evtx/Execution) and ./work is your scratch space."""


def run(cmd, cwd=CWD, timeout=30):
    cmd = (cmd or "").strip()
    if not cmd:
        return {"stdout": "", "stderr": "", "code": 0}
    for rx in DENY_RX:
        if rx.search(cmd):
            return {"stdout": "", "stderr": "lab-shell: command blocked by the lab sandbox policy", "code": 126}
    env = dict(os.environ)
    env["PATH"] = os.path.join(BASE, "bin") + ":/usr/local/bin:/usr/bin:/bin"
    env["LAB_HOME"] = BASE
    env["PS1"] = "lab@evtx:\\w$ "
    try:
        p = subprocess.run(["bash", "-c", cmd], cwd=cwd, env=env, timeout=timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out = p.stdout.decode("utf-8", "replace")
        err = p.stderr.decode("utf-8", "replace")
        if len(out) > MAX_OUT:
            out = out[:MAX_OUT] + f"\n... [output truncated at {MAX_OUT} chars]"
        if len(err) > MAX_OUT:
            err = err[:MAX_OUT] + f"\n... [stderr truncated]"
        return {"stdout": out, "stderr": err, "code": p.returncode}
    except subprocess.TimeoutExpired:
        return {"stdout": "", "stderr": f"lab-shell: timeout after {timeout}s", "code": 124}
    except Exception as ex:
        return {"stdout": "", "stderr": f"lab-shell: {type(ex).__name__}: {ex}", "code": 1}
