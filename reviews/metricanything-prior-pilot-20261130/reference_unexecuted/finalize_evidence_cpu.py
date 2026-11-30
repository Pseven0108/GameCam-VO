"""Post-seal reporting only; does not change any executed scientific adapter."""
import csv
from common import ROOT,read,write,sha


def main():
    if (ROOT/'results/POSTPROCESS_NOTE.json').exists():raise RuntimeError('Post-seal summary already appended')
    assert read(ROOT/'SCHEDULE_COMPLETE.json')['tracking_conditions']==12
    for row in read(ROOT/'EXECUTION_CODE_LOCK.json')['files']:
        assert sha(ROOT/row['path'])==row['sha256']
    with (ROOT/'results/CAUSALITY_AND_NATIVE_PRIOR_AUDITS.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    text=['','## 实际输出覆盖与初始化延迟','',
      '初始化输入索引从0起算；例如11表示第12帧才首次发出初始化关键帧位姿。全部方法处理64幅图像，但不会为拒绝帧制造在线位姿。MoGe在夜/雨/雪窗口的已输出关键帧数量较少，主表采用三组交集，不能据此声称相同的在线更新覆盖率。',
      '', '|环境|方法|已输出关键帧总数|初始化发出时输入索引|原生先验逆深度最大差|','|---|---|---:|---:|---:|']
    for r in rows:text.append('|'+ '|'.join([r['environment'],r['arm'],r['online_emissions'],r['initialization_emission_delay'],r['max_prior_disparity_error']])+'|')
    text+=['', '该批结果中，白天在线局部平移获益明显；夜晚形状变差；雨天离线Sim3 ATE降低同时路径比从0.771降到0.166，局部平移反而变差；雪天局部误差及形状均明显退化。深度中位比仅为诊断，不能据此推出正确的位移尺度。',
      '', '单种子不是重复性统计，原生CUDA优化也未建立逐位重复性；不把小差异解释成可靠收益。上述门槛判定保持预先冻结的定义，没有依据结果调参或重选窗口。',
      '', '打包范围补充：BASE与BASE_COMMON前端地图原件进入ZIP；MOGE_COMMON前端地图和所有Final地图提供位姿派生文件，原始完整状态在本地保留并列入清单。MoGe原始深度/掩码与两组派生深度输入均保留本地。','']
    report=ROOT/'FINAL_REVIEW.md'
    report.write_text(report.read_text(encoding='utf-8')+'\n'.join(text),encoding='utf-8')
    write(ROOT/'results/REPORT_RECEIPT.json',dict(status='COMPLETE',report_sha256=sha(report),post_seal_coverage_summary=True))
    write(ROOT/'results/POSTPROCESS_NOTE.json',dict(status='COMPLETE',stage='AFTER_SCHEDULE_AND_SCORING_SEALED',
      source='finalize_evidence_cpu.py',scientific_sources_changed=False,additional_GPU_runs=0,additional_GT_reads=0,
      purpose='Append actual emission/initialization coverage and precise delivery inventory from sealed scalar audits.'))
    print('FINAL_EVIDENCE_SUMMARY_COMPLETE')


if __name__=='__main__':main()
