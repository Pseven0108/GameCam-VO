"""Use the proven local Git publication path, without any server connection."""
from dsine_utils import *
s=(ROOT.parent/'GameCam-VO-U-DCS-PILOT-20261130/publish_delivery.py').read_text(encoding='utf-8')
s=s.replace('dcs_utils','dsine_utils').replace('dcs','dsine').replace('DCS','DSINE')
s=s.replace('bounded DSINE pilot with four arms','bounded normal-consistency pilot with four arms')
s=s.replace("if __name__=='__main__':main()", """if __name__=='__main__':
    try:
        main()
    except BaseException as exc:
        # Redirect failures can contain short-lived signed URLs; log type/status only.
        PUB.mkdir(exist_ok=True)
        response=getattr(exc,'response',None)
        write(PUB/'PUBLICATION_STOPPED.json',dict(status='STOPPED',exception_type=type(exc).__name__,
            http_status=getattr(exc,'code',None) or getattr(response,'status_code',None),
            message='Detailed exception omitted to protect credentials and transient signed URLs',remote_instance_connections=0))
        print('PUBLICATION_STOPPED',type(exc).__name__,flush=True)
        raise SystemExit(1)
""")
(ROOT/'publish_delivery.py').write_text(s,encoding='utf-8')
print('LOCAL_PUBLICATION_SCRIPT_READY')
