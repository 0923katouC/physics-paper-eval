"""Small standalone reading console for one reviewer. It only knows its own packets."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "reviews.jsonl"
NAMES = {"T":"理论","M":"方法","N":"数值","O":"观测","E":"实验","D":"数据","X":"弃评"}


def data():
    return [json.loads(s) for s in (ROOT / "cards.jsonl").read_text(encoding="utf8").splitlines()]


def saved():
    if not OUT.exists(): return []
    return [json.loads(s) for s in OUT.read_text(encoding="utf8").splitlines() if s.strip()]


def decode(line, cards, pos):
    n,task,values,ref,mark,note = line.strip().split(maxsplit=5)
    i = int(n)
    if i!=pos or i<1 or i>len(cards):
        raise ValueError(f"Need consecutive number {pos}, received {i}. Batch not written.")
    card = cards[i-1]
    if task not in NAMES or mark not in ("-","L","R"):
        raise ValueError(f"Line {i} requires a task and flag")
    if task=="X":
        if not values==ref=="-":
            raise ValueError(f"Abstain with X - - on {i}")
        score=[]
        refs=[]
    else:
        if not card["eligible"]:
            raise ValueError(f"Line {i} is flagged as insufficient, use X - -")
        score=[int(u) for u in re.split("[,，]",values)]
        refs=[int(u) for u in re.split("[,，]",ref)]
        if len(score)!=7 or min(score)<0 or max(score)>100:
            raise ValueError(f"Line {i} needs seven integers between 0 and 100")
        if not refs or min(refs)<1 or max(refs)>len(card["items"]):
            raise ValueError(f"Line {i} needs valid fragment numbers from 1 to {len(card['items'])}")
    if len(note)<8 or note[0] in "=+-@" or '"' in note[:1] or "<|" in note:
        raise ValueError(f"Line {i} needs the physical finding and its qualification in Chinese")
    return dict(n=i,alias=card["alias"],task=task,values=score,refs=refs,flag=mark,note=note)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["status","read","next","submit","rubric"])
    p.add_argument("n",type=int,nargs="?")
    p.add_argument("end",type=int,nargs="?")
    a=p.parse_args()
    if a.action=="rubric":
        s=(ROOT/"rubric.txt").read_text(encoding="utf8").splitlines()
        print("\n".join(s[(a.n or 1)-1:a.end or len(s)]))
        return
    cards=data()
    old=saved()
    if a.action=="submit":
        new=[]
        for line in sys.stdin:
            if line.strip():
                new.append(decode(line,cards,len(old)+len(new)+1))
        if not new:
            raise ValueError("No lines received")
        with OUT.open("a",encoding="utf8") as f:
            for r in new:
                f.write(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n")
        old+=new
    if a.action in ("submit","status"):
        print(f"{len(old)} / {len(cards)} complete")
        if len(old)==len(cards):
            print("Done",hashlib.sha256(OUT.read_bytes()).hexdigest())
        elif len(cards)>len(old):
            print("Next",len(old)+1)
    else:
        start=len(old)+1 if a.action=="next" else a.n
        if start is None:raise ValueError("Choose a row")
        end=min(len(cards),start+(a.n or 6)-1 if a.action=="next" else (a.end or start))
        if start>len(cards):print("End of available cards")
        for i in range(start,end+1):
            c=cards[i-1]
            print(f"\n===== {i}  {c['year']} =====")
            if not c["eligible"]:print("无足够正文，必须弃评")
            for k,t in enumerate(c["items"],1):
                print(f"[{k}] {t}")


if __name__=="__main__":
    main()
