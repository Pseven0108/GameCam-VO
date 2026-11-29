"""Task-local SSH using the existing verified host pin; never accepts new keys."""
import hashlib,json,os,pathlib,shlex,subprocess
BASE=pathlib.Path(__file__).resolve().parent
PIN='SHA256:u1vPsq3oZJFNIp4O3T2wFQLTXqBDLRhR8QmjJ9cw4VA'
KNOWN=pathlib.Path('D:/aaa/GameCam-VO/experiments/VIPER_FULLSEQ_FRESH_OFFICIAL_DUAL_3090_20261120_061408/evidence/sc01-30723.known_hosts')
SSH=pathlib.Path(os.environ['WINDIR'])/'System32/OpenSSH/ssh.exe'
KEY=pathlib.Path.home()/'.ssh/id_ed25519_rivermind_codex'
PYTHON='/opt/gamecam-viper-fullseq-3090-20261120-061408/envs/wild/bin/python'
R4='/root/rivermind-data/GAMECAM_TASK011E_STORAGE_RESUME_20261128_R4_4175ffdae4d345fe9471d9fe7cdc5f70/repo/experiments/TASK011E'
def command(code,python='/usr/bin/python3'):
    fp=subprocess.check_output([str(SSH.with_name('ssh-keygen.exe')),'-lf',str(KNOWN),'-E','sha256'],text=True)
    if PIN not in fp:raise RuntimeError('Known host pin changed')
    settings=dict(BatchMode='yes',IdentitiesOnly='yes',StrictHostKeyChecking='yes',UserKnownHostsFile=str(KNOWN),GlobalKnownHostsFile='none',HostKeyAlias='[sc01-ssh.gpuhome.cc]:30723',HostKeyAlgorithms='ssh-ed25519',UpdateHostKeys='no',ForwardAgent='no',ForwardX11='no',ConnectionAttempts='1',ConnectTimeout='10',ServerAliveInterval='20',ServerAliveCountMax='3')
    return [str(SSH),'-T','-p','31454','-F','none','-i',str(KEY),*[v for k,x in settings.items() for v in ['-o',k+'='+x]],'root@sc01-ssh.gpuhome.cc','exec env PYTHONDONTWRITEBYTECODE=1 '+shlex.quote(python)+' -B -u -c '+shlex.quote(code)]
def remote(code,data=None,timeout=90,python='/usr/bin/python3'):
    p=subprocess.run(command(code,python),input=data,capture_output=True,timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode:raise RuntimeError('SSH operation exit '+str(p.returncode)+': '+p.stderr.decode(errors='replace')[-4500:])
    return p.stdout
def atomic(path,value):
    path=pathlib.Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.'+str(os.getpid())+'.tmp')
    tmp.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');os.replace(tmp,path)
def sha(path):
    h=hashlib.sha256()
    with pathlib.Path(path).open('rb') as f:
        for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
    return h.hexdigest()
