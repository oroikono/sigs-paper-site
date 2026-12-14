"""SIGS KdV artifact: replay archived expressions and optionally run a CPU refit.

Source: https://github.com/oroikono/SIGS/blob/427ab742410b1cebc95cb75d29bb1ac4e5a94ebd/notebooks/demo_pdes.ipynb
(archived KdV search outputs and full-precision fitted expression)
Paper: https://arxiv.org/html/2502.01476v3 (Appendix C.8.1).
Install: python -m pip install numpy scipy
Run: python sigs_kdv_pipeline.py
No checkpoint, downloaded data, or GPU is used; this does not rerun latent search.
"""
import argparse
import numpy as np
from scipy.optimize import least_squares

def grid(nx, nt):
    return np.meshgrid(np.linspace(-10,10,nx), np.linspace(0,1,nt),indexing="ij")

def field(p,x,t):
    a0,a1,d1,c1,k1,a2,d2,c2,k2=p
    z1=np.tanh(k1*(x+d1-c1*t))
    z2=np.tanh(k2*(x+d2-c2*t))
    v1=1-z1*z1
    v2=1-z2*z2
    u=a0+a1*z1+a2*z2*z2
    ux=a1*k1*v1+2*a2*k2*z2*v2
    ut=-c1*a1*k1*v1-c2*2*a2*k2*z2*v2
    uxxx=a1*k1**3*v1*(6*z1*z1-2)+8*a2*k2**3*z2*v2*(3*z2*z2-2)
    return u, ut+6*u*ux+uxxx

def reference(x,t):
    return 2/np.cosh(x-4*t)**2

def metrics(p,x,t):
    u,res=field(p,x,t)
    truth=reference(x,t)
    return {"relative_L2":float(np.linalg.norm(u-truth)/np.linalg.norm(truth)),
            "PDE_RMS":float(np.sqrt(np.mean(res*res))),
            "IC_RMS":float(np.sqrt(np.mean((u[:,0]-truth[:,0])**2)))}

# Stage-I winner exactly as printed, with equivalent reparameterization.
b=(1.024-.969)/2
k=(1.024-.966)/(4*.731)
p0=np.array([1,b,.228,1.597,k,b*b,.228,1.597,k])
# Stage-II fitted expression: archived full-precision notebook, same sign convention.
saved=np.array([1.999994390225555, .0003733572013890584,
    -.0002936158906887291/.0006419361133285876,
    .001355114908303036/.0006419361133285876,-.0006419361133285876,
    -1.999995287376166,
    -2.237376496344365e-7/.9999991223408688,
    3.999986026659992/.9999991223408688,-.9999991223408688])

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--replay-only",action="store_true")
    args=ap.parse_args()
    X,T=grid(256,128)
    baseline=metrics(p0,X,T)
    measured=metrics(saved,X,T)
    print("Archived Stage-I winner (independent check):", baseline)
    print("Archived fitted Stage-II expression:", measured)
    expected=6.628424e-6
    if abs(measured["relative_L2"]-expected)>2e-10:
        raise RuntimeError("Archived relative-L2 replay mismatch")
    if args.replay_only:
        return
    # CPU reimplementation of the coefficient-refinement principle:
    # same reduced tanh family, PDE + initial-profile loss, SciPy rather than
    # upstream JAX/Adam. No boundary loss because the notebook specifies none.
    # Deterministic widened-width restarts; no exact solution or archived
    # fitted coefficients are used in initialization, loss, or stopping.
    x,t=grid(80,30)
    ic=2/np.cosh(x[:,0])**2
    def objective(p):
        u,r=field(p,x,t)
        return np.r_[r.ravel()/np.sqrt(r.size),
            np.sqrt(5)*(u[:,0]-ic)/np.sqrt(ic.size)]
    starts=[p0.copy() for _ in range(4)]
    for p,w in zip(starts[1:],(.35,.6,.9)):
        p[6]=p0[6]
        p[5]=-.5
        p[8]=w
    fits=[least_squares(objective,p,max_nfev=160) for p in starts]
    best=min(fits,key=lambda f:float(f.cost))
    print("CPU refit (new run; not upstream Adam):",metrics(best.x,X,T))
    print("CPU coefficient vector:",best.x)
    print("Starts:",len(starts),"function evaluations:",[i.nfev for i in fits])

if __name__=="__main__":
    main()
