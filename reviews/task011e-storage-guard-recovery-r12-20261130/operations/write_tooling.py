"""Derive one-shot R12 deployment/status tools with explicit substitutions."""
from pathlib import Path
import json

BASE=Path(__file__).resolve().parent
OLD=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R11_20261129'

def swap(text,before,after):
 if before not in text:raise ValueError('Missing substitution: '+before)
 return text.replace(before,after)

def main():
 for name in ('reclose_r11_predeploy.py','deploy_r11.py','launch_r11.py','start_receiver.py','read_status.py','check_progress.py'):
  text=(OLD/name).read_text(encoding='utf-8').replace('R11','R12').replace('r11','r12')
  if name=='reclose_r11_predeploy.py':
   text=swap(text,'"r12_orchestrator.py", "resume_support.py", "test_recovery_prefix.py",','"r12_orchestrator.py", "resume_support.py", "test_recovery_prefix.py", "test_capacity_observation.py",')
   text=swap(text,'][99:],','][139:],');text=swap(text,'reuse_prefix=99,','reuse_prefix=139,')
  elif name=='deploy_r11.py':
   text=swap(text,"checkpoint['terminal']==100 and checkpoint['checkpoint_after_order']==100","checkpoint['terminal']==140 and checkpoint['checkpoint_after_order']==140")
   text=swap(text,"registry['approved_reuse_prefix']==99","registry['approved_reuse_prefix']==139")
   text=swap(text,'plan[:99]','plan[:139]');text=swap(text,'plan[99]','plan[139]')
   text=swap(text,'reused_jobs=99,reused_complete=94','reused_jobs=139,reused_complete=134')
  elif name=='launch_r11.py':
   text=swap(text,"admission['all99_sealed_terminals_verified']","admission['all139_sealed_terminals_verified']")
   text=swap(text,'approved_new_attempts=186','approved_new_attempts=146')
   text=swap(text,'R12 transport-only repair admission','R12 I/O-only repair admission')
  elif name=='start_receiver.py':
   # R11 has already drained normally; this task starts only its new receiver.
   text=swap(text,"--drain-r10","--drain-r11").replace('drain_r10','drain_r11').replace('R10','R11').replace('r10','r11')
  elif name=='read_status.py':
   text=swap(text,'reused_terminal=99,reused_complete=94','reused_terminal=139,reused_complete=134')
   text=swap(text,'terminal_unique_jobs=99+len(terms)','terminal_unique_jobs=139+len(terms)')
  elif name=='check_progress.py':
   text=swap(text,"successful_runs=94+raw['new_complete_count']","successful_runs=134+raw['new_complete_count']")
  dest=BASE/name.replace('r11','r12')
  if dest.exists():raise FileExistsError(dest)
  compile(text,str(dest),'exec');dest.write_text(text,encoding='utf-8')
 print('Created R12 one-shot deployment, launch, receiver and status tools')

if __name__=='__main__':main()
