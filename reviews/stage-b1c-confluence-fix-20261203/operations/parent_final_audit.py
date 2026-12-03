"""Read-only Final BA profiling around the exact frozen parent backend."""
import sys
from final_telemetry import FinalKernelObserver

def wrap(native_backend,native_ba,kernel,context,log):
    def backend(self,*args,**kwargs):
        v=self.video;n=int(v.counter.value)
        gamma=v.cfg['tracking']['uncertainty_params']['gamma_depth']
        metric=v.metric_depth_reg;prior=v.mono_disps
        old=sys.getprofile()
        keys=('orig_gamma','final_pass','final_role')
        saved={k:(k in context,context.get(k)) for k in keys}
        context['orig_gamma']=gamma
        observer=FinalKernelObserver(native_ba,kernel,v,context,log)
        def profile(frame,event,arg):
            context['final_pass']=1 if len(observer.calls)<7 else 2
            context['final_role']='PARENT_FREE_7' if len(observer.calls)<7 else 'PARENT_FREE_12'
            observer(frame,event,arg)
        try:
            sys.setprofile(profile)
            result=native_backend(self,*args,**kwargs)
            assert len(observer.calls)==19
            assert all(not r['metric_depth_reg'] and r['gamma_depth_effective']==gamma for r in observer.calls)
            return result
        finally:
            sys.setprofile(old)
            # Success leaves values untouched. On exceptions restore the same
            # objects/flags that the native backend normally restores on return.
            v.mono_disps=prior;v.metric_depth_reg=metric
            v.cfg['tracking']['uncertainty_params']['gamma_depth']=gamma
            for k,(existed,value) in saved.items():
                if existed:context[k]=value
                else:context.pop(k,None)
            log('PARENT_FINAL_AUDIT.jsonl',dict(event='RESTORED',
                calls=len(observer.calls),profiler_restored=sys.getprofile() is old,
                prior_storage_restored=v.mono_disps is prior,
                metric_depth_reg=v.metric_depth_reg,gamma_depth=gamma,
                native_entry_points_replaced=False))
    return backend

def install(context,log):
    import droid_backends
    from src.depth_video import DepthVideo
    from src.slam import SLAM
    SLAM.backend=wrap(SLAM.backend,context['native_video_ba'],droid_backends.ba,context,log)
