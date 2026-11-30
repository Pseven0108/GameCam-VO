"""Prepare review publication code, without accessing GitHub credentials."""
from sentry_utils import *
s=path('D:/aaa/GameCam-VO-U-ANYUP-PILOT-20261130/publish_delivery.py').read_text(encoding='utf-8')
s=s.replace('anyup_utils','sentry_utils').replace('anyup','sentry').replace('ANYUP','SENTRY').replace('AnyUp','SENTRY-style trusted object history')
s=s.replace('four environments, three seeds, complete review','bounded local pilot, complete review')
s=s.replace('two arms: all24 trajectories complete','four arms: completed trajectories and coverage gates in report')
s=s.replace('24条完整64帧轨迹','有限64帧轨迹，完成数见评审')
s=s.replace('four development windows, three seeds, four arms:', 'four development windows, four arms, bounded schedule:')
s=s.replace('four-environment three-seed pilot and complete evidence','bounded four-environment pilot and complete evidence')
anchor="    write(PUB/'RELEASE_PUBLICATION.json',dict(commit=commit,release_url=release['html_url'],assets=assets))"
assert anchor in s
s=s.replace(anchor,anchor+"\n    final_assets={a['name']:a for a in release['assets']}\n    assets=[dict(a,url=final_assets[a['name']]['browser_download_url']) for a in assets]\n    write(PUB/'RELEASE_PUBLICATION.json',dict(commit=commit,release_url=release['html_url'],assets=assets))")
(ROOT/'publish_delivery.py').write_text(s,encoding='utf-8')
print('PUBLICATION_PREPARED_WITHOUT_NETWORK_CALLS')
