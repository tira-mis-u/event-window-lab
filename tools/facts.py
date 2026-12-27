"""Dump the facts we need to author verified mission questions."""
import sys, json, collections
sys.path.insert(0, '/home/user/lab')
from server.store import STORE

FILES = sys.argv[1:]

KEEP = ('Image', 'CommandLine', 'ParentImage', 'ParentCommandLine', 'TargetImage', 'SourceImage',
        'GrantedAccess', 'ImageLoaded', 'TargetObject', 'Details', 'TargetFilename', 'ServiceName',
        'ImagePath', 'ServiceStartType', 'AccountName', 'SubjectUserName', 'TargetUserName', 'MemberName',
        'IpAddress', 'SourceIp', 'DestinationIp', 'Destination', 'DestinationHostname', 'DestinationPort',
        'QueryName', 'PipeName', 'RelativeTargetName', 'ShareName', 'EventType', 'ScriptBlockText',
        'LogonType', 'WorkstationName', 'ProcessName', 'NewProcessName', 'Name', 'Consumer', 'Filter',
        'StartType', 'Hashes', 'TaskName', 'Status', 'SubStatus', 'TicketEncryptionType', 'ServiceName',
        'ObjectName', 'Properties', 'AccessList', 'AccessMask', 'CallTrace', 'User', 'param1', 'param2')

for path in FILES:
    ids = STORE.resolve(path)
    if not ids:
        print('!!! NOT FOUND', path)
        continue
    f = STORE.by_id[ids[0]]
    evs = STORE.events(ids[0])
    print('=' * 100)
    print('FILE:', f['path'], '| events:', len(evs), '| channels:', dict(f['channels']))
    hist = collections.Counter(e['Id'] for e in evs)
    print('EID hist:', dict(sorted(hist.items(), key=lambda x: -x[1])))
    # per event id: show 2 representative events with interesting fields
    shown = collections.Counter()
    for e in evs:
        eid = e['Id']
        if shown[eid] >= 2:
            continue
        shown[eid] += 1
        d = {k: v for k, v in (e['data'] or {}).items() if k in KEEP and str(v).strip()}
        # trim long values
        d = {k: (str(v)[:160] + ('…' if len(str(v)) > 160 else '')) for k, v in d.items()}
        print(f'  [{eid}] {e["ProviderName"]} {e["LogName"]} :: {json.dumps(d, ensure_ascii=False)}')
