"""Use the public HF client with a task-local cache; log no access URLs."""
import os
import pathlib
import shutil
ROOT=pathlib.Path(__file__).resolve().parent
os.environ['HF_HOME']=str(ROOT/'toolchain/cache/huggingface')
os.environ['HF_HUB_CACHE']=str(ROOT/'toolchain/cache/huggingface/hub')
os.environ['HF_XET_CACHE']=str(ROOT/'toolchain/cache/huggingface/xet')
os.environ['HF_HUB_DOWNLOAD_TIMEOUT']='40'
os.environ['HF_HUB_ETAG_TIMEOUT']='15'
os.environ['HF_HUB_DISABLE_PROGRESS_BARS']='1'
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
from acquire_public_checkpoint import REV,NAME,HASH,SIZE
from dinov3_utils import sha
from huggingface_hub import hf_hub_download
try:
    p=hf_hub_download('nyu-visionx/RAEv2-models','encoders/dinov3/'+NAME,revision=REV,token=False)
    assert pathlib.Path(p).stat().st_size==SIZE and sha(p)==HASH
    shutil.copy2(p,ROOT/'weights'/NAME)
    print('PUBLIC_HUB_DOWNLOAD_VERIFIED',HASH,flush=True)
except Exception as e:
    print('PUBLIC_HUB_DOWNLOAD_ERROR',type(e).__name__,flush=True)
    raise SystemExit(2)
