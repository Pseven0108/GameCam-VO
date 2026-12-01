"""Complete task-only runtime links and identity checks, before any run."""
import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
from transport import remote,atomic
OLD=HERE.parent/'REALWORLD_7SEQ_SERVER_20261201'
def main():
 (HERE/'runtime/e1_observer.py').write_bytes((HERE/'e1_observer.py').read_bytes())
 p=HERE/'runtime/run_one.py';t=(OLD/'runtime/run_one.py').read_text()
 t=t.replace('"group": args.group,','"group": "e1",')
 t=t.replace('config["run_arm"] = "NATIVE_DROID_W_D1_W1_U1"','config["run_arm"] = "E1_D0_FRONTEND_MAIN_LOOP_W1_U1"')
 p.write_text(t,encoding='utf-8')
 r=json.loads(remote(r'''
import json,pathlib,shutil
old=pathlib.Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912');root=pathlib.Path('/root/rivermind-data/CLEAN_LATEST_REALWORLD_E1_20261201')
for name in ('baselines','data'):
 if (old/name).exists() and not (root/name).exists():(root/name).symlink_to(old/name,target_is_directory=True)
print(json.dumps({'old_links':{p.name:str(p.resolve()) for p in old.iterdir() if p.is_symlink()},'new_links':{p.name:str(p.resolve()) for p in root.iterdir() if p.is_symlink()},'free':shutil.disk_usage(root).free}))
''',timeout=40));atomic(HERE/'RUNTIME_LINKS.json',r);print(json.dumps(r,indent=2))
if __name__=='__main__':main()
