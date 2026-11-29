"""This preparation source is copied into scripts before the executable freeze."""
import hashlib, inspect, json, pickle, random
from pathlib import Path
import numpy as np
import torch

def digest(value):
    return hashlib.sha256(pickle.dumps(value,protocol=4)).hexdigest()

def record_seed(out,seed,setup_seed):
    # Reading RNG states consumes no random numbers and changes no flags.
    data=dict(seed=seed,setup_seed_source=inspect.getsource(setup_seed),
        setup_seed_file=inspect.getfile(setup_seed),
        python_state_sha256=digest(random.getstate()),numpy_state_sha256=digest(np.random.get_state()),
        torch_cpu_state_sha256=hashlib.sha256(torch.get_rng_state().cpu().numpy().tobytes()).hexdigest(),
        torch_cuda_state_sha256=[hashlib.sha256(t.cpu().numpy().tobytes()).hexdigest() for t in torch.cuda.get_rng_state_all()],
        cudnn_deterministic=torch.backends.cudnn.deterministic,cudnn_benchmark=torch.backends.cudnn.benchmark,
        torch_version=torch.__version__,cuda_version=torch.version.cuda,
        gpu=torch.cuda.get_device_name(0),capability=list(torch.cuda.get_device_capability(0)),
        native_atomic_reductions='not guaranteed bitwise repeatable',
        cached_prior_model_seeds='prior/features reused byte-identically; not re-inferred for each seed')
    Path(out,'SEED_RECEIPT.json').write_text(json.dumps(data,indent=2)+'\n')
