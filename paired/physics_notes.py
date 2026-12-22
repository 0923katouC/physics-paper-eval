"""Resolve the three numerical case discussions only after the original outcome lock."""
from paired.draw import TABLE,OUT,ROOT,HERE,BATCHES,engines
from paper_eval.catalog import rows

CASES=(("LENS","强透镜推断","9fe111b6e40c"),("WALK","离散量子行走","07f16f068cbd"),("FLOW","旋转湍流","0a31acf97abc"))


def main():
    docs={r["blind"]:r["id"] for r in rows(TABLE/"outcomes.csv") if r["long_form"]=="1"}
    table=tuple(rows(OUT/"long.csv"))
    template=(HERE/"physics-notes.zh.in").read_text(encoding="utf8")
    lines=["| 论文 | 评阅 | 原版 | v2.1 | 证据分档 |","|---|---|---:|---:|---:|"]
    for key,label,b in CASES:
        i=docs[b]
        template=template.replace("{{"+key+"}}",i)
        for e in engines():
            values={r["arm"]:r for r in table if r["id"]==i and r["reader"]==e}
            display=lambda x:f"{float(x):.1f}" if x!="" else "弃评"
            line=[f'[{label}](https://arxiv.org/abs/{i})',"首评" if e=="codex" else "重评"]
            for arm in BATCHES:
                q=values[arm]
                line.append(display(q["short"])+" → "+display(q["long"]))
            lines.append("| "+" | ".join(line)+" |")
    result=template.replace("{{SCORES}}","\n".join(lines))
    assert "{{" not in result
    (ROOT/"docs/paired-physics.zh.md").write_text(result,encoding="utf8")


if __name__=="__main__":main()
