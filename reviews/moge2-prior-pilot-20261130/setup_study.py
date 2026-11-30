"""Freeze only the authorized four-window common-support MoGe-2 pilot."""
import pathlib
from common import ROOT,read,write,sha


def main():
    if (ROOT/'PROTOCOL.json').exists():raise RuntimeError('Protocol already frozen')
    previous=ROOT.parent/'GameCam-VO-VDA-CAUSAL-PILOT-20261130-R2'
    original=read(previous/'PROTOCOL.json')
    screen=ROOT.parent/'GameCam-VO-DEPTH-PRIOR-SCREEN-20261129'
    protected={}
    def protect(path):
        path=pathlib.Path(path)
        protected[str(path)]=dict(path=str(path),bytes=path.stat().st_size,sha256=sha(path));return path
    windows=[]
    for old in original['windows']:
        info={key:old[key] for key in ['window','environment','data','common_cache','runtime']}
        manifest=read(protect(pathlib.Path(info['data'])/'INPUT_MANIFEST.json'))
        if len(manifest['frames'])!=64:raise RuntimeError('Expected 64 frames')
        for frame in manifest['frames']:
            path=protect(pathlib.Path(info['data'])/'rgb'/frame['filename'])
            if sha(path)!=frame['sha256']:raise RuntimeError('RGB identity drift')
        for kind in ['depth','features']:
            receipt=read(protect(pathlib.Path(info['common_cache'])/f'{kind}_RECEIPT_064.json'))
            for row in receipt['records']:
                path=protect(pathlib.Path(info['common_cache'])/kind/f'{row["index"]:05d}.npz')
                if sha(path)!=row['sha256']:raise RuntimeError('Native cache drift')
        protect(info['runtime']);windows.append(info)
    asset=read(protect(screen/'candidate/reports/ASSET_moge2.json'))
    weights=protect(screen/'model_cache/moge2/model.pt')
    if sha(weights)!=asset['files'][0]['sha256']:raise RuntimeError('Checkpoint drift')
    admission=read(protect(screen/'candidate/reports/SOURCE_ADMISSION.json'))
    revision=next(row['commit'] for row in admission['rows'] if row['id']=='moge2')
    sources=dict(moge=str(screen/'upstream/MoGe'),utils3d=str(screen/'upstream/utils3d-moge'),
      native=original['sources']['native'],native_day=str(ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128/upstream/DROID-W'),
      evaluation=original['sources']['evaluation'],pose_math=original['sources']['pose_math'],
      runner_reference=str(previous/'run_native.py'),inference_reference=str(screen/'infer_candidates.py'),native_config=original['sources']['native_config'])
    for label in ['moge','utils3d','native','native_day']:
        for path in sorted(pathlib.Path(sources[label]).rglob('*')):
            if path.is_file() and '.git' not in path.parts and path.suffix in {'.py','.cpp','.h','.cu','.cuh','.json','.toml'}:protect(path)
    for label in ['evaluation','pose_math','runner_reference','inference_reference','native_config']:protect(sources[label])
    protect(ROOT.parent/'GameCam-VO/data/sota_assets/DROID_W/weights/droid.pth')
    schedule=[]
    for i,w in enumerate(windows):
        order=['BASE','BASE_COMMON','MOGE_COMMON'] if i%2==0 else ['MOGE_COMMON','BASE_COMMON','BASE']
        for arm in order:schedule.append(dict(window=w['window'],environment=w['environment'],arm=arm,seed=43))
    p=dict(study='MOGE2_DEPTH_VALUES_COMMON_SUPPORT_CONTROLLED_PILOT',date='2026-11-30',
      authorization='User approved the proposed MoGe-2 four-window three-arm seed43 pilot: ok开始实验.',
      windows=windows,arms=['BASE','BASE_COMMON','MOGE_COMMON'],seed=43,schedule=schedule,
      maximum_tracking_runs=12,frames=64,stride=1,image_hw=[360,640],local_buffer=96,
      source_commit=original['source_commit'],moge_source_revision=revision,moge_asset=asset,moge_weights=str(weights),sources=sources,
      causal_contract='Independent current-image depth. Only index<=current may be loaded. No future RGB,GT,FinalBA map or offline smoothing in online path.',
      preprocessing='Official moge.model.v2.MoGeModel, vits-normal, resolution_level=0, RGB bilinear640x360, batch1, official FP16 autocast/FP32 geometry. Known horizontal FoV from fixed native fx. Preserve raw unmasked Z and official mask; internal learned metric scale retained. No external scale/fx multiplier.',
      support_contract='BASE unchanged native Metric3D including zeros. Common=MoGe mask & finite positive MoGe Z & finite positive native depth. BASE_COMMON uses native values and MOGE_COMMON MoGe values on exactly this support; outside both +inf, native inverse prior0. Mask is valid geometry,not motion segmentation or uncertainty.',
      intrinsics_contract='Native K never replaced. utils3d normalized pixel-edge K converts via fx*W,fy*H,cx*W-.5,cy*H-.5. Check against native integer-centre K within5e-4 pixels.',
      injection='Only cached monocular depth/support changes,including initialization. Retain native U,FiT3D,UBA,gamma_depth.01,graph/iterations,FinalBA/Filler. No A5,TTA,scale correction,normals,point-cloud BA or solver changes.',
      common_engineering='Local RTX5060 bounded pilot. Sequential Windows inference and existing WSL native tracking; buffer96,allocator fraction.8. No installs,rebuilds,driver/service changes,other-process termination or remote scientific run.',
      preflight='CPU zero/+inf/common-support/subsampling/FoV tests; then one Day RGB MoGe smoke. First counted tracking=Day BASE64. Smoke prediction reused only with exact RGB/hash/config.',
      primary='Three-arm common real emitted keyframes,immutable at actual emission: adjacent-common-KF raw relative translation RMSE;rotation RMSE,SE3/Sim3 ATE,pair counts and frame gaps. FinalBA/Filler excluded.',
      secondary='Separately offline FinalBA+Filler full64 Sim3/SE3 ATE,raw RPE1/15/60,path ratio; frontend-retained common KF only secondary.',
      gate=dict(moge_beats_masked_windows_at_least=3,moge_not_worse_base_windows_at_least=3,
        maximum_any_window_relative_local_or_sim3_degradation=.10,adverse_comparators=['BASE','BASE_COMMON'],completion_regression_allowed=False),
      stop='Stop schedule on first engineering error;preserve attempt and all unstarted conditions. Any bounded implementation repair uses explicit new revision,no silent retries or scientific parameter changes. No multi-seed expansion authorized.',
      GT_policy='GT only read by separate CPU scoring after all outputs sealed. No GT depth,scale fitting,window/model selection or parameter tuning.',
      evidence='SHA256 input/source/checkpoint/cache locks; online seals,all BA calls,input receipts,failed/unstarted conditions. Public review excludes RGB,GT camera files,weights,environments,binaries.',
      coordinate_units='VIPER supplied game-coordinate translation units;do not assert physical metres or absolute metric calibration.',
      source_reference='https://github.com/microsoft/MoGe/tree/'+revision)
    write(ROOT/'PROTOCOL.json',p)
    write(ROOT/'INPUT_LOCK.json',dict(files=list(protected.values()),protocol_sha256=sha(ROOT/'PROTOCOL.json'),GT_read=False))
    for folder in ['outputs','logs','results','cache','toolchain/tmp','toolchain/cache']:(ROOT/folder).mkdir(parents=True,exist_ok=True)
    print('PROTOCOL_FROZEN',len(protected),len(schedule),flush=True)


if __name__=='__main__':main()
