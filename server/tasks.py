"""Task Category labels (same strings the Windows Event Viewer shows)."""

SYSMON_TASK = {
    1: "Process Create",
    2: "File creation time changed",
    3: "Network connection detected",
    4: "Sysmon config state changed",
    5: "Process terminated",
    6: "Driver loaded",
    7: "Image loaded",
    8: "CreateRemoteThread detected",
    9: "RawAccessRead detected",
    10: "Process accessed",
    11: "File created",
    12: "Registry object added or deleted",
    13: "Registry value set",
    14: "Registry object renamed",
    15: "File stream created",
    17: "Pipe created",
    18: "Pipe connected",
    19: "WmiEventFilter activity detected",
    20: "WmiEventConsumer activity detected",
    21: "WmiEventConsumerToFilter activity detected",
    22: "DNS query",
    23: "File deleted",
    24: "Clipboard change",
    25: "Process tampering",
    26: "File delete detected",
    27: "File block executable",
    28: "File block shredding",
    29: "File execute time changed",
}

SEC_TASK = {
    4624: "Logon", 4625: "Logon", 4627: "Group Membership", 4634: "Logoff", 4647: "Logoff",
    4648: "Logon", 4672: "Special Logon", 4673: "Sensitive Privilege Use",
    4674: "Sensitive Privilege Use", 4688: "Process Creation", 4689: "Process Termination",
    4656: "File System", 4661: "Directory Service Access", 4662: "Directory Service Access",
    4663: "File System", 4698: "Other System Events", 4699: "Other System Events",
    4702: "Other System Events", 4719: "Audit Policy Change", 4720: "User Account Management",
    4722: "User Account Management", 4724: "User Account Management", 4725: "User Account Management",
    4726: "User Account Management", 4732: "Security Group Management", 4728: "Security Group Management",
    4756: "Security Group Management", 4738: "User Account Management",
    4742: "Computer Account Management", 4765: "User Account Management", 4766: "User Account Management",
    4768: "Kerberos Authentication Service", 4769: "Kerberos Service Ticket Operations",
    4771: "Kerberos Authentication Service", 4776: "Credential Validation",
    4794: "User Account Management", 4798: "User Account Management", 4799: "Security Group Management",
    4985: "State Change", 4907: "Audit Policy Change", 1102: "Log clear", 5140: "File Share",
    5142: "File Share", 5145: "Detailed File Share", 5156: "Filtering Platform Connection",
    5157: "Filtering Platform Connection", 5158: "Filtering Platform Packet Drop",
    1100: "Service shutdown", 1104: "Log clear",
}

# Providers that publish a real Task value get a generic mapping below.
TASK_NUM = {0: "None"}


def task_category(ev):
    prov = str(ev.get("ProviderName") or "")
    eid = ev.get("Id")
    chan = str(ev.get("LogName") or "")
    if "Sysmon" in prov:
        return SYSMON_TASK.get(eid, "None")
    if chan == "Security":
        return SEC_TASK.get(eid, "None")
    return TASK_NUM.get(int(ev.get("Task") or 0), "None")
