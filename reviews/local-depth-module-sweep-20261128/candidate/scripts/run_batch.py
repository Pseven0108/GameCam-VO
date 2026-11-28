"""Serial, stop-on-error launcher. No retries and no successful-output overwrite."""
import argparse,pathlib,subprocess,sys,json,time
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
def main():
    p=argparse.ArgumentParser();p.add_argument('--arms',nargs='+',required=True);p.add_argument('--freeze',default='RUN_INPUT_FREEZE_v2.json');a=p.parse_args()
    for arm in a.arms:
        out=TASK/'outputs'/f'{arm}_001';log=TASK/'reports'/f'RUN_{arm}_001.log'
        if out.exists() or log.exists():raise RuntimeError('Existing arm/attempt, never retry automatically: '+arm)
        print('START',arm,flush=True)
        with log.open('x') as f:
            r=subprocess.run([sys.executable,'-X','utf8','-B',str(TASK/'scripts/run_wsl.py'),'run_arm.py','--arm',arm,'--freeze',a.freeze],stdout=f,stderr=subprocess.STDOUT)
        print('EXIT',arm,r.returncode,flush=True)
        if r.returncode:raise SystemExit(r.returncode)
        result=json.loads((out/'COMPLETE.json').read_text())
        if result['frames']!=64 or result['status']!='COMPLETE':raise RuntimeError('Incomplete result')
if __name__=='__main__':main()
