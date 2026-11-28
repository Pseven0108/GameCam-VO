# Mathematical and evidence contract

With world-to-camera T_i,T_j, p_i=[(x-cx)/fx,(y-cy)/fy,1], geometric disparity d_i:
v_j=R_ji*p_i+t_ji*d_i, d_projected=d_i/v_j.z, uv_j=project(v_j).
Compare e=abs(log(dm_i/d_i)-log(sample(dm_j)/d_projected)).
A common monocular map scale (translations multiplied by s and geometric disparity divided by s) cancels in e and preserves projection; metric priors remain unchanged.

Occlusion: projected disparity<sample(geometric target disparity)/1.05.
Geometry ambiguity: abs(log(projected/target geometric disparity))>log1.10.
Only comparable observations can count as a prior-ratio conflict (e>log1.20).
Two nearest strictly past linked views within15 input timestamps must both conflict. Then g=.5, otherwise1.

The gate is a consistency heuristic with numerical and self-feedback limitations. It does not identify which frame's prior is wrong, does not estimate metric-depth variance, and does not classify dynamic objects.

Uniform control: a_uniform=a_A5*s with s=sum(m*a_A5*g)/sum(m*a_A5), preserving A5 spatial ordering. Only own-state source-prior mass is matched. Eta-weighted curvature and residual energy are intentionally not falsely claimed equal.
