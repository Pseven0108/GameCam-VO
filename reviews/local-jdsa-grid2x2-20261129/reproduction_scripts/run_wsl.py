"""Existing local WSL environment; all new writes stay in the independent study."""
import pathlib
import subprocess
import sys

ROOT=pathlib.Path(__file__).resolve().parent
LINUX="/mnt/d/aaa/"+ROOT.name
ENV="/home/lsuser/.local/share/gamecam-vo/envs/droid-w"
POLICY="expandable_segments:False,garbage_collection_threshold:0.7,max_split_size_mb:128"


def command(script,args=(),cpu=False):
    env=[f"PATH={ENV}/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
         f"LD_LIBRARY_PATH={ENV}/lib:{ENV}/lib/python3.10/site-packages/torch/lib",f"CUDA_HOME={ENV}",
         "TORCH_CUDA_ARCH_LIST=12.0","MAX_JOBS=1",f"TMPDIR={LINUX}/toolchain/tmp",f"XDG_CACHE_HOME={LINUX}/toolchain/cache",
         f"TORCH_EXTENSIONS_DIR={LINUX}/toolchain/build","OMP_NUM_THREADS=4","PYTORCH_CUDA_ALLOC_CONF="+POLICY,
         "PYTHONDONTWRITEBYTECODE=1","TORCH_SHOW_CPP_STACKTRACES=1"]
    if cpu:env.append("CUDA_VISIBLE_DEVICES=-1")
    return ["wsl.exe","-u","lsuser","--","/usr/bin/env",*env,ENV+"/bin/python3.10","-B",LINUX+"/"+script,*args]


if __name__=="__main__":
    args=sys.argv[1:];cpu=args and args[0]=="--cpu"
    if cpu:args=args[1:]
    raise SystemExit(subprocess.call(command(args[0],args[1:],cpu)))
