#!/usr/bin/env python3
"""A handful of generic, ATT&CK-shaped detections used by `chainsaw hunt` (lab version).

Each rule is (name, level, predicate(record) -> details or None).  They are intentionally
generic ("LSASS handle", "service installed", …) — the analyst still has to read the raw
events, exactly like a real Sigma hit.
"""
import re

LSASS = re.compile(r"lsass\.exe", re.I)
SUSP_TOOLS = re.compile(r"(mimikatz|procdump|rundll32|regsvr32|mshta|wmic|certutil|bitsadmin)", re.I)


def _ed(rec):
    return rec.get("EventData") or {}


def r_log_cleared(rec):
    if rec.get("EventID") in (1102, 104):
        return f"log cleared by {_ed(rec).get('SubjectUserName') or _ed(rec).get('param1') or '?'}"
    return None


def r_lsass_access(rec):
    if rec.get("EventID") == 10 and LSASS.search(str(_ed(rec).get("TargetImage", ""))):
        return f"{_ed(rec).get('SourceImage', '?').split(chr(92))[-1]} -> lsass.exe grant={_ed(rec).get('GrantedAccess')}"
    return None


def r_service_installed(rec):
    if rec.get("EventID") == 7045:
        return f"service {_ed(rec).get('ServiceName')} -> {str(_ed(rec).get('ImagePath'))[:90]}"
    return None


def r_wmi_subscription(rec):
    if rec.get("EventID") in (19, 20, 21) and rec.get("Provider", "").endswith("Sysmon"):
        name = _ed(rec).get("Name") or _ed(rec).get("Consumer") or _ed(rec).get("Filter") or "?"
        return f"WMI {rec.get('EventID')}: {name}"
    return None


def r_encoded_powershell(rec):
    if rec.get("EventID") in (4104, 400, 1):
        cmd = str(_ed(rec).get("ScriptBlockText") or _ed(rec).get("CommandLine") or "")
        if re.search(r"\s-(e|en|enc|enco|encod|encodedcommand)\s+[A-Za-z0-9+/=]{16,}", cmd):
            return f"encoded command: {cmd[:90]}"
    return None


def r_lolbin(rec):
    if rec.get("EventID") == 1:
        img = str(_ed(rec).get("Image", ""))
        cmd = str(_ed(rec).get("CommandLine", ""))
        if SUSP_TOOLS.search(img + " " + cmd) and re.search(r"(http|scrobj|javascript|/i:|\.sct|\.hta)", cmd, re.I):
            return f"{img.split(chr(92))[-1]}: {cmd[:90]}"
    return None


def r_remote_logon_admin(rec):
    if rec.get("EventID") == 4624 and str(_ed(rec).get("LogonType")) in ("3", "10"):
        user = _ed(rec).get("TargetUserName")
        if user and user.lower() not in ("system", "anonymous logon", "local service", "network service") \
                and str(_ed(rec).get("IpAddress") or "-") not in ("-", "127.0.0.1", "::1"):
            return f"{user} logon type {_ed(rec).get('LogonType')} from {_ed(rec).get('IpAddress')}"
    return None


RULES = [
    ("Log Cleared", "high", r_log_cleared),
    ("LSASS Handle Access", "critical", r_lsass_access),
    ("Service Installed", "medium", r_service_installed),
    ("WMI Event Subscription", "high", r_wmi_subscription),
    ("Encoded PowerShell", "high", r_encoded_powershell),
    ("Suspicious LOLBIN Invocation", "high", r_lolbin),
    ("Remote Logon By Named User", "medium", r_remote_logon_admin),
]


def hunt(records):
    """records: iterable of flat dicts OR of (path, dict) tuples."""
    for item in records:
        path, rec = item if isinstance(item, tuple) else (None, item)
        for name, level, pred in RULES:
            try:
                details = pred(rec)
            except Exception:
                details = None
            if details:
                yield name, level, details, path, rec
