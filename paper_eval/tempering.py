"""Two separate nonnegative log-probability weights, learned only from 2025."""
import json
import math
from .catalog import DATA,RESULTS,rows
from .matched import PHYS,OUT,PATH,softmax

VALID=DATA/"validation"
REPORT=RESULTS/"validation"


def temper(predictions, weights):
    a,b=weights
    return softmax({j:a*math.log(s)+b*math.log(predictions["topic"][j])
                    for j,s in predictions["score"].items()})


def fit_pair(examples):
    import numpy as np
    from scipy.optimize import minimize
    from scipy.special import logsumexp
    xs=[]
    target=[]
    for p,truth in examples:
        keys=sorted(p["score"])
        xs.append([[math.log(p[arm][j]) for arm in ("score","topic")] for j in keys])
        target.append(keys.index(truth))
    x=np.asarray(xs)
    y=np.eye(4)[target]
    def objective(w):
        z=x@w
        lp=z-logsumexp(z,axis=1,keepdims=True)
        penalty=w-np.array([1.,0.])
        loss=-np.sum(y*lp)+0.5*(penalty@penalty)
        grad=np.sum((np.exp(lp)-y)[:,:,None]*x,axis=(0,1))+penalty
        return loss,grad
    r=minimize(objective,[1.,0.],jac=True,method="L-BFGS-B",bounds=[(0,None),(0,None)],
               options={"ftol":1e-14,"gtol":1e-10})
    if not r.success:
        raise ArithmeticError(r.message)
    return [float(round(v,9)) for v in r.x]


def learn():
    truth={r["blind"]:r["journal"] for r in rows(PATH/"outcomes.csv")}
    preds=json.loads((OUT/"predictions.json").read_text())
    assert len(truth)==len(preds)==304
    return {name:fit_pair([(r["p"],truth[r["blind"]]) for r in preds
                           if (r["category"] in PHYS)==physics])
            for name,physics in [("physics",True),("astronomy",False)]}
