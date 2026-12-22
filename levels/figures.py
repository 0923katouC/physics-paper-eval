"""Same scale, color and plotting rules as the initial matched study."""
import argparse
from pathlib import Path
from paper_eval.catalog import rows
from paired.figures import fields,journals,ecdf
from levels.design import ARMS,OUT


def build(root):
    where=root/"figures"
    journals(list(rows(root/"distribution.csv")),where,ARMS)
    fields(list(rows(root/"metrics.csv")),where,ARMS)
    ecdf(list(rows(root/"papers.csv")),where,ARMS)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=OUT)
    build(p.parse_args().root)
