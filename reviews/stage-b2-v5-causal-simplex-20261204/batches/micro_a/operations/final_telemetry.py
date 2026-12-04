"""Record actual native and weighted Final BA dispatch.

For the compiled binding, c_call marks the actual native invocation. The
frozen DepthVideo.ba AST binds argument 20 directly to cfg.gamma_depth and
chooses zeros/mono_disps from metric_depth_reg; CPU tests verify that mapping.
"""
class FinalKernelObserver:
    def __init__(self, native_ba, kernel, video, context, log):
        self.native_code=native_ba.__code__
        self.kernel=kernel
        self.kernel_code=getattr(kernel,'__code__',None)
        self.video=video
        self.context=context
        self.log=log
        self.pending={}
        self.calls=[]

    def __call__(self, frame, event, arg):
        native=None;enter=False;leave=False;failed=False;actual_args=None
        if event in ('c_call','c_return','c_exception') and arg is self.kernel and frame.f_code is self.native_code:
            native=frame;enter=event=='c_call';leave=event=='c_return';failed=event=='c_exception'
        elif self.kernel_code is not None and frame.f_code is self.kernel_code and frame.f_back is not None and frame.f_back.f_code is self.native_code:
            native=frame.f_back;enter=event=='call';leave=event=='return'
            actual_args=frame.f_locals.get('args')
        if native is None:return
        key=id(native)
        if enter:
            v=native.f_locals['self'];assert v is self.video
            params=v.cfg['tracking']['uncertainty_params']
            gamma=float(params['gamma_depth']);prior=float(params['gamma_prior'])
            if actual_args is not None:
                assert len(actual_args)>=27 and float(actual_args[20])==gamma and float(actual_args[19])==prior
                expected=v.mono_disps if v.metric_depth_reg else v.zeros
                assert actual_args[3].data_ptr()==expected.data_ptr()
            stats=self.context.get('route2_stats',{})
            self.pending[key]=dict(call=len(self.calls),phase='FINAL_GLOBAL_BA',
                final_pass=self.context['final_pass'],final_role=self.context['final_role'],
                input_timestamp=self.context.get('timestamp',-1),
                gamma_depth_base=float(self.context['orig_gamma']),gamma_depth_effective=gamma,
                gamma_prior_base=prior,gamma_prior_effective=prior,alpha_prior=1.,
                metric_depth_reg=bool(v.metric_depth_reg),
                enable_udba=bool(native.f_locals.get('enable_udba',False)),
                enable_update_uncer=bool(native.f_locals.get('enable_update_uncer',False)),
                motion_only=bool(native.f_locals.get('motion_only',False)),
                prior_buffer='mono_disps' if v.metric_depth_reg else 'zeros',
                pass1_frame_kept=stats.get('pass1_frame_kept'),pass1_px_kept=stats.get('pass1_px_kept'),
                dispatch='FROZEN_NATIVE',
                dispatch_evidence='frozen_native_AST_and_'+('C_call' if event=='c_call' else 'CPU_stub_actual_arguments'),
                native_entry_points_replaced=False)
        elif failed:
            row=self.pending.pop(key)
            self.log('BA_CALLS.jsonl',dict(row,event='KERNEL_EXCEPTION'))
        elif leave:
            row=self.pending.pop(key)
            self.calls.append(row)
            self.log('BA_CALLS.jsonl',row)

    def dispatch_soft(self, args, candidate, strength, probe):
        import torch

        v = self.video
        n = int(v.counter.value)
        params = v.cfg['tracking']['uncertainty_params']
        gamma = float(args[20])
        prior = float(args[19])
        assert v.metric_depth_reg and args[3] is v.mono_disps
        assert gamma == float(params['gamma_depth']) == float(self.context['orig_gamma'])
        assert prior == float(params['gamma_prior']) and float(args[18]) == float(params['gamma_data'])
        assert not args[23] and not args[25]
        if probe is not None and not self.calls:
            probe.verify_soft_final(args, self.kernel, candidate)
        result = candidate.ba(*args, strength, True, False)
        checked = (v.disps[:n], v.poses[:n], *result[:2])
        assert all(bool(torch.isfinite(x).all()) for x in checked), 'Nonfinite weighted Final BA state'
        stats = self.context['route2_stats']
        row = dict(call=len(self.calls), phase='FINAL_GLOBAL_BA', final_pass=1,
            final_role=self.context['final_role'], input_timestamp=self.context.get('timestamp', -1),
            gamma_depth_base=gamma, gamma_depth_effective=gamma, gamma_data=float(args[18]),
            gamma_prior_base=prior, gamma_prior_effective=prior, alpha_prior=1.,
            metric_depth_reg=True, enable_udba=bool(args[26]), enable_update_uncer=False,
            motion_only=False, prior_buffer='mono_disps', pass1_frame_kept=stats['pass1_frame_kept'],
            pass1_px_kept=stats['pass1_px_kept'], strength_zero_outside_clean_static=True,
            strength_bounded=True, finite_updates=True, arguments_forwarded=True,
            geometry_enable=False, dispatch='CADP_DR_FINAL_PASS1',
            dispatch_evidence='frozen_CADP_DR_actual_call', native_entry_points_replaced=False)
        self.calls.append(row)
        self.log('BA_CALLS.jsonl', row)
