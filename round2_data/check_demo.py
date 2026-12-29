"""Reference calculations for the BrainBytes synthetic fixture. Runs offline.
Use Python 3.11+ and optionally --ml with scikit-learn installed.
This checks the fixture and a benchmark, not an application or payment gateway.
"""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from itertools import combinations
from math import log
from pathlib import Path
from statistics import mean, median

DEMO = Path(__file__).resolve().parent
CUT = date(2026, 7, 1)


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def load():
    with (DEMO / "history.csv").open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for k in ("issued_on", "due_on", "fully_paid_on"):
            row[k] = date.fromisoformat(row[k])
        row["gross_paise"] = int(row["gross_paise"])
        check(row["issued_on"] <= min(row["due_on"], row["fully_paid_on"]), "Date error")
        check(row["gross_paise"] > 0, "Nonpositive historical invoice")
    return rows, json.loads((DEMO / "scenario.json").read_text(encoding="utf8"))


def late(row):
    return int(row["fully_paid_on"] > row["due_on"])


def inputs(row, history):
    """Only use deadlines already passed by the start of the issue date.
    Late status is knowable then, even if the eventual payment date is not.
    """
    known = [r for r in history if r["due_on"] < row["issued_on"]]
    prior = (1 + sum(map(late, known))) / (2 + len(known))
    buyer = [r for r in known if r["customer_id"] == row["customer_id"]]
    count = len(buyer)
    missed = sum(map(late, buyer))
    rate = (missed + 4 * prior) / (count + 4)
    features = [rate, log(1 + count), log(row["gross_paise"] / 100),
                (row["due_on"] - row["issued_on"]).days,
                int(row["due_on"].weekday() >= 5)]
    return prior, features, missed, count


def evaluate(history, new_row, ml):
    train = [r for r in history if r["due_on"] < CUT]
    hold = [r for r in history if r["issued_on"] >= CUT]
    check(len(train) > 0 and len(hold) > 0, "Empty split")
    y = [late(r) for r in hold]
    vx = [inputs(r, history) for r in hold]
    prior, new_x, missed, count = inputs(new_row, history)
    check((missed, count) == (6, 8), "Unexpected buyer history")
    print(f"\nSynthetic data only. {len(train)} train, {len(hold)} holdout, "
          f"{len(history)-len(train)-len(hold)} straddle the cutoff.")
    print(f"Holdout late count {sum(y)} / {len(y)}. Brier score, lower is better.")
    print(f"Kurinji at issue: {missed}/{count} late. Smoothed estimate {new_x[0]:.1%}.")
    preds = {"Rolling pooled rate": [v[0] for v in vx],
             "Smoothed buyer rate": [v[1][0] for v in vx]}
    if ml:
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
        model.fit([inputs(r, history)[1] for r in train], [late(r) for r in train])
        preds["Logistic regression"] = model.predict_proba([v[1] for v in vx])[:, 1]
        print(f"Optional logistic estimate for Kurinji: {model.predict_proba([new_x])[0,1]:.1%}.")
    for name, p in preds.items():
        check(len(p) == len(y) and all(0 <= v <= 1 for v in p), "Invalid scores")
        print(f"{name:24} {mean((float(a)-b)**2 for a, b in zip(p,y)):.4f}")


def as_dates(row):
    return {**row, **{k: date.fromisoformat(row[k]) for k in ("issued_on", "due_on")}}


def forecast_date(row, history, today):
    observed = [(r["fully_paid_on"]-r["due_on"]).days for r in history
                if r["customer_id"] == row["customer_id"] and r["fully_paid_on"] < today]
    check(bool(observed), "This fixture expects history for all five named buyers")
    return max(today, row["due_on"] + timedelta(days=round(median(observed))))


def plan(gap, candidates):
    # Exhaustive only for this tiny fixture. Each amount is collectable face value.
    options = (s for n in range(len(candidates)+1) for s in combinations(sorted(candidates), n))
    def key(s):
        balance = sum(candidates[i] for i in s) - gap
        return (max(0, -balance), len(s), max(0, balance), s)
    return min(options, key=key)


def reference(history, fixture):
    check(fixture["synthetic"] and fixture["currency"] == "INR", "Expected synthetic INR")
    today = date.fromisoformat(fixture["as_of"][:10])
    check(all(r["fully_paid_on"] < today for r in history), "Unexpected future history")
    check(len(history) == len({r["invoice_id"] for r in history}) == 1000, "History mismatch")
    existing = list(map(as_dates, fixture["open_invoices"]))
    new = as_dates(fixture["ocr_expected_only"])
    check(new["invoice_id"] not in {r["invoice_id"] for r in existing}, "Duplicate import")
    check(forecast_date(new, history, today) == date(2027,1,2), "Unexpected median forecast")
    eligible = {c["id"] for c in fixture["customers"] if c["allow_demo_contact"]}
    def snapshot(items, available=0, paused=()):
        closing = (fixture["opening_available_paise"] + available -
                   sum(o["amount_paise"] for o in fixture["obligations"]
                       if date.fromisoformat(o["due_on"]) == today))
        candidates = defaultdict(int)
        for row in items:
            if row["disputed"]:
                continue
            cid = row["customer_id"]
            balance = row["gross_paise"] - row["prior_paid_paise"]
            if row["invoice_id"] == new["invoice_id"]:
                balance -= available
            check(balance >= 0, "Overpayment")
            if forecast_date(row, history, today) <= today:
                closing += balance
            elif balance and row["due_on"] <= today and cid in eligible and cid not in paused:
                candidates[cid] += balance
        return closing, plan(max(0, -closing), candidates)
    before = snapshot(existing)
    after = snapshot(existing+[new])
    p1, p2 = fixture["simulated_receipts_paise"]
    partial = snapshot(existing+[new], p1, paused=("C001",))
    full = snapshot(existing+[new], p1+p2)
    check(before == (-5200000, ("C002","C003")), "Before OCR")
    check(after == (-5200000, ("C001",)), "After OCR")
    check(partial == (-2000000, ("C002",)), "After partial with cooldown")
    check(full == (0, ()), "After both available receipts")
    check(new["gross_paise"] - new["prior_paid_paise"] == p1+p2, "Balance mismatch")
    check(after[0]-8000000 == -13200000 and full[0]-8000000 == -8000000, "Stress case")
    names = {c["id"]: c["name"] for c in fixture["customers"]}
    for label, (bal, contacts) in zip(("Before scan","After scan","After INR 32,000","After INR 52,000"),(before,after,partial,full)):
        pretty = ", ".join(names[cid] for cid in contacts) or "none"
        print(f"{label:19} closing INR {bal//100:>9,}   candidates: {pretty}")
    return new


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ml", action="store_true", help="Also run the scikit-learn benchmark")
    args = parser.parse_args()
    history, fixture = load()
    new_row = reference(history, fixture)
    evaluate(history, new_row, args.ml)
