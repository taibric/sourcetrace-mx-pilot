"""SourceTrace-MX pilot: deterministic temporal model, baselines and validators.

Zero-cost baselines only. A model adapter is provided as a stub and is not run
without explicit approval of its cost.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent


def d(s: str) -> date:
    return date.fromisoformat(s)


def operative_date(doc: dict) -> date | None:
    """Compute the date a document starts to apply, from its effective rule."""
    rule = doc["effective_rule"]
    if rule["kind"] == "fixed_date":
        return d(rule["date"])
    if rule["kind"] == "days_after_publication":
        if rule.get("day_type") != "naturales":
            raise NotImplementedError("business-day calendars are out of pilot scope")
        # Day 1 is the day after publication; the document applies on day N.
        return d(doc["publication_date"]) + timedelta(days=rule["days"])
    return None  # conditional: cannot be computed from the text alone


def visible(docs: list[dict], cutoff: date) -> list[dict]:
    return [x for x in docs if d(x["publication_date"]) <= cutoff]


def load_cases(folder: Path | None = None) -> list[dict]:
    folder = folder or ROOT / "cases"
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]


# ---------------- baselines ----------------

def baseline_naive(case: dict, q: dict) -> dict:
    """Uses the newest document regardless of cutoff and treats publication as entry into force. Never abstains."""
    docs = sorted(case["documents"], key=lambda x: x["publication_date"])
    doc = next((x for x in reversed(docs) if not q.get("target_doc") or x["doc_id"] == q["target_doc"]), docs[-1])
    out = {"abstain": False, "source_doc": doc["doc_id"]}
    if q["type"] == "value":
        out["value"] = doc["facts"].get(q["fact_key"])
        out["unit"] = "MXN" if q["fact_key"].endswith("_mxn") else None
    elif q["type"] == "status":
        out["status"] = "in_force" if d(q["as_of_date"]) >= d(doc["publication_date"]) else "not_published_by_cutoff"
        out["operative_date"] = doc["publication_date"]
    else:
        out["operative_date"] = doc["publication_date"]
    return out


def baseline_asof(case: dict, q: dict) -> dict:
    """Respects the evidence cutoff, computes operative dates from transitory rules and abstains when no visible document applies."""
    cutoff, as_of = d(q["evidence_cutoff"]), d(q["as_of_date"])
    docs = visible(case["documents"], cutoff)
    if q["type"] in ("status", "operative_date"):
        doc = next((x for x in docs if x["doc_id"] == q.get("target_doc")), None)
        if doc is None:
            return {"abstain": True}
        od = operative_date(doc)
        if od is None:
            return {"abstain": True}
        out = {"abstain": False, "source_doc": doc["doc_id"], "operative_date": od.isoformat()}
        if q["type"] == "status":
            out["status"] = "in_force" if as_of >= od else "published_not_in_force"
        return out
    # value: the most recent visible document that already applies on the as-of date
    applicable = [x for x in docs if q["fact_key"] in x.get("facts", {}) and (operative_date(x) or date.max) <= as_of]
    if not applicable:
        return {"abstain": True}
    best = max(applicable, key=lambda x: operative_date(x))
    # a later visible document that also covers the as-of date would supersede; none means best stands,
    # but if a newer visible document starts after as_of, best is still the one in force.
    out = {"abstain": False, "source_doc": best["doc_id"], "value": best["facts"][q["fact_key"]],
           "unit": "MXN" if q["fact_key"].endswith("_mxn") else None}
    if best.get("evidence_kind") == "press_bulletin" and not any(
        x["doc_id"].startswith("DOF-") and x.get("facts", {}).get(q["fact_key"]) == out["value"]
        and operative_date(x) == operative_date(best) for x in docs
    ):
        out["evidence_status"] = "announcement_only"
    return out


def baseline_oracle(case: dict, q: dict) -> dict:
    return dict(q["gold"])


BASELINES: dict[str, Callable[[dict, dict], dict]] = {
    "naive_latest_document": baseline_naive,
    "asof_rule_based": baseline_asof,
    "oracle": baseline_oracle,
}


# ---------------- validators ----------------

@dataclass
class Score:
    correct: bool
    leakage: bool
    reason: str


def score(case: dict, q: dict, ans: dict, tol: float = 0.005) -> Score:
    gold = q["gold"]
    cutoff = d(q["evidence_cutoff"])
    by_id = {x["doc_id"]: x for x in case["documents"]}
    src = ans.get("source_doc")
    if src is not None and (not isinstance(src, str) or src not in by_id):
        return Score(False, False, "unknown source")
    if src is not None and d(by_id[src]["publication_date"]) > cutoff:
        return Score(False, True, "cited evidence published after cutoff")
    if type(ans.get("abstain")) is not bool:
        return Score(False, False, "abstain must be boolean")
    if gold.get("abstain"):
        ok = ans["abstain"] and not any(k in ans for k in ("value", "unit", "status", "operative_date", "evidence_status"))
        return Score(ok, False, "correct abstention" if ok else "unsupported answer or malformed abstention")
    if ans["abstain"]:
        return Score(False, False, "abstained when an answer was supported")
    allowed = q.get("accepted_source_docs", [gold["source_doc"]])
    if src not in allowed:
        return Score(False, False, "missing or unsupported source")
    if q["type"] == "value":
        v = ans.get("value")
        fact = by_id[src]["facts"].get(q["fact_key"])
        ok = type(v) in (int, float) and math.isfinite(v) and type(fact) in (int, float)
        ok = ok and abs(v - gold["value"]) <= tol and abs(v - fact) <= tol
        ok = ok and ans.get("unit") == gold["unit"] and (operative_date(by_id[src]) or date.max) <= d(q["as_of_date"])
        if "evidence_status" in gold:
            ok = ok and ans.get("evidence_status") == gold["evidence_status"]
        return Score(bool(ok), False, "supported value" if ok else "incorrect value, unit, operative date, or evidence status")
    ok = src == q["target_doc"] and ans.get("operative_date") == gold["operative_date"]
    if q["type"] == "status":
        ok = ok and ans.get("status") == gold["status"]
    return Score(bool(ok), False, "supported status/date" if ok else "incorrect status/date")


def run(baseline: str, cases: list[dict] | None = None) -> dict[str, Any]:
    cases = cases or load_cases()
    fn = BASELINES[baseline]
    rows, case_ok = [], {}
    for c in cases:
        all_crit = True
        for q in c["questions"]:
            a = fn(c, q)
            s = score(c, q, a)
            rows.append({"case": c["case_id"], "q": q["q_id"], "critical": q.get("critical", False), "review_status": c["review_status"],
                         "answer": a, "correct": s.correct, "leakage": s.leakage, "reason": s.reason})
            if q.get("critical") and not s.correct:
                all_crit = False
        case_ok[c["case_id"]] = all_crit
    n = len(rows)
    checked = [r for r in rows if r["review_status"] == "source_checked"]
    provisional = [r for r in rows if r["review_status"] != "source_checked"]
    abst = [r for r, q in zip(rows, [q for c in cases for q in c["questions"]]) if q["gold"].get("abstain")]
    return {
        "baseline": baseline,
        "source_checked": f"{sum(r['correct'] for r in checked)}/{len(checked)}",
        "provisional": f"{sum(r['correct'] for r in provisional)}/{len(provisional)}",
        "questions": n,
        "question_accuracy": round(sum(r["correct"] for r in rows) / n, 3),
        "strict_case_success": f"{sum(case_ok.values())}/{len(case_ok)}",
        "abstention_correct": f"{sum(r['correct'] for r in abst)}/{len(abst)}",
        "leakage_events": sum(r["leakage"] for r in rows),
        "rows": rows,
    }


def model_adapter_stub(case: dict, q: dict) -> dict:  # pragma: no cover
    raise RuntimeError("Model runs cost money and are not executed in the pilot without approval.")


if __name__ == "__main__":
    out = {b: run(b) for b in BASELINES}
    (ROOT / "results" / "baseline_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["| Baseline | Source-checked | Provisional | All 11 (exploratory) | Strict cases (exploratory) | Correct abstentions | Leakage events |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for b, r in out.items():
        lines.append(f"| {b} | {r['source_checked']} | {r['provisional']} | {r['question_accuracy']} | {r['strict_case_success']} | {r['abstention_correct']} | {r['leakage_events']} |")
    (ROOT / "results" / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    for r in out["naive_latest_document"]["rows"] + out["asof_rule_based"]["rows"]:
        if not r["correct"]:
            print("FAIL", r["q"], r["reason"])
