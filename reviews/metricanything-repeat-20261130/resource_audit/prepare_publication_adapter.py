"""Reuse the proven publisher with this study's identity and result schema."""
import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    source = (ROOT.parent / 'GameCam-VO-METRICANYTHING-PRIOR-PILOT-20261130-R2/publish_metricanything.py').read_text(encoding='utf-8')
    old_import = 'from common import ROOT,read,write,sha,load'
    assert source.count(old_import) == 1
    source = source.replace(old_import, 'import sys\nsys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))\n' + old_import)
    source = source.replace("BRANCH='codex/metricanything-prior-pilot-20261130'", "BRANCH='codex/metricanything-repeat-20261130-r3'")
    source = source.replace("PREFIX='reviews/metricanything-prior-pilot-20261130/'", "PREFIX='reviews/metricanything-repeat-20261130/'")
    source = source.replace("verdict='passed' if score['exploratory_gate_passed'] else 'did not pass'",
        "verdict=','.join(g['environment'] for g in score['environment_gates'] if g['eligible_for_further_research']) or 'none'")
    original = "Four VIPER64-frame windows,two methods,seed43.8/8 conditions completed;MetricAnything '+verdict+' the exploratory gate. R1 pretracking cache-registry failure and the single-line R2 repair are retained."
    assert original in source
    source = source.replace(original, "Four fixed VIPER64-frame windows,two methods,seeds44/45/46;24 terminal conditions. Eligible environments under prospective development gates: '+verdict+'. Historical seed43 is excluded from new gates. Both prior resource interruptions and the first-condition resource review are retained.")
    source = source.replace('# MetricAnything prompt-free Student DepthMap trajectory pilot',
                            '# MetricAnything prompt-free Student DepthMap: 24-condition repeatability')
    source = source.replace('Publish MetricAnything eight-condition trajectory pilot and full review',
                            'Publish MetricAnything 24-condition repeatability and CPU diagnostic review')
    ast.parse(source)
    target = ROOT / 'resource_audit/publish_repeat.py'
    if target.exists():
        raise RuntimeError('Publication adapter already exists')
    target.write_text(source, encoding='utf-8')
    print('PUBLICATION_ADAPTER_PREPARED', target)


if __name__ == '__main__':
    main()
