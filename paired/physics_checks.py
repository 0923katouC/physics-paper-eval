"""Direct consistency checks of two equations selected during the reading-depth audit.

Calculations are small independent examples. They do not reproduce the authors'
data analyses or use venue labels, automatic merit scores or citation counts.
"""
from pathlib import Path
import math
import argparse
import numpy as np
from paired.draw import OUT
from paper_eval.catalog import write


def likelihood():
    xobs=1.0
    sigma=.5
    eta=.3
    h=1e-5
    def logq(t):
        return -.5*((xobs-t)/sigma)**2
    slope=(logq(eta+h)-logq(eta-h))/(2*h)
    score_noise=-(xobs-eta)/(sigma**2)
    chain=-score_noise
    assert math.isclose(slope,chain,abs_tol=1e-9)
    assert slope*score_noise<0
    return dict(observed=xobs,model=eta,noise_sd=sigma,step=h,
                finite_difference=slope,chain_rule=chain,noise_gradient=score_noise)


def fisher_test(d,t,theta,*,embedded=False):
    """For a localized walk with diagonal spin phase, use a joint basis
    indexed by the orthogonal coin labels and corresponding positions.
    """
    spin=(d-1)/2
    labels=np.arange(-spin,spin+1,dtype=float)
    if embedded:
        labels[:]=0
        labels[0]=-.5
        labels[-1]=.5
    state=np.zeros(d,complex)
    state[0]=1/np.sqrt(2)
    state[-1]=np.exp(.71j)/np.sqrt(2)
    def psi(a):return state*np.exp(-1j*t*a*labels)
    amp=psi(theta)
    h=1e-6
    der=(psi(theta+h)-psi(theta-h))/(2*h)
    num=4*(np.vdot(der,der).real-abs(np.vdot(amp,der))**2)
    expected=float(t*t if embedded else (d-1)**2*t**2)
    assert math.isclose(num,expected,rel_tol=1e-8)
    # The two occupied spatial positions of the extreme labels are distinct at t>0.
    probs=abs(amp)**2
    dp=(abs(psi(theta+h))**2-abs(psi(theta-h))**2)/(2*h)
    ix=probs>0
    classical=sum((dp[ix]**2)/probs[ix])
    assert classical<1e-13
    return dict(D=d,t=t,theta=theta,encoding="embedded" if embedded else "spin",
                expected_joint=expected,numeric_joint=float(num),numeric_position=float(classical))


def main(dest):
    dest.mkdir(exist_ok=True,parents=True)
    write(dest/"gradient_example.csv",[likelihood()])
    write(dest/"walk_example.csv",[fisher_test(d,t,.37,embedded=e)
            for d in (2,3,4,5) for t in (1,3,7) for e in (False,True)])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dest",type=Path,default=OUT)
    main(p.parse_args().dest)
