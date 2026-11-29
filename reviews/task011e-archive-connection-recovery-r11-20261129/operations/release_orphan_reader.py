"""Stop only the positively identified old R10 file-transfer helper, no models."""
import json
from pathlib import Path
import sys
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic

CODE=r'''
import hashlib,json,os,pathlib,signal,time
pid=302609;p=pathlib.Path('/proc')/str(pid)
expected='/root/rivermind-data/GAMECAM_TASK011E_STORAGE_RESUME_20261129_R10_4de852fee4b94b43bd7ddc245c542fcc/repo/experiments/TASK011E'
cmd=(p/'cmdline').read_bytes();start=(p/'stat').read_text().split()[21]
assert cmd.startswith(b'/usr/bin/python3\x00-B\x00-u\x00-c\x00')
assert expected.encode() in cmd and b'from archive_contract import safe_source' in cmd
assert b'local_ba_000007.pt.gcz' in cmd and b'sys.stdout.buffer.write' in cmd
assert not any(x in cmd for x in (b'native_driver',b'orchestrator',b'import torch',b'CUDA'))
age=time.clock_gettime(time.CLOCK_BOOTTIME)-int(start)/os.sysconf('SC_CLK_TCK');assert age>900
assert (p/'stat').read_text().split()[21]==start
row=dict(pid=pid,proc_start_ticks=start,age_seconds=age,command_sha256=hashlib.sha256(cmd).hexdigest(),
 action='SIGTERM_EXACT_STALE_ARCHIVE_FILE_READER',research_process_signaled=False,source_file_deleted=False)
os.kill(pid,signal.SIGTERM)
for _ in range(30):
 if not p.exists() or (p/'stat').read_text().split()[2]=='Z':break
 time.sleep(.1)
row['reader_exited']=not p.exists() or (p/'stat').read_text().split()[2]=='Z'
assert row['reader_exited'],'Preserve file if reader did not exit'
print(json.dumps(row))
'''

if __name__=='__main__':
    receipt=BASE/'reports/STALE_R10_TRANSFER_READER_RELEASE.json'
    if receipt.exists():raise FileExistsError('One-shot stale-reader release')
    value=json.loads(remote(CODE,timeout=60));atomic(receipt,value);print(json.dumps(value,indent=2))
