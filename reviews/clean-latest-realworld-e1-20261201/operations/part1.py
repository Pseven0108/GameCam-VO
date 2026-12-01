"""Run frozen CPU replay/scorer in a new directory; preserve source outputs."""
import importlib.util,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
SOURCE=Path(r'D:\aaa\GameCam-VO-CAUSAL-D0-PROBE-20261201-RECOVERY-003\analysis_cpu')
sys.path.insert(0,str(HERE))
from clean_latest import replay

def module(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def main():
 m=module('frozen_replay',SOURCE/'replay_scale_outputs.py')
 m.ANALYSIS=HERE/'part1';m.OUT=m.ANALYSIS/'outputs';m.ANALYSIS.mkdir(exist_ok=True)
 original=m.replay;m.replay=lambda e,x,k,s:replay(e,x,k,s,original)
 m.METHODS=(*m.METHODS,'CAUSAL_CLEAN_LATEST_MEDIAN')
 if not (m.ANALYSIS/'SCALE_OUTPUTS_SEAL.json').exists():m.main()
 # Create a new scoring copy with only method-list additions, preserving the
 # score_v2 mathematical functions and the independent post-seal GT contract.
 text=(SOURCE/'score_scale_outputs.py').read_text(encoding='utf-8')
 text=text.replace('"CAUSAL_DAMPED_GATED_INIT_MAD_HALF","OFFLINE_GLOBAL_SCALE"','"CAUSAL_DAMPED_GATED_INIT_MAD_HALF","CAUSAL_CLEAN_LATEST_MEDIAN","OFFLINE_GLOBAL_SCALE"')
 text=text.replace('"CAUSAL_DAMPED_GATED_INIT_MAD_HALF"):','"CAUSAL_DAMPED_GATED_INIT_MAD_HALF","CAUSAL_CLEAN_LATEST_MEDIAN"):')
 p=m.ANALYSIS/'score_scale_outputs_extended.py'
 if not p.exists():p.write_text(text,encoding='utf-8')
 elif p.read_text(encoding='utf-8')!=text:raise RuntimeError('Scorer candidate drift')
 scorer=module('extended_frozen_scorer',p)
 scorer.ANALYSIS=m.ANALYSIS;scorer.OUT=m.OUT;scorer.SCORE_OUT=m.ANALYSIS/'score_v2'
 if not (scorer.SCORE_OUT/'SCORING_COMPLETE.json').exists():scorer.main()
 print('PART1_COMPLETE',flush=True)

if __name__=='__main__':main()
