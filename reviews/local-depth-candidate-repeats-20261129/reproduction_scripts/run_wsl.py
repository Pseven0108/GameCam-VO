"""Launch only the existing local WSL environment, with task-local D: caches."""
import os, pathlib, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parent
L='/mnt/d/aaa/'+ROOT.name
E='/home/lsuser/.local/share/gamecam-vo/envs/droid-w'

def command(script, arguments=(), cpu=False):
    env=[f'PATH={E}/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
        f'LD_LIBRARY_PATH={E}/lib:{E}/lib/python3.10/site-packages/torch/lib',
        f'CUDA_HOME={E}', 'TORCH_CUDA_ARCH_LIST=12.0','MAX_JOBS=1',
        f'TMPDIR={L}/toolchain/tmp',f'XDG_CACHE_HOME={L}/toolchain/cache',
        f'TORCH_EXTENSIONS_DIR={L}/toolchain/build','OMP_NUM_THREADS=4',
        'PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True','PYTHONDONTWRITEBYTECODE=1']
    if cpu: env.append('CUDA_VISIBLE_DEVICES=-1')
    return ['wsl.exe','-u','lsuser','--','/usr/bin/env',*env,E+'/bin/python3.10','-B',L+'/'+script,*arguments]

if __name__=='__main__':
    args=sys.argv[1:];cpu=args and args[0]=='--cpu'
    if cpu:args=args[1:]
    if not args:raise SystemExit('A task-local script is required')
    raise SystemExit(subprocess.call(command(args[0],args[1:],cpu=cpu)))
