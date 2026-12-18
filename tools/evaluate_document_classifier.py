# -*- coding: utf-8 -*-
"""Evaluate the exported model and audit its effect on the real catalog (read-only)."""
from __future__ import annotations

import argparse
import collections
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
import sys
sys.path.insert(0, str(ROOT))
from lib import catalog, classify, config  # noqa: E402
from lib.document_classifier import DocumentClassifier  # noqa: E402


def score(rows, model, target):
    correct = 0
    accepted = accepted_ok = 0
    dist = collections.Counter()
    errors = []
    for r in rows:
        p = model.predict_task(r, target)
        dist[p["label"]] += 1
        ok = p["label"] == r[target]
        correct += int(ok)
        if not p["needs_review"]:
            accepted += 1; accepted_ok += int(ok)
        if not ok:
            errors.append({"name": r["name"], "expected": r[target], "predicted": p["label"],
                           "probability": p["probability"], "needs_review": p["needs_review"]})
    return {"total": len(rows), "accuracy": round(correct/len(rows), 4), "correct": correct,
            "auto_accepted": accepted, "auto_coverage": round(accepted/len(rows), 4),
            "auto_accuracy": round(accepted_ok/max(1, accepted), 4), "predicted_distribution": dict(dist.most_common()),
            "errors": errors}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=str(ROOT / "models" / "document_classifier_v1.json.gz"))
    ap.add_argument("--out", default=str(ROOT / "reports" / "classification_v1"))
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    model = DocumentClassifier.load(a.model)
    data = ROOT / "training" / "classification" / "v1"
    def rows(name): return [json.loads(x) for x in (data/name).read_text(encoding="utf-8").splitlines() if x.strip()]
    report = {"model_version": model.version, "threshold": model.threshold,
              "heldout": {t: score(rows("test.jsonl"), model, t) for t in ("kind","domain")},
              "real_kind_heldout": score(rows("real_kind_test.jsonl"), model, "kind")}

    cat = catalog.load(); items = catalog.items(cat); rules_cfg = copy.deepcopy(config.CFG)
    rules_cfg["classification"]["document_classifier"]["enabled"] = False
    engine = collections.Counter(); kind = collections.Counter(); domain_advice = collections.Counter()
    changes, samples, predictions = [], [], []
    for x in items:
        rule = classify.classify_extended(x, rules_cfg)
        hybrid = classify.classify_extended(x, config.CFG)
        pred = model.predict(x)
        engine[hybrid["engine"]] += 1; kind[hybrid["kind"]] += 1
        domain_advice[pred["domain"]["label"]] += 1
        rec = {"id": x["id"], "folder": x.get("folder", ""), "name": x["name"],
               "stored_kind": x.get("kind"), "rule_kind": rule["kind"], "final_kind": hybrid["kind"],
               "engine": hybrid["engine"], "confidence": hybrid["confidence"],
               "model_kind": pred["kind"], "domain_advisory": pred["domain"]}
        predictions.append(rec)
        if hybrid["kind"] != rule["kind"]:
            row = {"id": x["id"], "folder": x.get("folder", ""), "name": x["name"],
                   "rule": rule["kind"], "model": hybrid["kind"], "probability": hybrid["confidence"]}
            changes.append(row)
            if len(samples) < 80: samples.append(row)
    report["catalog"] = {"total": len(items), "engine_counts": dict(engine.most_common()),
                         "final_kind_distribution": dict(kind.most_common()),
                         "domain_advisory_only_not_applied": dict(domain_advice.most_common()),
                         "changed_from_rules": len(changes), "changes": changes,
                         "sample_changes": samples}
    (out/"evaluation.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    with (out/"catalog_predictions.jsonl").open("w",encoding="utf-8",newline="\n") as f:
        for r in predictions: f.write(json.dumps(r,ensure_ascii=False,separators=(",",":"))+"\n")
    md=["# Exported model evaluation", "", f"Model {model.version}; abstain threshold {model.threshold:.2f}. Pure-standard-library inference.", "",
        "## Frozen held-out wording (200 examples)", "", "| task | accuracy | auto coverage | auto-accepted accuracy |", "|---|---:|---:|---:|"]
    for t,v in report["heldout"].items(): md.append(f"| {t} | {v['accuracy']:.1%} | {v['auto_coverage']:.1%} | {v['auto_accuracy']:.1%} |")
    md += ["", "## Frozen real-catalog review (95 explicit-evidence rows; split by whole folder)", "",
           f"Kind accuracy **{report['real_kind_heldout']['accuracy']:.1%}**, auto coverage **{report['real_kind_heldout']['auto_coverage']:.1%}**, auto-accepted accuracy **{report['real_kind_heldout']['auto_accuracy']:.1%}**. These labels were created by the AI teacher from explicit wording and are not human gold labels.", "",
           "The domain head is exported for verification but is advisory only and does not overwrite current domain values.", "",
           "## Read-only audit of the real 1626-row catalog", "",
           f"- Final engine counts: `{json.dumps(report['catalog']['engine_counts'],ensure_ascii=False)}`",
           f"- Model accepted a different type than rules for **{len(changes)}** rows.", "", "### First changed rows", "",
           "| folder | name | rules | model | probability |", "|---|---|---|---|---:|"]
    for r in samples[:40]: md.append(f"| {r['folder']} | {r['name']} | {r['rule']} | {r['model']} | {r['probability']:.3f} |")
    md += ["", "These are model decisions, not human-verified accuracy. `catalog_predictions.jsonl` exposes every decision for spot checks.", ""]
    (out/"evaluation.md").write_text("\n".join(md),encoding="utf-8")
    print(json.dumps({"heldout":{k:{x:v[x] for x in ('accuracy','auto_coverage','auto_accuracy')} for k,v in report['heldout'].items()},"real_kind_heldout":{x:report['real_kind_heldout'][x] for x in ('accuracy','auto_coverage','auto_accuracy')},
                      "catalog":{k:report['catalog'][k] for k in ('engine_counts','changed_from_rules')}},ensure_ascii=False))
    return 0


if __name__ == "__main__": raise SystemExit(main())
