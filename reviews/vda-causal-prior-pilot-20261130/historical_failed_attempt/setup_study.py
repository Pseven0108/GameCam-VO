"""Freeze approved windows, shared assets and two same-checkpoint VDA modes."""
import pathlib
from common import ROOT,read,write,sha


def main():
    if (ROOT/'PROTOCOL.json').exists():raise RuntimeError('Protocol already exists')
    previous=ROOT.parent/'GameCam-VO-ONLINE-LOCAL-SCALE-20261130-R3'
    original=read(previous/'PROTOCOL.json')
    sweep=ROOT.parent/'GameCam-VO-MODULE-SWEEP-20261128'
    windows=[];protected={}
    def protect(path):
        path=pathlib.Path(path)
        protected[str(path)]=dict(path=str(path),bytes=path.stat().st_size,sha256=sha(path));return path
    for row in original['windows']:
        info={key:row[key] for key in ['window','environment','data','common_cache','runtime']}
        manifest=read(protect(pathlib.Path(info['data'])/'INPUT_MANIFEST.json'))
        if len(manifest['frames'])!=64:raise RuntimeError('64 RGB frames required')
        for frame in manifest['frames']:
            if sha(protect(pathlib.Path(info['data'])/'rgb'/frame['filename']))!=frame['sha256']:
                raise RuntimeError('RGB identity mismatch')
        for kind in ['depth','features']:
            receipt=read(protect(pathlib.Path(info['common_cache'])/f'{kind}_RECEIPT_064.json'))
            for item in receipt['records']:
                path=protect(pathlib.Path(info['common_cache'])/kind/f'{item["index"]:05d}.npz')
                if protected[str(path)]['sha256']!=item['sha256']:raise RuntimeError('Frozen cache mismatch')
        protect(info['runtime'])
        if row['environment']=='Day':
            info['existing_vda']={mode:str(sweep/'candidate/prior_cache'/('vda_'+variant)) for mode,variant in [('VDA_SINGLE','single'),('VDA_STREAM','stream')]}
            for folder in info['existing_vda'].values():
                receipt=read(protect(pathlib.Path(folder)/'RECEIPT.json'))
                if receipt['status']!='COMPLETE_64':raise RuntimeError('Incomplete historical VDA cache')
                for frame in receipt['frames']:
                    path=protect(pathlib.Path(folder)/f'{frame["index"]:05d}.npz')
                    if protected[str(path)]['sha256']!=frame['sha256']:raise RuntimeError('Historical VDA cache changed')
        windows.append(info)
    asset_path=protect(sweep/'candidate/reports/ASSET_vda.json');asset=read(asset_path)
    weights=protect(sweep/'candidate/model_cache/vda'/asset['files'][0]['file'])
    if sha(weights)!=asset['files'][0]['sha256']:raise RuntimeError('VDA weight identity mismatch')
    sources=dict(vda=str(sweep/'upstream/Video-Depth-Anything'),
                 native=original['reuse']['native_source'],evaluation=original['reuse']['evaluation'],
                 pose_math=original['reuse']['scale_math'],
                 runner_reference=str(previous/'run_native.py'),
                 inference_reference=str(sweep/'candidate/scripts/infer_vda.py'),
                 native_config=original['reuse']['native_config'])
    for folder in [sources['vda'],sources['native']]:
        for path in sorted(pathlib.Path(folder).rglob('*')):
            if path.is_file() and path.suffix in {'.py','.cpp','.h','.cu','.cuh'}:protect(path)
    for key in ['evaluation','pose_math','runner_reference','inference_reference','native_config']:protect(sources[key])
    protect(ROOT.parent/'GameCam-VO/data/sota_assets/DROID_W/weights/droid.pth')
    schedule=[]
    for i,w in enumerate(windows):
        # The approved Day BASE validation is the first counted scientific run.
        order=['BASE','VDA_SINGLE','VDA_STREAM'] if i%2==0 else ['VDA_STREAM','VDA_SINGLE','BASE']
        for arm in order:schedule.append(dict(window=w['window'],environment=w['environment'],arm=arm,seed=43))
    protocol=dict(study='OFFICIAL_METRIC_VDA_SINGLE_VS_CAUSAL_12_RUN_PILOT',date='2026-11-30',
      authorization='User approved the proposed four-window,three-arm,seed43 experiment: ok开始实验.',
      windows=windows,arms=['BASE','VDA_SINGLE','VDA_STREAM'],seed=43,schedule=schedule,
      maximum_tracking_runs=12,frames=64,stride=1,image_hw=[360,640],local_buffer=96,
      source_commit='c3414af6047d06bafc1a6645d09f23247f3b2cdc',
      vda_source_revision='4f5ae23172ba60fd7bc11ef671cca678842c7072',
      vda_asset=asset,vda_weights=str(weights),sources=sources,
      causal_contract='Reset at each64-frame window start; process every frame in order, including non-keyframes. VDA_SINGLE resets all official cache state on every frame. VDA_STREAM retains the official past state. No frame preceding the window, future image, reverse inference,offline temporal smoothing or GT enters the prior.',
      preprocessing='Official metric-small,vits,features64,out_channels48/96/192/384,input_size518,RGB640x360,official FP16 autocast. Same checkpoint and preprocessing in both VDA arms. Preserve native positive/finite validation; no clipping or invented confidence.',
      injection='Only cached monocular depth input changes, including initialization and tracking. Native U,FiT3D,UBA,graph/iteration settings,Final BA,Filler and depth coefficient0.01 retained. No A5,TTA,new scale correction or solver changes.',
      common_engineering='Local RTX5060 only; Windows prior inference and WSL native tracker run sequentially,not co-resident. Native tracker uses previously successful0.8 PyTorch allocator fraction and buffer96. No extension rebuild,driver/environment install or server experiment operation.',
      preflight=dict(first_frame_allclose=dict(rtol=1e-4,atol=1e-5),
          prefix_replay_allclose=dict(rtol=1e-4,atol=1e-5),
          history_effect='Same final RGB after two different past histories must produce a detectable difference; report it as state-use evidence,not accuracy.',
          cache_isolation='Freshly reset stream must reproduce the original prefix, independent of another completed sequence.',
          smoking='One frame before longer official VDA inference. Run a16-frame preflight with repeat/reset/past-perturbation checks. Every original historical prediction hash remains protected.'),
      primary='Online emitted real keyframes on the three-arm common timestamp intersection per window: adjacent-common-KF raw relative translation RMSE,rotation RMSE,SE3/Sim3 ATE. Export pair intervals and counts; warmup poses labelled by actual emission delay. No Final BA/Filler data in online metrics.',
      secondary='Complete64-frame offline Final BA+Filler: Sim3/SE3 ATE,raw RPE1/15/60,path ratio. Fixed-reference reprojected-depth consistency and coverage are diagnostic only,not pixel-depth GT.',
      gate=dict(stream_beats_single_windows_at_least=3,stream_not_worse_than_base_windows_at_least=3,
                maximum_any_window_relative_local_or_sim3_degradation=0.10,
                adverse_comparators=['BASE','VDA_SINGLE'],completion_regression_allowed=False,
                meaning='Exploratory continuation gate only,not significance or authorization for multi-seed/full-data expansion.'),
      stop='First engineering error stops the whole schedule. Record failed/unstarted conditions,do not silently retry,change resolution,buffer,precision,model,drivers or restart services. Preserve all evidence. No multi-seed follow-up in this authorization.',
      GT_policy='Input manifests contain no poses. GT only read by separate CPU analysis after output sealing. No GT-based model/window/parameter selection or depth targets.',
      evidence='Protect original source,weights,data,caches by SHA256. Save all executed adapters,cache receipts,BA call logs,causal outputs,complete/failed receipts and evaluation tables. Public review excludes raw RGB,GT camera files,weights,environments and CUDA binaries.',
      source_reference='https://github.com/DepthAnything/Video-Depth-Anything/tree/4f5ae23172ba60fd7bc11ef671cca678842c7072')
    write(ROOT/'PROTOCOL.json',protocol)
    write(ROOT/'INPUT_LOCK.json',dict(files=list(protected.values()),protocol_sha256=sha(ROOT/'PROTOCOL.json'),GT_read=False))
    for name in ['outputs','logs','results','cache','toolchain/tmp','toolchain/cache']:(ROOT/name).mkdir(parents=True,exist_ok=True)
    print('PROTOCOL_FROZEN',len(protected),'protected files',len(schedule),'tracking conditions')


if __name__=='__main__':main()
