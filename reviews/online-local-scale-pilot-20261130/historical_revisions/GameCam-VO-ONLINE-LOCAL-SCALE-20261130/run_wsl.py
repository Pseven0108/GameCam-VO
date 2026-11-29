"""Reuse the existing local WSL runtime; no network/SSH or environment changes."""
import subprocess
import sys
from common import ROOT

LINUX = '/mnt/d/aaa/' + ROOT.name
ENVIRONMENT = '/home/lsuser/.local/share/gamecam-vo/envs/droid-w'


def command(script, args=()):
    variables = [f'PATH={ENVIRONMENT}/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
                 f'LD_LIBRARY_PATH={ENVIRONMENT}/lib:{ENVIRONMENT}/lib/python3.10/site-packages/torch/lib',
                 f'CUDA_HOME={ENVIRONMENT}', f'TMPDIR={LINUX}/toolchain/tmp',
                 f'XDG_CACHE_HOME={LINUX}/toolchain/cache', 'OMP_NUM_THREADS=4',
                 'PYTHONDONTWRITEBYTECODE=1',
                 'PYTORCH_CUDA_ALLOC_CONF=expandable_segments:False,garbage_collection_threshold:0.7,max_split_size_mb:128']
    return ['wsl.exe', '-d', 'Ubuntu', '-u', 'lsuser', '--', '/usr/bin/env', *variables,
            ENVIRONMENT + '/bin/python3.10', '-B', LINUX + '/' + script, *args]


if __name__ == '__main__':
    raise SystemExit(subprocess.call(command(sys.argv[1], sys.argv[2:])))
