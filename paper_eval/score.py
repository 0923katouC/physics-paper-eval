"""Arithmetic only. No journal data, prestige or text features enter a score."""
import json
import math
from pathlib import Path

RULES = json.loads(Path(__file__).with_name("rubric.json").read_text(encoding="utf8"))
LEAVES = ("S", "I2", "I3", "I4", "V", "D", "P")
STATES = ("通过", "条件性通过", "尚未确立", "不通过", "无法判断")
MISSING = ("不适用", "材料不足")


def grade(x):
    return next(s for t, s in [(90, "非常出色"), (80, "良好"), (70, "较好"), (60, "基本合格"),
                               (40, "不及格"), (20, "不及格·严重不足"), (0, "不及格·极低")] if x >= t)


def score(items, version="v2", *, depth="full", status="无法判断", blockers=()):
    """Calculate a table, in percent. Keep raw precision for downstream analysis."""
    if version not in ("v1", "v2", "C") or depth not in ("full", "panel", "abstract"):
        raise ValueError("unknown rubric or reading depth")
    if status not in STATES:
        raise ValueError("unknown claim status")
    weights = RULES[version]
    if set(items) - set(weights):
        raise ValueError(f"unknown score keys: {sorted(set(items) - set(weights))}")
    active, missing, blocked = {}, {}, []
    for name in weights:
        x = items.get(name)
        if x is None or x in MISSING:
            missing[name] = x if x is not None else "材料不足"
        elif type(x) not in (int, float) or not math.isfinite(x) or not 0 <= x <= 100:
            raise ValueError(f"bad score {name}={x!r}")
        else:
            active[name] = x
    if depth == "abstract":
        blocked.append("仅有摘要")
    if depth == "panel" and version == "C":
        blocked.append("初读不评整体可信度")
    info = {}
    if version != "C":
        inn = [k for k in weights if k.startswith("I")]
        iw = sum(weights[k] for k in inn if k in active)
        icov = 100 * iw / sum(weights[k] for k in inn)
        usable = "I3" in active and icov >= RULES["min_innovation_coverage"]
        info.update(innovation_coverage=icov, innovation=None)
        if usable:
            info["innovation"] = sum(weights[k] * active.get(k, 0) for k in inn) / iw
        else:
            for k in inn:
                if k in active:
                    del active[k]
                    missing[k] = "创新性组未达门槛"
            blocked.append("创新性覆盖不足或 I3 缺失")
        for k in RULES["required"]:
            if k not in active:
                blocked.append(f"{k} 缺失")
    elif blockers:
        blocked.append("决定核心可靠性的证据不全")
    cov = sum(weights[k] for k in active)
    if cov < RULES["min_coverage"]:
        blocked.append("总覆盖率未达门槛")
    total = math.fsum(weights[k] * v for k, v in active.items())
    value = None if blocked else total / cov
    return dict(**info, score=value, coverage=cov, missing=missing, reasons=blocked,
                grade=None if value is None else grade(value), claim_status=status,
                provisional=bool(missing or blockers or depth != "full"),
                bounds=None if blocked else [total / 100, (total + 100 * (100 - cov)) / 100],
                contributions={} if blocked else {k: weights[k] * v / cov for k, v in active.items()})


def panel(items, version="v2"):
    """Restricted seven-leaf, evidence-excerpt scale used by the v1-PDF panel."""
    if set(items) != set(LEAVES):
        raise ValueError("expected S, I2, I3, I4, V, D, P exactly")
    r = score(items, version, depth="panel")
    if r["score"] is None or set(r["missing"]) != {"I1", "H"}:
        raise ValueError("unscorable panel row")
    return r["score"]
