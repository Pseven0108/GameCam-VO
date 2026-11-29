"""Restore the frozen launcher environment before importing model libraries.

This module does not import torch or alter models, RNG, or research settings.
The existing offline_hub() continues to set the native torch.hub directory.
"""
from pathlib import Path
import os

DATA = '/root/rivermind-data/VIPER_FULLSEQ_FRESH_OFFICIAL_DUAL_3090_20261120_061408/data'


def runtime_environment(task, inherited=None):
    env = dict(os.environ if inherited is None else inherited)
    task = Path(task)
    env.update(
        PYTHONDONTWRITEBYTECODE='1',
        HF_HOME=DATA + '/huggingface',
        HUGGINGFACE_HUB_CACHE=DATA + '/huggingface/hub',
        HF_HUB_CACHE=DATA + '/huggingface/hub',
        TORCH_HOME=DATA + '/torch_hub',
        HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
        OMP_NUM_THREADS='4', OPENBLAS_NUM_THREADS='4', MKL_NUM_THREADS='4',
        MPLBACKEND='Agg', MPLCONFIGDIR=str(task / 'tmp/matplotlib'),
        TMPDIR=str(task / 'tmp'),
    )
    return env


def install_runtime_environment(task):
    env = runtime_environment(task)
    (Path(task) / 'tmp').mkdir(exist_ok=True)
    os.environ.update(env)
    return env
