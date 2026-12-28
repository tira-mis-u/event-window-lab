"""Chạy thử engine PowerShell của lab trên vài câu lệnh mẫu.

Không cần trình duyệt: gọi thẳng server.powershell với STORE của dataset, in ra
kết quả từng lệnh để soát parser. Dùng khi sửa parser, không dùng để chấm điểm.
"""
import sys, time
sys.path.insert(0, '/home/user/lab')
from server.store import STORE
from server import powershell as ps

ctx = ps.PSContext(STORE, [])
tests = [
    'Get-WinEvent -LogName Security -Oldest -MaxEvents 5 | ft TimeCreated,Id,TargetUserName',
    'Get-WinEvent -Path "Execution/exec_sysmon_1_11_lolbin_rundll32_zipfldr_RouteTheCall.evtx" -Oldest | Select-Object -First 2 TimeCreated,Id,Image,CommandLine',
    'Get-WinEvent -Path "Persistence/sysmon_20_21_1_CommandLineEventConsumer.evtx" -Oldest | ? { $_.CommandLine -like "*CommandLineEventConsumer*" } | fl TimeCreated,Id,CommandLine',
    '$x = Get-WinEvent -Path "Credential Access/CA_DCSync_4662.evtx" -Oldest; $x | Group-Object Id | ft Count,Name',
    'Get-WinEvent -Path "Defense Evasion/DE_1102_security_log_cleared.evtx" -Oldest | ? { $_.Id -eq 1102 } | fl TimeCreated,Id,Message',
    'Get-WinEvent -FilterXPath "*[System[EventID=7045]]" -Oldest | ft TimeCreated,Id,ServiceName,ImagePath',
    'Get-WinEvent -Path "Discovery/*.evtx" -Oldest | Group-Object LogName | ft Count,Name',
]
for cmd in tests:
    print('PS>', cmd, flush=True)
    t0 = time.time()
    try:
        for b in ps.run_line(ctx, cmd):
            print(str(b)[:700], flush=True)
    except Exception as ex:
        print('EXC', type(ex).__name__, ex)
    print('  (%.2fs)' % (time.time() - t0), flush=True)
