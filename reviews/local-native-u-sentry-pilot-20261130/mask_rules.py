"""CPU-only frozen automatic selection and explicit temporal trust rules."""
import numpy as np
import cv2
def iou(a,b):
    u=np.logical_or(a,b).sum()
    return float(np.logical_and(a,b).sum()/u) if u else 0.
def select(proposals,s):
    rows=[]
    for i,r in enumerate(proposals):
        m=np.asarray(r['segmentation'],bool);area=float(m.mean())
        if not s['min_initial_area_fraction']<=area<=s['max_initial_area_fraction']:continue
        score=float(r['predicted_iou'])*float(r['stability_score'])
        assert np.isfinite(score)
        rows.append((score,int(m.sum()),i,r))
    rows.sort(key=lambda x:(-x[0],-x[1],x[2]));chosen=[]
    for score,area,i,r in rows:
        if any(iou(r['segmentation'],x['segmentation'])>s['initial_mask_nms_iou'] for x in chosen):continue
        chosen.append(dict(r,proposal_index=i,selection_score=score))
        if len(chosen)==s['max_objects']:break
    return chosen
def grid_mask(mask,h):
    a=np.asarray(mask)
    if a.shape!=(360,640) or not np.isfinite(a).all():raise ValueError('Mask identity/shape')
    m=cv2.erode((a>0).astype(np.uint8),np.ones((3,3),np.uint8),iterations=h['erosion_fullres_pixels'])
    return m[::8,::8].astype(bool) # Native BA source center is8*x; not feature setter3+8*x.
def trust(d,quality,object_score,selected_kind,t,c):
    if t<3:return False,'insufficient_history'
    if selected_kind=='kalman':return False,'kalman_no_mask_identity'
    if quality is None or not np.isfinite(quality) or quality<c.rescue_low_confidence:return False,'low_mask_confidence'
    if object_score is None or not np.isfinite(object_score) or object_score<=0:return False,'not_present'
    rescued=selected_kind is not None
    s=d['verification']['candidate' if rescued else 'baseline']
    ok=(s['expected_frames']>=c.reverse_min_history and s['mean_iou'] is not None and s['min_iou'] is not None
        and s['mean_iou']>=c.reverse_min_mean_iou and s['min_iou']>=c.reverse_min_iou and s['coverage']>=c.reverse_min_coverage)
    failure=d['severe_failure'].get('failure_reason','none')
    if failure not in ('none',None,'') and not rescued:ok=False
    return bool(ok),'verified' if ok else 'reverse_or_severe_gate'
