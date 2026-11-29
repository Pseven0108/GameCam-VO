"""Set storage-only safety budget, then invoke the unchanged model observer."""
import json
from pathlib import Path
import runpy
import sys
import torch

HERE=Path(__file__).resolve().parent
# PyTorch's cache may oversubscribe WDDM budgets before a regular OOM is raised.
# This caps caching allocations and makes inactive blocks releasable; no tensor
# computation, precision, seed, graph or model hyperparameter is changed.
torch.cuda.set_per_process_memory_fraction(0.80)
runpy.run_path(str(HERE/"run_observed.py"),run_name="__main__")
