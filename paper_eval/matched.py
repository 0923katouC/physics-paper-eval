"""Scope-aware four-journal comparison. Separate from the main 34-venue forecast."""
import math
import re
from collections import Counter

from .catalog import CLASS, DATA, RESULTS
from .model import adjusted, normalize

PATH = DATA/"matched"
OUT = RESULTS/"matched"
PHYS = ("gr-qc","hep-ph","hep-th")
ASTRO = ("astro-ph.CO","astro-ph.GA","astro-ph.HE","astro-ph.SR","astro-ph.EP")
POOLS = {c:("PRL","PRD","JHEP","JCAP") if c in PHYS else ("ApJL","ApJ","A&A","MNRAS")
         for c in (*PHYS,*ASTRO)}

OMIT=re.compile(r"\\[a-zA-Z]+|https?://\S+|\b(?:arxiv|jhep|jcap|mnras|phys|rev|physrevlett|physrevd|"
    r"prd|prl|apj|apjl|astronomical journal|astrophysical journal|journal of high energy physics|"
    r"journal of cosmology and astroparticle physics|physical review(?: letters| d)?|"
    r"letters|letter|journal|submitted|publication|accepted|published|publisher|copyright|"
    r"anonymous|manuscript|erratum|preprint|ref|references|authors|appendix|figure|section|fig|table)\b",re.I)


SPELL = {"disc":"disk", "discs":"disks", "haloes":"halos", "centre":"center",
         "centres":"centers","centred":"centered", "behaviour":"behavior","behaviours":"behaviors",
         "colour":"color","colours":"colors","analyse":"analyze","analysed":"analyzed",
         "analysing":"analyzing","modelling":"modeling","modelled":"modeled","favour":"favor",
         "favoured":"favored","favouring":"favoring","catalogue":"catalog","catalogues":"catalogs",
         "polarisation":"polarization","polarised":"polarized","ionisation":"ionization",
         "reionisation":"reionization","parameterisation":"parameterization","characterise":"characterize",
         "characterised":"characterized","neighbour":"neighbor","neighbours":"neighbors",
         "normalisation":"normalization","normalised":"normalized","optimisation":"optimization",
         "generalised":"generalized","generalisation":"generalization","localisation":"localization",
         "flavour":"flavor","flavours":"flavors","realised":"realized","realisation":"realization"}
SPELL.update({"subhaloes":"subhalos", "millimetre":"millimeter", "millimetres":"millimeters",
              "submillimetre":"submillimeter", "metre":"meter", "metres":"meters",
              "ionised":"ionized","ionising":"ionizing", "reionised":"reionized",
              "neutralisation":"neutralization", "catalogues":"catalogs", "favourite":"favorite",
              "kilometres":"kilometers","kilometre":"kilometer", "normalise":"normalize",
              "signalling":"signaling", "tunnelling":"tunneling","specialised":"specialized",
              "parametrised":"parametrized","parameterised":"parameterized","minimise":"minimize",
              "artefact":"artifact","whilst":"while","emphasise":"emphasize","fitted":"fit"})
STYLE = set("""abridged abstract abstracts achieved aim aimed aiming aimless aims analysis analyze analyzed
analyzing appendix appendixfig applied approach approaches appropriate article articles
available by calculated cent compare compared comparison conclusion conclusions confirmed
consider considers consistent context contexts copyright demonstrate demonstrated demonstrates
different discover discovery discuss discussed discussion doi employ examine examined explain
explore explored finally find finding findings finds first focus follows goal goals here
implications implies importantly include including indicate indicates indicating introduction
investigate investigated investigates investigating material method methodologies methodology
methods motivation motivations new notably note objective objectives obtain obtained obtaining
overall paper papers particularly percent percentage perform performed predict prediction
present presented presents previous properties propose proposed proposes published recently
related remarkably report reported reports reserved respectively result results reveals rights
search second secondly section show showed showing shown shows significant significantly
specifically studied studies study substantially suggest suggested suggests summary
supplemental text third use used using way whilst work works""".split())


def tokens(s):
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
    return [SPELL.get(w,w) for w in re.findall(r"\b[a-z]{3,}\b",OMIT.sub(" ",s).lower())
            if SPELL.get(w,w) not in ENGLISH_STOP_WORDS and SPELL.get(w,w) not in STYLE]


def vectorizer(texts,labels):
    """Export JSON weights to support offline inference without sklearn."""
    from inspect import signature
    import warnings
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.exceptions import ConvergenceWarning
    from threadpoolctl import threadpool_limits
    with warnings.catch_warnings(),threadpool_limits(limits=1):
        warnings.simplefilter("error", ConvergenceWarning)
        tf=TfidfVectorizer(tokenizer=tokens,token_pattern=None,lowercase=False,
                           min_df=2,max_features=18000,sublinear_tf=True)
        X=tf.fit_transform(texts)
        penalty = {"alpha":0.25} if "alpha" in signature(LogisticRegression).parameters else {"C":4}
        clf=LogisticRegression(class_weight="balanced",solver="lbfgs",max_iter=500,tol=1e-6,**penalty)
        clf.fit(X,labels)
        if len(clf.classes_)!=4:
            raise ValueError("all four journals are required")
    return dict(labels=list(clf.classes_),n=dict(Counter(labels)),intercept=clf.intercept_.round(10).tolist(),
                terms={t:[float(idf),*row] for t,idf,row in zip(
                    tf.get_feature_names_out(),tf.idf_.round(10),clf.coef_.T.round(10).tolist())})


def logits(words,m):
    values=[((1+math.log(n))*m["terms"][w][0],m["terms"][w][1:])
            for w,n in sorted(words.items()) if w in m["terms"]]
    z=math.sqrt(math.fsum(x**2 for x,_ in values)) or 1
    return {j:m["intercept"][i]+math.fsum(x*r[i] for x,r in values)/z for i,j in enumerate(m["labels"])}


def softmax(x):
    m=max(x.values())
    return normalize({k:math.exp(v-m) for k,v in x.items()})


def journal_scores(train,primary):
    raw=primary["ll"]["norm"]
    by={}
    for r in train:
        if r["S"]:
            by.setdefault(r["journal"],[]).append(adjusted(r["q2"],r["field"],raw["offsets"]))
    shrunk={j:(math.fsum(by[j])+12*raw["means"][CLASS[j]])/(12+len(by[j]))
            for j in sorted(set(sum(POOLS.values(),())))}
    return dict(means=shrunk,variance=raw["variance"],offsets=raw["offsets"])


def classify(cat,words,q,fit,topic):
    scope=logits(words,topic[cat])
    signal={j:-(q-fit["means"][j])**2/(2*fit["variance"]) for j in POOLS[cat]}
    return dict(score=softmax(signal),topic=softmax(scope),
                joint=softmax({j:scope[j]+signal[j] for j in POOLS[cat]}))
