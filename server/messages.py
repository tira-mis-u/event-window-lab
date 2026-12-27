"""Render Windows-style event messages from parsed EventData."""
import re

LEVEL_NAMES = {1: "Critical", 2: "Error", 3: "Warning", 4: "Information", 5: "Verbose", 0: "Information"}


def g(d, *keys, default=""):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return str(d[k]).replace("\\r\\n", "\n").replace("\\n", "\n")
        # case-insensitive
        for kk, vv in d.items():
            if kk.lower() == k.lower() and vv not in (None, ""):
                return str(vv).replace("\\r\\n", "\n").replace("\\n", "\n")
    return default


def fmt_logon_type(t):
    m = {"0": "0", "2": "2", "3": "3", "4": "4", "5": "5", "7": "7", "8": "8", "9": "9", "10": "10", "11": "11"}
    return m.get(str(t), str(t))


def unknown(t):
    return "-" if t in ("", "-", None) else t


# ---------------------------------------------------------------- Security

def m_4624(d, s):
    return (
        "An account was successfully logged on.\n\n"
        "Subject:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n"
        f"\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        "Logon Information:\n"
        f"\tLogon Type:\t\t{g(d,'LogonType','default')}\n"
        f"\tRestricted Admin Mode:\t{'-' if g(d,'RestrictedAdminMode') in ('','-') else g(d,'RestrictedAdminMode')}\n"
        f"\tVirtual Account:\t\t{'Yes' if g(d,'VirtualAccount')=='%%1843' else 'No'}\n"
        f"\tElevated Token:\t\t{'Yes' if g(d,'ElevatedToken')=='%%1842' else 'No'}\n\n"
        "Impersonation Level:\t"
        + {"%%1832": "Identification", "%%1833": "Impersonation", "%%1834": "Delegation", "%%1840": "Impersonation"}.get(
            g(d, "ImpersonationLevel"), unknown(g(d, "ImpersonationLevel"))
        )
        + "\n\nNew Logon:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'TargetUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'TargetUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'TargetDomainName'))}\n"
        f"\tLogon ID:\t\t{unknown(g(d,'TargetLogonId'))}\n"
        f"\tLinked Logon ID:\t\t{unknown(g(d,'TargetLinkedLogonId'))}\n"
        f"\tNetwork Account Name:\t{unknown(g(d,'TargetOutboundUserName'))}\n"
        f"\tNetwork Account Domain:\t{unknown(g(d,'TargetOutboundDomainName'))}\n"
        f"\tLogon GUID:\t\t{unknown(g(d,'LogonGuid'))}\n\n"
        "Process Information:\n"
        f"\tProcess ID:\t\t{unknown(g(d,'ProcessId'))}\n"
        f"\tProcess Name:\t\t{unknown(g(d,'ProcessName'))}\n\n"
        "Network Information:\n"
        f"\tWorkstation Name:\t{unknown(g(d,'WorkstationName'))}\n"
        f"\tSource Network Address:\t{unknown(g(d,'IpAddress'))}\n"
        f"\tSource Port:\t\t{unknown(g(d,'IpPort'))}\n\n"
        "Detailed Authentication Information:\n"
        f"\tLogon Process:\t\t{unknown(g(d,'LogonProcessName'))}\n"
        f"\tAuthentication Package:\t{unknown(g(d,'AuthenticationPackageName'))}\n"
        f"\tTransited Services:\t{unknown(g(d,'TransitedServices'))}\n"
        f"\tPackage Name (NTLM only):\t{unknown(g(d,'LmPackageName'))}\n"
        f"\tKey Length:\t\t{unknown(g(d,'KeyLength'))}\n\n"
        "This event is generated when a logon session is created. It is generated on the computer that was "
        "accessed.\n\nSubject fields indicate the account on the local system which requested the logon. This "
        "is most commonly a service such as the Server service, or a local process such as Winlogon.exe or "
        "Services.exe.\n\nLogon Type field indicates the kind of logon that occurred. The most common types "
        "are 2 (interactive) and 3 (network).\n\nThe New Logon fields indicate the account for whom the new "
        "logon was created, i.e. the account that was logged on.\n\nThe Network fields indicate where a remote "
        "logon request originated. Workstation name is not always available and may be left blank in some "
        "cases.\n\nThe Impersonation Level field indicates the extent to which a process in the logon session "
        "can impersonate another process."
    )


def m_4625(d, s):
    return (
        "An account failed to log on.\n\n"
        "Subject:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n"
        f"\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        "Logon Type:\t\t" + str(g(d, "LogonType", default="-")) + "\n\n"
        "Account For Which Logon Failed:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'TargetUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'TargetUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'TargetDomainName'))}\n\n"
        "Failure Information:\n"
        f"\tFailure Reason:\t\t{unknown(g(d,'FailureReason'))}\n"
        f"\tStatus:\t\t\t{unknown(g(d,'Status'))}\n"
        f"\tSub Status:\t\t{unknown(g(d,'SubStatus'))}\n\n"
        "Process Information:\n"
        f"\tCaller Process ID:\t{unknown(g(d,'ProcessId'))}\n"
        f"\tCaller Process Name:\t{unknown(g(d,'ProcessName'))}\n\n"
        "Network Information:\n"
        f"\tWorkstation Name:\t{unknown(g(d,'WorkstationName'))}\n"
        f"\tSource Network Address:\t{unknown(g(d,'IpAddress'))}\n"
        f"\tSource Port:\t\t{unknown(g(d,'IpPort'))}\n\n"
        "Detailed Authentication Information:\n"
        f"\tLogon Process:\t\t{unknown(g(d,'LogonProcessName'))}\n"
        f"\tAuthentication Package:\t{unknown(g(d,'AuthenticationPackageName'))}\n"
        f"\tTransited Services:\t{unknown(g(d,'TransitedServices'))}\n"
        f"\tPackage Name (NTLM only):\t{unknown(g(d,'LmPackageName'))}\n"
        f"\tKey Length:\t\t{unknown(g(d,'KeyLength'))}\n\n"
        "This event is generated when a logon request fails. It is generated on the computer where access was "
        "attempted.\n\nThe Subject fields indicate the account on the local system which requested the logon. "
        "This is most commonly a service such as the Server service, or a local process such as Winlogon.exe or "
        "Services.exe.\n\nThe Logon Type field indicates the kind of logon that was attempted. The most common "
        "types are 2 (interactive) and 3 (network).\n\nThe Process Information fields indicate which account and "
        "process on the local system requested the logon.\n\nThe Network Information fields indicate where a "
        "remote logon request originated. Workstation name is not always available and may be left blank in "
        "some cases.\n\nThe authentication information fields provide detailed information about this specific "
        "logon request.\n\t- Transited Services indicate which intermediate services have participated in this "
        "logon request\n\t- Package name indicates which sub-protocol was used among the NTLM protocols.\n"
        "\t- Key length indicates the length of the generated session key. This will be 0 if no session key was "
        "requested."
    )


def m_4688(d, s):
    return (
        "A new process has been created.\n\n"
        f"Creator Subject:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n"
        f"\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        "Target Subject:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'TargetUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'TargetUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'TargetDomainName'))}\n"
        f"\tLogon ID:\t\t{unknown(g(d,'TargetLogonId'))}\n\n"
        "Process Information:\n"
        f"\tNew Process ID:\t\t{unknown(g(d,'NewProcessId'))}\n"
        f"\tNew Process Name:\t{unknown(g(d,'NewProcessName'))}\n"
        f"\tToken Elevation Type:\t{unknown(g(d,'TokenElevationType'))}\n"
        f"\tMandatory Label:\t\t{unknown(g(d,'MandatoryLabel'))}\n"
        f"\tCreator Process ID:\t{unknown(g(d,'ProcessId','CreatorProcessId'))}\n"
        f"\tCreator Process Name:\t{unknown(g(d,'CreatorProcessName'))}\n"
        f"\tProcess Command Line:\t{g(d,'CommandLine')}\n\n"
        "Token Elevation Type indicates the type of token that was assigned to the new process in accordance "
        "with User Account Control policy.\n\nType 1 is a full token with no privileges removed or groups "
        "disabled.  A full token is only used if User Account Control is disabled or if the user is the "
        "built-in Administrator account.\n\nType 2 is an elevated token with no privileges removed or groups "
        "disabled.  An elevated token is used when User Account Control is enabled and the user chooses to "
        "start the program using Run as administrator.  An elevated token is also used when an application is "
        "configured to always require elevation.\n\nType 3 is a limited token with administrative privileges "
        "removed and administrative groups disabled.  The limited token is used when User Account Control is "
        "enabled and the application does not require elevation."
    )


def m_4672(d, s):
    return (
        "Special privileges assigned to new logon.\n\n"
        "Subject:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n"
        f"\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        "Privileges:\t\t" + g(d, "PrivilegeList").replace("\t", "\n\t\t\t") + "\n\n"
        "This event is generated when special privileges are assigned to a new logon session, such as "
        "SeDebugPrivilege, SeTcbPrivilege, SeBackupPrivilege or SeImpersonatePrivilege. An unexpected account "
        "receiving a sensitive privilege is a strong privilege-escalation signal."
    )


def m_4648(d, s):
    return (
        "A logon was attempted using explicit credentials.\n\n"
        "Subject:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n"
        f"\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n"
        f"\tLogon GUID:\t\t{unknown(g(d,'LogonGuid'))}\n\n"
        "Account Whose Credentials Were Used:\n"
        f"\tAccount Name:\t\t{unknown(g(d,'TargetUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'TargetDomainName'))}\n"
        f"\tLogon GUID:\t\t{unknown(g(d,'TargetLogonGuid'))}\n\n"
        "Target Server:\n"
        f"\tTarget Server Name:\t{unknown(g(d,'TargetServerName'))}\n"
        f"\tAdditional Information:\t{unknown(g(d,'AdditionalInfo'))}\n\n"
        "Process Information:\n"
        f"\tProcess ID:\t\t{unknown(g(d,'ProcessId'))}\n"
        f"\tProcess Name:\t\t{unknown(g(d,'ProcessName'))}\n\n"
        "Network Information:\n"
        f"\tNetwork Address:\t\t{unknown(g(d,'IpAddress'))}\n"
        f"\tPort:\t\t\t{unknown(g(d,'IpPort'))}\n\n"
        "This event is generated when a process attempts to log on an account by explicitly specifying that "
        "account's credentials.  This most commonly occurs in batch-type configurations such as scheduled "
        "tasks, or when using the RUNAS command."
    )


def m_4662(d, s):
    return (
        "An operation was performed on an object.\n\n"
        "Subject:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n"
        f"\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        "Object:\n"
        f"\tObject Server:\t\t{unknown(g(d,'ObjectServer'))}\n"
        f"\tObject Type:\t\t{unknown(g(d,'ObjectType'))}\n"
        f"\tObject Name:\t\t{unknown(g(d,'ObjectName'))}\n"
        f"\tHandle ID:\t\t{unknown(g(d,'HandleId'))}\n\n"
        "Operation:\n"
        f"\tOperation Type:\t\t{unknown(g(d,'OperationType'))}\n"
        f"\tAccess Mask:\t\t{unknown(g(d,'AccessMask'))}\n"
        f"\tAccesses:\t\t{unknown(g(d,'AccessList'))}\n"
        f"\tProperties:\t\t{unknown(g(d,'Properties')).replace('{','\n\t\t\t\t').rstrip()}\n\n"
        "Additional Information:\n"
        f"\tParameter 1:\t\t{unknown(g(d,'AdditionalInfo'))}\n"
        f"\tParameter 2:\t\t{unknown(g(d,'AdditionalInfo2'))}\n\n"
        "Access mask 0x100 (Control Access) with the {1131f6aa-9c07-11d1-f79f-00c04fc2dcd2} "
        "(DS-Replication-Get-Changes) property is the classic DCSync signature."
    )


def m_4663(d, s):
    return (
        "An attempt was made to access an object.\n\n"
        "Subject:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n"
        f"\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        "Object:\n"
        f"\tObject Server:\t\t{unknown(g(d,'ObjectServer'))}\n"
        f"\tObject Type:\t\t{unknown(g(d,'ObjectType'))}\n"
        f"\tObject Name:\t\t{unknown(g(d,'ObjectName'))}\n"
        f"\tHandle ID:\t\t{unknown(g(d,'HandleId'))}\n"
        f"\tResource Attributes:\t{unknown(g(d,'ResourceAttributes'))}\n\n"
        "Process Information:\n"
        f"\tProcess ID:\t\t{unknown(g(d,'ProcessId'))}\n"
        f"\tProcess Name:\t\t{unknown(g(d,'ProcessName'))}\n\n"
        "Access Request Information:\n"
        f"\tAccesses:\t\t{unknown(g(d,'AccessList'))}\n"
        f"\tAccess Mask:\t\t{unknown(g(d,'AccessMask'))}\n\n"
        "Auditing object access requires a SACL on the object. For LSASS / browser credential stores this is "
        "the evidence trail left by credential dumping tools."
    )


def m_5145(d, s):
    return (
        "A network share object was checked to see whether client can be granted desired access.\n\n"
        "Subject:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n"
        f"\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        "Network Information:\n"
        f"\tNetwork Address:\t\t{unknown(g(d,'IpAddress'))}\n"
        f"\tPort:\t\t\t{unknown(g(d,'IpPort'))}\n\n"
        "Share Information:\n"
        f"\tShare Name:\t\t{unknown(g(d,'ShareName'))}\n"
        f"\tShare Path:\t\t{unknown(g(d,'ShareLocalPath'))}\n"
        f"\tRelative Target Name:\t{unknown(g(d,'RelativeTargetName'))}\n"
        f"\tAccess Request Information:\n"
        f"\tAccess Mask:\t\t{unknown(g(d,'AccessMask'))}\n"
        f"\tAccesses:\t\t{unknown(g(d,'AccessList')).replace('{','\n\t\t\t\t').rstrip()}\n\n"
        "The access check is for the SMB share and its underlying objects. Access to the IPC$ share with "
        "relative target svcctl / winreg / samr is the hallmark of remote service creation, remote registry "
        "and account enumeration."
    )


def m_5140(d, s):
    return (
        "A network share object was accessed.\n\n"
        f"Subject:\n\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        f"Network Information:\n\tObject Type:\t\t{unknown(g(d,'ObjectType'))}\n\tSource Address:\t\t{unknown(g(d,'IpAddress'))}\n"
        f"\tSource Port:\t\t{unknown(g(d,'IpPort'))}\n\nShare Information:\n\tShare Name:\t\t{unknown(g(d,'ShareName'))}\n"
        f"\tShare Path:\t\t{unknown(g(d,'ShareLocalPath'))}\n\tAccess Mask:\t\t{unknown(g(d,'AccessMask'))}\n"
    )


def m_5156(d, s):
    return (
        "The Windows Filtering Platform has allowed a connection.\n\n"
        f"Application Information:\n\tProcess ID:\t\t{unknown(g(d,'ProcessID','ProcessId'))}\n"
        f"\tApplication Name:\t{unknown(g(d,'Application'))}\n\n"
        f"Network Information:\n\tDirection:\t\t{'Inbound' if g(d,'Direction')=='%%14592' else 'Outbound'}\n"
        f"\tSource Address:\t\t{unknown(g(d,'SourceAddress'))}\n\tSource Port:\t\t{unknown(g(d,'SourcePort'))}\n"
        f"\tDestination Address:\t{unknown(g(d,'DestAddress'))}\n\tDestination Port:\t{unknown(g(d,'DestPort'))}\n"
        f"\tProtocol:\t\t{g(d,'Protocol')}\n\n"
        f"Filter Information:\n\tFilter Run-Time ID:\t{unknown(g(d,'FilterRTID'))}\n\tLayer Name:\t\t{unknown(g(d,'LayerName'))}\n"
        f"\tLayer Run-Time ID:\t{unknown(g(d,'LayerRTID'))}\n"
    )


def m_1102(d, s):
    return (
        "The audit log was cleared.\n\n"
        "Subject:\n"
        f"\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n"
        f"\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tDomain Name:\t\t{unknown(g(d,'SubjectDomainName'))}\n"
        f"\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        "Clearing the security log destroys the evidence an attacker just created. Correlate the Subject "
        "account with preceding logons and with the System log (Event ID 104) — both should be reviewed."
    )


def m_104(d, s):
    return (
        "The %1 log file was cleared.\n\n"
        f"Subject:\n\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        "A log being cleared is a classic anti-forensics action (T1070.001)."
    )


def m_4698(d, s):
    return (
        "A scheduled task was created.\n\n"
        f"Subject:\n\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        f"Task Information:\n\tTask Name:\t\t{unknown(g(d,'TaskName'))}\n\tTask Content:\t\t\n{g(d,'TaskContent','TaskContentNew')}\n\n"
        f"Process Creation Information:\n\tCreator Process Name:\t{unknown(g(d,'ProcessName'))}\n"
        f"\tProcess Command Line:\t{unknown(g(d,'CommandLine'))}\n"
    )


def m_4720(d, s):
    return (
        "A user account was created.\n\n"
        f"Subject:\n\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
        f"New Account:\n\tSecurity ID:\t\t{unknown(g(d,'TargetSid'))}\n\tAccount Name:\t\t{unknown(g(d,'TargetUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'TargetDomainName'))}\n\n"
        f"Attributes:\n\tSAM Account Name:\t{unknown(g(d,'SamAccountName'))}\n\tDisplay Name:\t\t{unknown(g(d,'DisplayName'))}\n"
        f"\tUser Principal Name:\t{unknown(g(d,'UserPrincipalName'))}\n\tHome Directory:\t\t{unknown(g(d,'HomeDirectory'))}\n"
        f"\tPrimary Group ID:\t{unknown(g(d,'PrimaryGroupId'))}\n\tAllowed To Delegate To:\t{unknown(g(d,'AllowedToDelegateTo'))}\n"
        f"\tOld UAC Value:\t\t{unknown(g(d,'OldUacValue'))}\n\tNew UAC Value:\t\t{unknown(g(d,'NewUacValue'))}\n"
        f"\tUser Account Control:\t{unknown(g(d,'UserAccountControl'))}\n\tUser Parameters:\t{unknown(g(d,'UserParameters'))}\n"
        f"\tSid History:\t\t{unknown(g(d,'SidHistory'))}\n\tLogon Hours:\t\t{unknown(g(d,'LogonHours'))}\n\n"
        f"Additional Information:\n\tPrivileges:\t\t{unknown(g(d,'PrivilegeList'))}\n"
    )


def _member(member_name):
    def f(d, s):
        return (
            "A member was added to a security-enabled group.\n\n"
            f"Subject:\n\tSecurity ID:\t\t{unknown(g(d,'SubjectUserSid'))}\n\tAccount Name:\t\t{unknown(g(d,'SubjectUserName'))}\n"
            f"\tAccount Domain:\t\t{unknown(g(d,'SubjectDomainName'))}\n\tLogon ID:\t\t{unknown(g(d,'SubjectLogonId'))}\n\n"
            f"Member:\n\tSecurity ID:\t\t{unknown(g(d,'MemberSid'))}\n\tAccount Name:\t\t{unknown(g(d,'MemberName'))}\n\n"
            f"Group:\n\tSecurity ID:\t\t{unknown(g(d,'TargetSid'))}\n\tGroup Name:\t\t{unknown(g(d,'TargetUserName'))}\n"
            f"\tGroup Domain:\t\t{unknown(g(d,'TargetDomainName'))}\n\n"
            f"Additional Information:\n\tPrivileges:\t\t{unknown(g(d,'PrivilegeList'))}\n"
        )
    return f


def m_4768(d, s):
    return (
        "A Kerberos authentication ticket (TGT) was requested.\n\n"
        f"Account Information:\n\tAccount Name:\t\t{unknown(g(d,'TargetUserName'))}\n"
        f"\tSupplied Realm Name:\t{unknown(g(d,'TargetDomainName'))}\n\tUser ID:\t\t{unknown(g(d,'TargetSid'))}\n\n"
        f"Service Information:\n\tService Name:\t\t{unknown(g(d,'ServiceName'))}\n\tService ID:\t\t{unknown(g(d,'ServiceSid'))}\n\n"
        f"Network Information:\n\tClient Address:\t\t{unknown(g(d,'IpAddress'))}\n\tClient Port:\t\t{unknown(g(d,'IpPort'))}\n\n"
        f"Additional Information:\n\tTicket Options:\t\t{unknown(g(d,'TicketOptions'))}\n"
        f"\tResult Code:\t\t{unknown(g(d,'Status'))}\n\tTicket Encryption Type:\t{unknown(g(d,'TicketEncryptionType'))}\n"
        f"\tPre-Authentication Type:\t{unknown(g(d,'PreAuthType'))}\n\n"
        "Ticket Encryption Type 0x17 (RC4-HMAC) with Pre-Auth Type 0 is a Kerberoasting / AS-REP roasting "
        "red flag."
    )


def m_4769(d, s):
    return (
        "A Kerberos service ticket was requested.\n\n"
        f"Account Information:\n\tAccount Name:\t\t{unknown(g(d,'TargetUserName'))}\n"
        f"\tAccount Domain:\t\t{unknown(g(d,'TargetDomainName'))}\n\tLogon GUID:\t\t{unknown(g(d,'LogonGuid'))}\n\n"
        f"Service Information:\n\tService Name:\t\t{unknown(g(d,'ServiceName'))}\n\tService ID:\t\t{unknown(g(d,'ServiceSid'))}\n\n"
        f"Network Information:\n\tClient Address:\t\t{unknown(g(d,'IpAddress'))}\n\tClient Port:\t\t{unknown(g(d,'IpPort'))}\n\n"
        f"Additional Information:\n\tTicket Options:\t\t{unknown(g(d,'TicketOptions'))}\n"
        f"\tTicket Encryption Type:\t{unknown(g(d,'TicketEncryptionType'))}\n\tStatus:\t\t\t{unknown(g(d,'Status'))}\n\n"
        "Many 4769 for different service names from one client in a short window = Kerberoasting."
    )


SECURITY_MAP = {
    4624: m_4624, 4625: m_4625, 4627: lambda d, s: "An account was successfully logged on (group membership).\n\n" + m_4624(d, s),
    4634: lambda d, s: "An account was logged off.\n\nSubject:\n\tSecurity ID:\t\t%s\n\tAccount Name:\t\t%s\n\tAccount Domain:\t\t%s\n\tLogon ID:\t\t%s\n\nLogon Type:\t\t%s\n\nThis event is generated when a logon session is destroyed. It may be positively correlated with a logon event using the Logon ID value." % (
        unknown(g(d, 'TargetUserSid')), unknown(g(d, 'TargetUserName')), unknown(g(d, 'TargetDomainName')),
        unknown(g(d, 'TargetLogonId')), unknown(g(d, 'LogonType'))),
    4647: lambda d, s: "User initiated logoff:\n\nSubject:\n\tSecurity ID:\t\t%s\n\tAccount Name:\t\t%s\n\tAccount Domain:\t\t%s\n\tLogon ID:\t\t%s\n\nThis event is generated when a logoff is initiated." % (
        unknown(g(d, 'SubjectUserSid')), unknown(g(d, 'SubjectUserName')), unknown(g(d, 'SubjectDomainName')), unknown(g(d, 'SubjectLogonId'))),
    4648: m_4648, 4662: m_4662, 4663: m_4663, 4672: m_4672, 4673: lambda d, s: "A privileged service was called.\n\nService:\n\tServer:\t\t%s\n\tService Name:\t%s\n\nProcess:\n\tProcess ID:\t%s\n\tProcess Name:\t%s\n\nService Request Information:\n\tPrivileges:\t%s" % (
        unknown(g(d, 'ObjectServer')), unknown(g(d, 'Service' or 'ServiceName')), unknown(g(d, 'ProcessId')), unknown(g(d, 'ProcessName')), unknown(g(d, 'PrivilegeList'))),
    4688: m_4688, 4689: lambda d, s: "A process has exited.\n\nProcess Information:\n\tProcess ID:\t%s\n\tProcess Name:\t%s\n\tExit Status:\t%s" % (
        unknown(g(d, 'ProcessId')), unknown(g(d, 'ProcessName')), unknown(g(d, 'Status'))),
    4697: lambda d, s: "A service was installed in the system.\n\nService Name:\t%s\nService File Name:\t%s\nService Type:\t%s\nService Start Type:\t%s\nService Account:\t%s" % (
        unknown(g(d, 'ServiceName')), unknown(g(d, 'ImagePath')), unknown(g(d, 'ServiceType')), unknown(g(d, 'StartType')), unknown(g(d, 'AccountName'))),
    4698: m_4698, 4699: lambda d, s: "A scheduled task was deleted.\n\nTask Name:\t%s\nSubject:\n\tAccount Name:\t%s" % (
        unknown(g(d, 'TaskName')), unknown(g(d, 'SubjectUserName'))),
    4702: lambda d, s: "A scheduled task was updated.\n\nSubject:\n\tAccount Name:\t\t%s\n\tLogon ID:\t\t%s\n\nTask Information:\n\tTask Name:\t\t%s\n\tTask Content:\t\t\n%s" % (
        unknown(g(d, 'SubjectUserName')), unknown(g(d, 'SubjectLogonId')), unknown(g(d, 'TaskName')), g(d, 'TaskContentNew', 'TaskContent')),
    4720: m_4720, 4722: lambda d, s: "A user account was enabled.\n\nTarget Account:\n\tAccount Name:\t%s\n\tAccount Domain:\t%s\n\nSubject:\n\tAccount Name:\t%s" % (
        unknown(g(d, 'TargetUserName')), unknown(g(d, 'TargetDomainName')), unknown(g(d, 'SubjectUserName'))),
    4724: lambda d, s: "An attempt was made to reset an account's password.\n\nSubject:\n\tAccount Name:\t\t%s\n\tLogon ID:\t\t%s\n\nTarget Account:\n\tAccount Name:\t\t%s\n\tAccount Domain:\t\t%s" % (
        unknown(g(d, 'SubjectUserName')), unknown(g(d, 'SubjectLogonId')), unknown(g(d, 'TargetUserName')), unknown(g(d, 'TargetDomainName'))),
    4725: lambda d, s: "A user account was disabled.\n\nTarget Account:\n\tAccount Name:\t%s" % unknown(g(d, 'TargetUserName')),
    4726: lambda d, s: "A user account was deleted.\n\nTarget Account:\n\tAccount Name:\t%s" % unknown(g(d, 'TargetUserName')),
    4728: _member(''),
    4732: _member(''),
    4756: _member(''),
    4738: lambda d, s: "A user account was changed.\n\nSubject:\n\tAccount Name:\t\t%s\n\nTarget Account:\n\tAccount Name:\t\t%s\n\tAccount Domain:\t\t%s\n\nChanged Attributes:\n\tSAM Account Name:\t%s\n\tDisplay Name:\t\t%s\n\tUser Principal Name:\t%s\n\tHome Directory:\t\t%s\n\tOld UAC Value:\t\t%s\n\tNew UAC Value:\t\t%s\n\tSid History:\t\t%s\n\tUser Account Control:\t%s" % (
        unknown(g(d, 'SubjectUserName')), unknown(g(d, 'TargetUserName')), unknown(g(d, 'TargetDomainName')),
        unknown(g(d, 'SamAccountName')), unknown(g(d, 'DisplayName')), unknown(g(d, 'UserPrincipalName')),
        unknown(g(d, 'HomeDirectory')), unknown(g(d, 'OldUacValue')), unknown(g(d, 'NewUacValue')),
        unknown(g(d, 'SidHistory')), unknown(g(d, 'UserAccountControl'))),
    4742: lambda d, s: "A computer account was changed.\n\nTarget Account:\n\tAccount Name:\t\t%s\n\tAccount Domain:\t\t%s\n\nChanged Attributes:\n\tSAM Account Name:\t%s\n\tDNS Host Name:\t\t%s\n\tService Principal Names:\t%s\n\tUser Account Control:\t%s\n\nSubject:\n\tAccount Name:\t\t%s" % (
        unknown(g(d, 'TargetUserName')), unknown(g(d, 'TargetDomainName')), unknown(g(d, 'SamAccountName')),
        unknown(g(d, 'DnsHostName')), unknown(g(d, 'ServicePrincipalNames')), unknown(g(d, 'UserAccountControl')),
        unknown(g(d, 'SubjectUserName'))),
    4765: lambda d, s: "SID History was added to an account.\n\nTarget Account:\n\tAccount Name:\t%s\n\tAccount Domain:\t%s\n\tSID List:\t%s" % (
        unknown(g(d, 'TargetUserName')), unknown(g(d, 'TargetDomainName')), unknown(g(d, 'SidList'))),
    4768: m_4768, 4769: m_4769, 4771: lambda d, s: "Kerberos pre-authentication failed.\n\nAccount Information:\n\tAccount Name:\t\t%s\n\tService Name:\t\tkrbtgt/%s\n\nNetwork Information:\n\tClient Address:\t\t%s\n\nAdditional Information:\n\tFailure Code:\t\t%s" % (
        unknown(g(d, 'TargetUserName')), unknown(g(d, 'TargetDomainName')), unknown(g(d, 'IpAddress')), unknown(g(d, 'Status'))),
    4776: lambda d, s: "The computer attempted to validate the credentials for an account.\n\nAuthentication Package:\t%s\nLogon Account:\t\t%s\nSource Workstation:\t%s\nError Code:\t\t%s" % (
        unknown(g(d, 'AuthenticationPackageName')), unknown(g(d, 'TargetUserName')), unknown(g(d, 'Workstation')), unknown(g(d, 'Status'))),
    1102: m_1102, 4907: lambda d, s: "Auditing settings on object were changed.\n\nObject:\n\tObject Name:\t\t%s\n\tObject Type:\t\t%s\n\nProcess:\n\tProcess Name:\t%s\n\nAuditing Settings:\n\tOriginal Security Descriptor:\t%s\n\tNew Security Descriptor:\t%s" % (
        unknown(g(d, 'ObjectName')), unknown(g(d, 'ObjectType')), unknown(g(d, 'ProcessName')),
        g(d, 'OriginalSecurityDescriptor'), g(d, 'NewSecurityDescriptor')),
    5140: m_5140, 5142: lambda d, s: "A network share object was added.\n\nSubject:\n\tAccount Name:\t\t%s\n\tAccount Domain:\t\t%s\n\tLogon ID:\t\t%s\n\nShare Information:\n\tShare Name:\t\t%s\n\tShare Path:\t\t%s" % (
        unknown(g(d, 'SubjectUserName')), unknown(g(d, 'SubjectDomainName')), unknown(g(d, 'SubjectLogonId')),
        unknown(g(d, 'ShareName')), unknown(g(d, 'ShareLocalPath'))),
    5145: m_5145, 5156: m_5156, 5158: lambda d, s: "The Windows Filtering Platform has permitted a bind to a local port.\n\nApplication Information:\n\tProcess ID:\t\t%s\n\tApplication Name:\t%s\n\nNetwork Information:\n\tSource Address:\t\t%s\n\tSource Port:\t\t%s\n\tProtocol:\t\t%s" % (
        unknown(g(d, 'ProcessID')), unknown(g(d, 'Application')), unknown(g(d, 'SourceAddress')),
        unknown(g(d, 'SourcePort')), unknown(g(d, 'Protocol'))),
    4798: lambda d, s: "A user's local group membership was enumerated.\n\nSubject:\n\tAccount Name:\t\t%s\n\tAccount Domain:\t\t%s\n\tLogon ID:\t\t%s\n\nTarget Account:\n\tAccount Name:\t\t%s" % (
        unknown(g(d, 'TargetUserName')), unknown(g(d, 'TargetDomainName')), unknown(g(d, 'SubjectLogonId')),
        unknown(g(d, 'SubjectUserName'))),
    4799: lambda d, s: "A security-enabled local group membership was enumerated.\n\nSubject:\n\tAccount Name:\t\t%s\n\tAccount Domain:\t\t%s\n\tLogon ID:\t\t%s\n\nGroup:\n\tGroup Name:\t\t%s\n\tGroup Domain:\t\t%s" % (
        unknown(g(d, 'SubjectUserName')), unknown(g(d, 'SubjectDomainName')), unknown(g(d, 'SubjectLogonId')),
        unknown(g(d, 'TargetUserName')), unknown(g(d, 'TargetDomainName'))),
    4661: lambda d, s: "A handle to an object was requested.\n\nSubject:\n\tAccount Name:\t\t%s\n\tLogon ID:\t\t%s\n\nObject:\n\tObject Server:\t\t%s\n\tObject Type:\t\t%s\n\tObject Name:\t\t%s\n\nAccess Request Information:\n\tAccesses:\t\t%s\n\tAccess Mask:\t\t%s" % (
        unknown(g(d, 'SubjectUserName')), unknown(g(d, 'SubjectLogonId')), unknown(g(d, 'ObjectServer')),
        unknown(g(d, 'ObjectType')), unknown(g(d, 'ObjectName')), unknown(g(d, 'AccessList')), unknown(g(d, 'AccessMask'))),
    4656: lambda d, s: "A handle to an object was requested.\n\nObject:\n\tObject Name:\t\t%s\n\tObject Type:\t\t%s\n\nProcess:\n\tProcess Name:\t%s\n\nAccess Request Information:\n\tAccesses:\t\t%s" % (
        unknown(g(d, 'ObjectName')), unknown(g(d, 'ObjectType')), unknown(g(d, 'ProcessName')), unknown(g(d, 'AccessList'))),
}


# ---------------------------------------------------------------- Sysmon

SYSMON_TITLES = {
    1: "Process Create", 2: "File creation time changed", 3: "Network connection detected",
    4: "Sysmon config state changed", 5: "Process terminated", 6: "Driver loaded", 7: "Image loaded",
    8: "CreateRemoteThread detected", 9: "RawAccessRead detected", 10: "Process accessed",
    11: "File created", 12: "Registry object added or deleted", 13: "Registry value set",
    14: "Registry object renamed", 15: "File stream created", 16: "Sysmon config change",
    17: "Pipe created", 18: "Pipe connected", 19: "WmiEventFilter activity detected",
    20: "WmiEventConsumer activity detected", 21: "WmiEventConsumerToFilter activity detected",
    22: "DNS query", 23: "File deleted", 24: "Clipboard change", 25: "Process tampering",
    26: "File delete logged", 27: "File block executed", 28: "File block shredded",
}

SYSMON_FIELD_ORDER = {
    1: ["RuleName", "UtcTime", "ProcessGuid", "ProcessId", "Image", "FileVersion", "Description", "Product",
        "Company", "OriginalFileName", "CommandLine", "CurrentDirectory", "User", "LogonGuid", "LogonId",
        "TerminalSessionId", "IntegrityLevel", "Hashes", "ParentProcessGuid", "ParentProcessId", "ParentImage",
        "ParentCommandLine", "ParentUser"],
    2: ["RuleName", "UtcTime", "ProcessGuid", "ProcessId", "Image", "TargetFilename", "CreationUtcTime",
        "PreviousCreationUtcTime", "User"],
    3: ["RuleName", "UtcTime", "ProcessGuid", "ProcessId", "Image", "User", "Protocol", "Initiated",
        "SourceIsIpv6", "SourceIp", "SourceHostname", "SourcePort", "SourcePortName", "DestinationIsIpv6",
        "DestinationIp", "DestinationHostname", "DestinationPort", "DestinationPortName"],
    5: ["RuleName", "UtcTime", "ProcessGuid", "ProcessId", "Image", "User"],
    6: ["RuleName", "UtcTime", "ImageLoaded", "Hashes", "Signed", "Signature", "SignatureStatus"],
    7: ["RuleName", "UtcTime", "ProcessGuid", "ProcessId", "Image", "ImageLoaded", "FileVersion", "Description",
        "Product", "Company", "OriginalFileName", "Hashes", "Signed", "Signature", "SignatureStatus", "User"],
    8: ["RuleName", "UtcTime", "SourceProcessGuid", "SourceProcessId", "SourceImage", "TargetProcessGuid",
        "TargetProcessId", "TargetImage", "NewThreadId", "StartAddress", "StartModule", "StartFunction",
        "SourceUser", "TargetUser"],
    9: ["RuleName", "UtcTime", "ProcessGuid", "ProcessId", "Image", "Device", "User"],
    10: ["RuleName", "UtcTime", "SourceProcessGUID", "SourceProcessId", "SourceThreadId", "SourceImage",
         "TargetProcessGUID", "TargetProcessId", "TargetImage", "GrantedAccess", "CallTrace", "SourceUser",
         "TargetUser"],
    11: ["RuleName", "UtcTime", "ProcessGuid", "ProcessId", "Image", "TargetFilename", "CreationUtcTime", "User"],
    12: ["RuleName", "EventType", "UtcTime", "ProcessGuid", "ProcessId", "Image", "TargetObject", "Details", "User"],
    13: ["RuleName", "EventType", "UtcTime", "ProcessGuid", "ProcessId", "Image", "TargetObject", "Details", "User"],
    14: ["RuleName", "EventType", "UtcTime", "ProcessGuid", "ProcessId", "Image", "TargetObject", "NewName", "User"],
    15: ["RuleName", "UtcTime", "ProcessGuid", "ProcessId", "Image", "TargetFilename", "CreationUtcTime", "Hash", "Contents", "User"],
    17: ["RuleName", "EventType", "UtcTime", "ProcessGuid", "ProcessId", "PipeName", "Image", "User"],
    18: ["RuleName", "EventType", "UtcTime", "ProcessGuid", "ProcessId", "PipeName", "Image", "User"],
    19: ["RuleName", "EventType", "UtcTime", "Operation", "User", "EventNamespace", "Name", "Query"],
    20: ["RuleName", "EventType", "UtcTime", "Operation", "User", "Name", "Type", "Destination"],
    21: ["RuleName", "EventType", "UtcTime", "Operation", "User", "Consumer", "Filter"],
    22: ["RuleName", "UtcTime", "ProcessGuid", "ProcessId", "QueryName", "QueryStatus", "QueryResults", "Image", "User"],
    23: ["RuleName", "UtcTime", "ProcessGuid", "ProcessId", "User", "Image", "TargetFilename", "Hashes", "IsExecutable", "Archived"],
    25: ["RuleName", "UtcTime", "ProcessGuid", "ProcessId", "Image", "Type", "User"],
}


def m_sysmon(eid, d, s):
    title = SYSMON_TITLES.get(eid, f"Event {eid}")
    order = SYSMON_FIELD_ORDER.get(eid, [])
    lines = [f"{title}:"]
    seen = set()
    for k in order:
        if k in d:
            seen.add(k)
            lines.append(f"{k}: {d[k] if str(d[k]).strip() else '-'}")
    for k, v in d.items():
        if k not in seen and k not in ("#attributes",):
            lines.append(f"{k}: {v if str(v).strip() else '-'}")
    return "\n".join(lines)


# ---------------------------------------------------------------- System / others

def m_7045(d, s):
    return (
        "A service was installed in the system.\n\n"
        f"Service Name:  {g(d,'ServiceName')}\n"
        f"Service File Name:  {g(d,'ImagePath')}\n"
        f"Service Type:  {g(d,'ServiceType')}\n"
        f"Service Start Type:  {g(d,'StartType')}\n"
        f"Service Account:  {unknown(g(d,'AccountName'))}\n"
    )


def m_7036(d, s):
    return f"The {g(d,'param1')} service entered the {g(d,'param2')} state."


def m_7040(d, s):
    return (
        f"Background intelligent transfer service start type changed.\n\n"
        f"Service Name: {g(d,'param1')}\nService Start Type: {g(d,'param2')}"
    )


def m_1149(d, s):
    return (
        "The user %1 has connected and authenticated successfully.\n\n"
        f"User:\t\t{unknown(g(d,'User','Param1','username'))}\n"
        f"Domain:\t\t{unknown(g(d,'Domain','Param2'))}\n"
        f"Source Network Address:\t{unknown(g(d,'SourceNetworkAddress','Param3'))}\n\n"
        "Event 1149 proves an RDP authentication succeeded even when no 4624 LogonType 10 is present. A burst "
        "of 1149 events in a short window with reconnecting sessions is the signature of RDP tunnelling "
        "(T1572)."
    )


def m_1155(d, s):
    return "The Remote Desktop license report has been generated for %1."


def m_1136(d, s):
    return "None of the logon servers were available: %1"


def m_258(d, s):
    return "A certificate was successfully added to the Remote Desktop Store. Thumbprint: %1"


def m_261(d, s):
    return "Listener RDP-Tcp received a connection."


def m_rdp104(d, s):
    return (
        "The client time zone redirection is set.\n\n"
        f"Timezone Bias Hour: {unknown(g(d,'TimezoneBiasHour','param1'))}\n"
        f"Client IP: {unknown(g(d,'ClientIP'))}\n\n"
        "RdpCoreTS 104 records the RDP client's time zone bias — useful to geolocate the client and to link "
        "sessions even when the Security log is quiet."
    )


def m_4104(d, s):
    return (
        "Creating Scriptblock text (%1 of %2):\n\n"
        f"{g(d,'ScriptBlockText','Payload')}\n\n"
        "ScriptBlock ID:\t" + unknown(g(d, "ScriptBlockId")) + "\n"
        f"\tPath:\t\t{unknown(g(d,'Path'))}"
    ).replace("%1", unknown(g(d, "MessageNumber"))).replace("%2", unknown(g(d, "MessageTotal")))


def m_bits(eid, d, s):
    if eid == 3:
        return "The BITS service created a new transfer job.\n\n" + "\n".join(
            f"{k}: {v}" for k, v in d.items() if k not in ("#attributes",))
    if eid in (59, 60):
        return ("BITS started/completed a transfer job.\n\n" + "\n".join(
            f"{k}: {v}" for k, v in d.items() if k not in ("#attributes",)))
    if eid in (4,):
        return "The BITS service created a new transfer job with a notification command line.\n\n" + "\n".join(
            f"{k}: {v}" for k, v in d.items() if k not in ("#attributes",))
    return None


def m_defender(eid, d, s):
    name = g(d, "Threat Name", "ThreatName")
    if eid == 1116:
        return (f"Malware and other potentially unwanted software detected.\n\n"
                f"Name: {name}\nID: {g(d,'ThreatID')}\nSeverity: {g(d,'Severity Name','Severity')}\n"
                f"Category: {g(d,'Category Name','Category')}\nPath: {g(d,'Path')}\n"
                f"Detection Origin: {g(d,'Detection Origin')}\nProcess Name: {g(d,'Process Name')}")
    if eid == 1117:
        return (f"Malware and other potentially unwanted software remediated.\n\n"
                f"Name: {name}\nID: {g(d,'ThreatID')}\nSeverity: {g(d,'Severity Name','Severity')}\n"
                f"Action: {g(d,'Action Name','Action')}\nPath: {g(d,'Path')}")
    return None


def m_mssql(eid, d, s):
    if eid == 18456:
        return ("Login failed for user '%s'. Reason: %s [CLIENT: %s]" % (
            g(d, "User", "TargetUserName"), g(d, "State", "message"), g(d, "Client", "IpAddress")))
    return None


def m_appexp500(d, s):
    return "Program Compatibility Assistant / Program Telemetry recorded: %s" % g(d, "Data", "FileName", default="")


def m_10016(d, s):
    return (
        "The application-specific permission settings do not grant Local Activation permission for the COM "
        "Server application with CLSID\n%s\n and APPID \n%s\n to the user %s\\%s SID (%s) from address %s. This "
        "security permission can be modified using the Component Services administrative tool." % (
            g(d, "param1", "CLSID"), g(d, "param2", "APPID"), g(d, "param3"), g(d, "param4"), g(d, "param5"),
            g(d, "param6"))
    )


# ---------------------------------------------------------------- EventData normalisation
_POS_RE = re.compile(r"^Data(\d*)$")


def _scalar(v):
    """A value coming from an unnamed <Data> element can arrive as a list,
    a {'#text': [...]} dict, or a JSON / Python-repr *string* of either.
    pyevtx likes all three depending on the file, so unwrap them."""
    if isinstance(v, (list, tuple)):
        return [_scalar(x) for x in v]
    if isinstance(v, dict):
        if "#text" in v:
            return _scalar(v["#text"])
        return ""
    if isinstance(v, str):
        t = v.strip()
        if len(t) > 1 and t[0] in "[{" and t[-1] in "]}":
            import ast
            import json as _json
            for loader in (_json.loads, ast.literal_eval):
                try:
                    return _scalar(loader(t))
                except Exception:
                    pass
        return v
    return v if v is not None else ""


def norm_eventdata(data):
    """Flatten unnamed <Data> arrays into Data, Data2, Data3, ... so no raw JSON like
    {"#text": [...]} ever reaches the UI. Named EventData fields are left untouched."""
    if not isinstance(data, dict) or not data:
        return data or {}
    out = {}
    pos = []
    for k, v in data.items():
        if k == "#attributes":
            continue
        if isinstance(v, dict):
            nm = (v.get("#attributes") or {}).get("Name") if isinstance(v.get("#attributes"), dict) else None
            if nm:
                out[str(nm)] = str(v.get("#text", ""))
                continue
        val = _scalar(v)
        if isinstance(val, list):
            pos.extend("" if x is None else str(x) for x in val)
        else:
            out[k] = "" if val is None else str(val)
    if not pos:
        return out
    merged = {}
    for i, v in enumerate(pos):
        merged["Data" if i == 0 else "Data%d" % (i + 1)] = v
    for k, v in out.items():
        if not _POS_RE.match(k):
            merged[k] = v
    return merged


# ---------------------------------------------------------------- Event Viewer fallback text
def fallback(eid, prov, data):
    """What the real Event Viewer shows when the provider's message table is missing:
    the standard disclaimer + the insert strings, one per line (never raw JSON)."""
    d = norm_eventdata(data or {})
    lines = []
    for k, v in d.items():
        if k in ("Binary", "#attributes") or v == "":
            continue
        lines.append(v if _POS_RE.match(k) else "%s: %s" % (k, v))
    body = "\n".join(lines)
    txt = (
        "The description for Event ID %s from source %s cannot be found. "
        "Either the component that raises this event is not installed on your local computer "
        "or the installation is corrupted. You can install or repair the component on the local computer.\n\n"
        "If the event originated on another computer, the display information had to be saved with the event.\n\n"
        "The following information was included with the event:\n\n%s" % (eid, prov or "unknown", body)
    )
    if body:
        txt += "\n\nThe message resource is present but the message was not found in the message table"
    return txt.strip()


def fill_placeholders(txt, data):
    """Windows leaves %1..%n in templates and substitutes EventData in order."""
    d = data or {}
    if "%" not in txt or not d:
        return txt
    vals = [str(v) for k, v in d.items() if k != "#attributes"]
    if not vals:
        return txt
    for i, v in enumerate(vals[:9], 1):
        txt = txt.replace("%%%d" % i, v)
    return txt


def _build(eid, prov, chan, data, sysinfo):
    d = norm_eventdata(data)
    s = sysinfo or {}
    try:
        if "Sysmon" in (prov or ""):
            return m_sysmon(eid, d, s)
        if chan == "Security" and eid in SECURITY_MAP:
            return SECURITY_MAP[eid](d, s)
        if eid == 7045:
            return m_7045(d, s)
        if eid == 7036:
            return m_7036(d, s)
        if eid == 104 and chan == "System":
            cmd = g(d, "param1")
            if "log" in cmd.lower():
                return m_104(d, s)
            return f"The {cmd} log file was cleared."
        if eid == 1149:
            return m_1149(d, s)
        if eid == 1155:
            return m_1155(d, s)
        if eid == 1136:
            return m_1136(d, s)
        if eid == 258:
            return m_258(d, s)
        if eid == 261:
            return m_261(d, s)
        if eid == 104 and "RdpCoreTS" in (prov or ""):
            return m_rdp104(d, s)
        if eid in (131, 168) and "RdpCoreTS" in (prov or ""):
            return "RDP transport/multitransport event %d.\n\n%s" % (
                eid, "\n".join(f"{k}: {v}" for k, v in d.items() if k != "#attributes"))
        if eid == 4104:
            return m_4104(d, s)
        if "PowerShell" in (prov or "") and eid in (400, 403, 600, 800):
            msg = g(d, "Message", "Data", "MessageNumber")
            return f"PowerShell engine event {eid} ({prov}):\n\n{msg if msg else ''}\n\n" + "\n".join(
                f"{k}: {v}" for k, v in d.items() if k not in ("#attributes", "Message", "Data"))
        if "Bits" in (prov or ""):
            r = m_bits(eid, d, s)
            if r:
                return r
        if "Defender" in (prov or "") and eid in (1116, 1117):
            r = m_defender(eid, d, s)
            if r:
                return r
        if eid == 18456:
            r = m_mssql(eid, d, s)
            if r:
                return r
        if eid == 10016:
            return m_10016(d, s)
        if "Application-Experience" in (prov or "") and eid >= 500:
            return m_appexp500(d, s)
    except Exception:
        pass
    # no template for this provider/Event ID -> build() emits the Windows-style text
    return None


def xml_for(ev):
    """Reconstruct a readable Event XML for the Details tab."""
    from xml.sax.saxutils import escape
    sysinfo = ev.get("sys", {})
    parts = [
        '<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">',
        "  <System>",
        f'    <Provider Name="{escape(str(ev.get("prov","")))}"/>',
        f"    <EventID>{ev.get('eid')}</EventID>",
        f"    <Version>{sysinfo.get('version') or '0'}</Version>",
        f"    <Level>{ev.get('lvl')}</Level>",
        f"    <Task>{sysinfo.get('task',0)}</Task>",
        f"    <Opcode>{sysinfo.get('opcode',0)}</Opcode>",
        f'    <Keywords>{escape(str(ev.get("kw","")))}</Keywords>',
        f'    <TimeCreated SystemTime="{ev.get("t","")}"/>',
        f"    <EventRecordID>{ev.get('rid')}</EventRecordID>",
        "    <Correlation/>",
        f"    <Execution ProcessID=\"{sysinfo.get('pid','')}\" ThreadID=\"{sysinfo.get('tid','')}\"/>",
        f'    <Channel>{escape(str(ev.get("chan","")))}</Channel>',
        f"    <Computer>{escape(str(ev.get('computer','')))}</Computer>",
        f'    <Security UserID="{escape(str(sysinfo.get("uid") or ""))}"/>',
        "  </System>",
        "  <EventData>",
    ]
    for k, v in norm_eventdata(ev.get("data") or {}).items():
        if _POS_RE.match(str(k)):
            parts.append(f"    <Data>{escape(str(v))}</Data>")
        else:
            parts.append(f'    <Data Name="{escape(str(k))}">{escape(str(v))}</Data>')
    parts += ["  </EventData>", "</Event>"]
    return "\r\n".join(parts)


def build(eid, prov, chan, data, sysinfo):
    d = norm_eventdata(data)
    txt = _build(eid, prov, chan, d, sysinfo) or ""
    txt = fill_placeholders(txt, d)
    if txt.strip():
        return txt
    return fallback(eid, prov, d)
