"""Fixed-pose depth/scale Schur solve in float64; no trajectory GT inputs.

The auxiliary scale-block damping precedes depth elimination, as in the
official HI-SLAM2 schur_solve_mono_prior. The native joint BA is separate.
"""
import numpy as np

def bilinear_basis(height,width,grid_hw=(5,5)):
    gh,gw=grid_hw
    if min(height,width,gh,gw)<2:raise ValueError('Nondegenerate grid required')
    yy,xx=np.meshgrid(np.linspace(0,gh-1-1e-6,height),np.linspace(0,gw-1-1e-6,width),indexing='ij')
    y0=np.floor(yy).astype(int);x0=np.floor(xx).astype(int)
    dy=yy-y0;dx=xx-x0
    basis=np.zeros((height*width,gh*gw),dtype=np.float64);rows=np.arange(height*width)
    for yi,xi,w in [(y0,x0,(1-dy)*(1-dx)),(y0,x0+1,(1-dy)*dx),(y0+1,x0,dy*(1-dx)),(y0+1,x0+1,dy*dx)]:
        basis[rows,(yi*gw+xi).ravel()]+=w.ravel()
    return basis

def alignment_basis(prior,kind,grid=None):
    """Build masked raw-inverse-depth basis; a shift is never a metric distance.

    The grid already spans uniform scale, so hi_shift adds exactly one constant
    column, not another global scale. Invalid prior support stays identically 0.
    """
    p=np.asarray(prior,dtype=np.float64).reshape(-1)
    if not np.isfinite(p).all():raise ValueError('Nonfinite prior')
    if kind=='splat':
        B=np.stack([p,np.ones_like(p)],axis=-1);initial=np.array([1.,0.])
    elif kind in {'hi','hi_shift'}:
        g=np.asarray(grid,dtype=np.float64)
        if g.ndim!=2 or g.shape[0]!=p.size or g.shape[1]!=25 or not np.isfinite(g).all():
            raise ValueError('Expected a finite 5x5 grid basis')
        B=p[:,None]*g;initial=np.ones(25)
        if kind=='hi_shift':
            B=np.column_stack((B,np.ones_like(p)));initial=np.r_[initial,0.]
    else:raise ValueError('Unknown alignment kind')
    B[p<=0]=0
    return B,initial

def solve(Cg,bg,disparity,prior,eta,strength,basis,parameters,alpha=.01,ep=.1,lm=.0001):
    Cg,bg,d,p0,eta,a=[np.asarray(x,dtype=np.float64).reshape(-1) for x in (Cg,bg,disparity,prior,eta,strength)]
    B=np.asarray(basis,dtype=np.float64);s=np.asarray(parameters,dtype=np.float64)
    if B.shape!=(d.size,s.size) or any(x.size!=d.size for x in (Cg,bg,p0,eta,a)):raise ValueError('Shape mismatch')
    if not all(np.isfinite(x).all() for x in [Cg,bg,d,p0,eta,a,B,s]):raise ValueError('Nonfinite system')
    if (Cg<0).any() or (eta<=0).any() or (a<0).any() or (a>1).any():raise ValueError('Invalid normal-equation weights')
    m=p0>0;beta=alpha*a*m;p=B@s;r=d-p
    # At invalid prior pixels preserve the native eta route, not a fabricated target.
    C=Cg+beta+(1-m*a)*eta;w=bg-beta*r
    if (C<=0).any():raise ValueError('Nonpositive disparity curvature')
    H=B.T@(beta[:,None]*B);E=-(B.T*beta);v=B.T@(beta*r)
    Hd=H+np.diag(ep+lm*np.diag(H));Q=1./C
    S=Hd-(E*Q)@E.T;rhs=v-E@(Q*w)
    # Reject a non-SPD reduced system, rather than silently return a zero update.
    L=np.linalg.cholesky(S);ds=np.linalg.solve(L.T,np.linalg.solve(L,rhs));dz=Q*(w-E.T@ds)
    if not np.isfinite(ds).all() or not np.isfinite(dz).all():raise ValueError('Invalid update')
    return dict(ds=ds,dz=dz,new_parameters=s+ds,corrected_prior=B@(s+ds),
        C=C,w=w,Hd=Hd,E=E,v=v,Schur=S,rhs=rhs,
        min_eigenvalue=float(np.linalg.eigvalsh(S).min()),condition=float(np.linalg.cond(S)))
