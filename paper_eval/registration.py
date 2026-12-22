"""Post-lock ISSN correction, separate from the original DOI-prefix baseline."""
import csv
from .catalog import DATA, JOURNALS

with (DATA/"issn.tsv").open(encoding="utf8") as f:
    LOOKUP={issn:r["journal"] for r in csv.DictReader(f,delimiter="\t") for issn in r["issn"].split("|")}

assert set(LOOKUP.values())==set(JOURNALS)


def registered(issn):
    if isinstance(issn,str):
        issn=issn.split("|")
    journals={LOOKUP[i] for i in issn if i in LOOKUP}
    if len(journals)>1:
        raise ValueError(f"inconsistent registration {issn}")
    return next(iter(journals),"OTHER")
