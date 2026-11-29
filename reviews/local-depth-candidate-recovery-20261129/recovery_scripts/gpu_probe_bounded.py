"""Same synthetic cat test with a bounded native caching allocator."""
import runpy
from pathlib import Path
import torch

torch.cuda.set_per_process_memory_fraction(0.80)
runpy.run_path(str(Path(__file__).resolve().parent / "gpu_probe.py"), run_name="__main__")
