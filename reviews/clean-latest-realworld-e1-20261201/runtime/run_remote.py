"""Reuse the local canary runner with explicit audited server paths."""
import importlib.util,json,os,sys
from pathlib import Path
def main():
 HERE=Path(__file__).resolve().parent
 ROOT=HERE.parent
 spec=importlib.util.spec_from_file_location('canary_original_runner',HERE/'run_one.py')
 runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
 runner.EXP=ROOT;runner.ROOT=ROOT;runner.UPSTREAM=ROOT/'source'
 # Preserve the virtual environment entry point. Resolving the executable
 # symlink can select the base interpreter and lose its site-packages.
 runner.PYTHON=Path(sys.executable)
 base=Path('/root/rivermind-data/VIPER_FULLSEQ_FRESH_OFFICIAL_DUAL_3090_20261120_061408')
 runner.WEIGHTS=base/'data/droid.pth';runner.TORCH_HOME=ROOT/'torch_cache'
 for name,value in runner.SEQUENCES.items():
  value['input']=Path('/root/rivermind-data/DROIDW_ORIGINAL_DOMAIN_REPRODUCTION_R1/datasets/DROID-W')/name if name in ('downtown1','downtown3') else ROOT/'staging'/name
 os.environ['GAMECAM_ARM_RECEIPT']=str(ROOT/'runs'/sys.argv[sys.argv.index('--attempt-id')+1]/'ARM_CONTROL_RECEIPT.json')
 return runner.main()

if __name__=='__main__':raise SystemExit(main())
