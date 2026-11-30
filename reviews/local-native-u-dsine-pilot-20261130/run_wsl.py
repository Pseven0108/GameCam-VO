"""Only local WSL, never SSH or server actions."""
import pathlib
import subprocess
import sys
ROOT=pathlib.Path(__file__).resolve().parent
LINUX='/mnt/d/aaa/'+ROOT.name
ENV='/home/lsuser/.local/share/gamecam-vo/envs/droid-w'


def command(script,args=()):
    env=[f'PATH={ENV}/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
         f'LD_LIBRARY_PATH={ENV}/lib:{ENV}/lib/python3.10/site-packages/torch/lib',f'CUDA_HOME={ENV}',
         f'TMPDIR={LINUX}/toolchain/tmp',f'XDG_CACHE_HOME={LINUX}/toolchain/cache',f'TORCH_EXTENSIONS_DIR={LINUX}/toolchain/build',
         f'PYTHONPATH={LINUX}/toolchain/deps',f'TORCH_HOME={LINUX}/toolchain/cache/torch',f'HF_HOME={LINUX}/toolchain/cache/hf',f'MPLCONFIGDIR={LINUX}/toolchain/cache/matplotlib','OMP_NUM_THREADS=4','PYTHONDONTWRITEBYTECODE=1',
         'PYTORCH_CUDA_ALLOC_CONF=expandable_segments:False,garbage_collection_threshold:0.7,max_split_size_mb:128']
    return ['wsl.exe','-d','Ubuntu','-u','lsuser','--','/usr/bin/env',*env,ENV+'/bin/python3.10','-B',LINUX+'/'+script,*args]


if __name__=='__main__':raise SystemExit(subprocess.call(command(sys.argv[1],sys.argv[2:])))
