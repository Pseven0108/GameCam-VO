"""Prepare established local public-delivery helpers; does not publish itself."""
import pathlib
ROOT=pathlib.Path(__file__).resolve().parent
PREV=ROOT.parent/'GameCam-VO-U-DINOV3-PILOT-20261130'
for name in ['publish_delivery.py','resume_publication.py']:
    code=(PREV/name).read_text(encoding='utf-8').replace('dinov3_utils','dcs_utils').replace('DINOv3','DCS').replace('dinov3','dcs').replace('DINOV3','DCS')
    code=code.replace('VIPER四个开发窗口，36条完整64帧轨迹','VIPER四个开发窗口，完成数量与停止门槛见评审')
    code=code.replace('Local VIPER four development windows, three seeds, three arms: all36 trajectories complete. Results and frozen gate in report.','Local VIPER four development windows, bounded DCS pilot with four arms. Completion and frozen gates in report.')
    code=code.replace('All36 local VIPER trajectories completed; DCS feature replacement failed the frozen development gate.','Local VIPER bounded DCS pilot. Completion, intervention coverage and frozen development gate are in the report.')
    code=code.replace("['git','--git-dir'","['git','-c','http.sslBackend=openssl','-c','http.version=HTTP/1.1','--git-dir'")
    assert 'DINO' not in code and 'dinov3' not in code and 'all36' not in code and 'All36' not in code
    compile(code,str(ROOT/name),'exec')
    (ROOT/name).write_text(code,encoding='utf-8')
print('DCS_LOCAL_DELIVERY_HELPERS_PREPARED_NO_NETWORK_ACTION')
