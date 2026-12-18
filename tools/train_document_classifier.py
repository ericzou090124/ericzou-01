# -*- coding: utf-8 -*-
"""Train and export Resource Manager's lightweight document classifier.

Training dependency: scikit-learn (see requirements-training.txt).
Runtime inference deliberately uses only Python's standard library.
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "training" / "classification" / "v1"
DEFAULT_MODEL = ROOT / "models" / "document_classifier_v1.json.gz"
DEFAULT_REPORT = ROOT / "reports" / "classification_v1"


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def task_text(row: dict, task: str) -> str:
    folder = str(row.get("folder") or "").strip().replace("/", " / ")
    name = str(row.get("name") or "").strip()
    # Type is mainly a property of the file name; field/domain benefits more
    # from the enclosing folder.  The markers below are stable and exported.
    if task == "kind":
        return f"文件 {name} 目录 {folder}"
    if task == "domain":
        return f"目录 {folder} 文件 {name}"
    raise KeyError(task)


def export_head(vec, clf) -> dict:
    labels = [str(x) for x in clf.classes_]
    coef = clf.coef_
    intercept = clf.intercept_
    # lbfgs multinomial in sklearn has one row per class. Keep a shape check
    # so a future sklearn change cannot silently corrupt the export.
    if len(labels) == 2 and coef.shape[0] == 1:
        coef = coef.tolist()
        coef = [[-x for x in coef[0]], coef[0]]
        intercept = [-float(intercept[0]), float(intercept[0])]
    else:
        coef = coef.tolist(); intercept = intercept.tolist()
    if len(coef) != len(labels) or any(len(r) != len(vec.vocabulary_) for r in coef):
        raise ValueError("unexpected logistic regression coefficient shape")
    vocab = sorted(vec.vocabulary_, key=vec.vocabulary_.get)
    # Never publish raw n-grams that may come from private group file names.
    # SHA256 makes the exported feature dictionary a one-way opaque identifier;
    # runtime hashes generated n-grams before lookup.
    return {
        "labels": labels,
        "features": [hashlib.sha256(g.encode("utf-8")).hexdigest() for g in vocab],
        "idf": [round(float(x), 8) for x in vec.idf_],
        "coef": [[round(float(x), 7) for x in r] for r in coef],
        "intercept": [round(float(x), 7) for x in intercept],
    }


def metrics(y_true: list[str], y_pred: list[str], labels: list[str]) -> dict:
    support = collections.Counter(y_true)
    per = {}
    for lab in labels:
        tp = sum(a == lab and b == lab for a, b in zip(y_true, y_pred))
        fp = sum(a != lab and b == lab for a, b in zip(y_true, y_pred))
        fn = sum(a == lab and b != lab for a, b in zip(y_true, y_pred))
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        per[lab] = {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f, 4), "support": support[lab]}
    acc = sum(a == b for a, b in zip(y_true, y_pred)) / max(1, len(y_true))
    return {
        "accuracy": round(acc, 4),
        "macro_f1": round(sum(v["f1"] for v in per.values()) / len(labels), 4),
        "weighted_f1": round(sum(v["f1"] * v["support"] for v in per.values()) / max(1, len(y_true)), 4),
        "per_label": per,
        "confusions": [
            {"expected": a, "predicted": b, "count": n}
            for (a, b), n in collections.Counter((a, b) for a, b in zip(y_true, y_pred) if a != b).most_common(15)
        ],
    }


def threshold_sweep(y_true, probs, labels) -> list[dict]:
    rows = []
    for t in (0.0, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.6, 0.7, 0.8):
        accepted = []
        for a, p in zip(y_true, probs):
            top = max(range(len(labels)), key=lambda i: p[i])
            if p[top] >= t:
                accepted.append((a, labels[top]))
        correct = sum(a == b for a, b in accepted)
        rows.append({"threshold": t, "coverage": round(len(accepted)/len(y_true), 4),
                     "accepted_accuracy": round(correct/max(1,len(accepted)), 4), "accepted": len(accepted)})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--model", default=str(DEFAULT_MODEL))
    ap.add_argument("--report-dir", default=str(DEFAULT_REPORT))
    ap.add_argument("--max-features", type=int, default=30000)
    ap.add_argument("--c", type=float, default=4.0)
    ap.add_argument("--threshold", type=float, default=0.50)
    ap.add_argument("--update-config", action="store_true",
                    help="pin the newly exported SHA256 and threshold in config.json")
    a = ap.parse_args()
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        import sklearn
    except ImportError as e:
        raise SystemExit("缺少训练依赖，请执行：python -m pip install -r requirements-training.txt") from e

    data = Path(a.data); model_path = Path(a.model); report_dir = Path(a.report_dir)
    report_dir.mkdir(parents=True, exist_ok=True); model_path.parent.mkdir(parents=True, exist_ok=True)
    train = load_jsonl(data / "train.jsonl"); test = load_jsonl(data / "test.jsonl")
    real_train_path = data / "real_kind_train.jsonl"
    real_test_path = data / "real_kind_test.jsonl"
    real_train = load_jsonl(real_train_path) if real_train_path.is_file() else []
    real_test = load_jsonl(real_test_path) if real_test_path.is_file() else []
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    # A bad split must stop training, not merely lower a metric.
    train_names = {(r["folder"], r["name"]) for r in train}
    leaked = sorted(train_names & {(r["folder"], r["name"]) for r in test})
    if leaked: raise SystemExit(f"train/test exact leakage: {leaked[:3]}")
    overlap_family = sorted({r["family"] for r in train} & {r["family"] for r in test})
    if overlap_family: raise SystemExit(f"train/test family leakage: {overlap_family[:3]}")

    # A fixed timestamp (overridable through SOURCE_DATE_EPOCH) makes identical
    # data/config produce the same compressed artifact byte for byte.
    stamp = os.environ.get("SOURCE_DATE_EPOCH", "1797552000")  # 2026-12-18T00:00:00Z
    trained_at = datetime.fromtimestamp(int(stamp), timezone.utc).isoformat(timespec="seconds")
    exported = {"schema_version": 1, "model_name": "resource-manager-document-classifier",
                "version": "1.0.0", "trained_at": trained_at,
                "trainer": {"library": "scikit-learn", "version": sklearn.__version__,
                            "algorithm": "tfidf-char-1-3 + multinomial logistic regression",
                            "c": a.c, "max_features": a.max_features},
                "dataset": {"name": manifest["name"],"train":len(train),"test":len(test),
                            "real_kind_train":len(real_train),"real_kind_test":len(real_test),
                            "sha256_train": hashlib.sha256((data/"train.jsonl").read_bytes()).hexdigest(),
                            "sha256_test": hashlib.sha256((data/"test.jsonl").read_bytes()).hexdigest(),
                            "sha256_real_kind_train": hashlib.sha256(real_train_path.read_bytes()).hexdigest() if real_train_path.is_file() else "",
                            "sha256_real_kind_test": hashlib.sha256(real_test_path.read_bytes()).hexdigest() if real_test_path.is_file() else ""},
                "tasks": {}, "abstain_probability": a.threshold,
                "limitations": ["seed data are synthetic/curated metadata, not a random sample of production traffic",
                                "domain and kind only; open-ended course subject remains rule-assisted",
                                "threshold must be monitored on real reviewed files before enabling automatic overrides"]}
    report = {"model_version": exported["version"], "dataset": exported["dataset"], "tasks": {}, "training_seconds": 0.0}
    started = time.time()
    for task in ("kind", "domain"):
        task_train = (train + real_train) if task == "kind" else train
        xtr = [task_text(r, task) for r in task_train]; xte = [task_text(r, task) for r in test]
        ytr = [r[task] for r in task_train]; yte = [r[task] for r in test]
        vec = TfidfVectorizer(analyzer="char", ngram_range=(1,3), lowercase=True,
                              min_df=2, max_features=a.max_features, sublinear_tf=True, norm="l2")
        xv = vec.fit_transform(xtr); xvt = vec.transform(xte)
        clf = LogisticRegression(alpha=1.0/a.c, solver="lbfgs", max_iter=3000, class_weight="balanced", random_state=42)
        clf.fit(xv, ytr)
        labels = [str(x) for x in clf.classes_]
        pred_idx = [max(range(len(labels)), key=lambda i: row[i]) for row in clf.predict_proba(xvt)]
        pred = [labels[i] for i in pred_idx]; probs = clf.predict_proba(xvt).tolist()
        m = metrics(yte, pred, labels); m["thresholds"] = threshold_sweep(yte, probs, labels)
        report["tasks"][task] = m
        exported["tasks"][task] = export_head(vec, clf)
        print(f"{task}: accuracy={m['accuracy']} macro_f1={m['macro_f1']} features={len(vec.vocabulary_)} classes={len(labels)}")
    report["training_seconds"] = round(time.time()-started, 3)
    payload = json.dumps(exported, ensure_ascii=False, separators=(",", ":"), sort_keys=False).encode("utf-8")
    with model_path.open("wb") as raw:
        with gzip.GzipFile(filename="document_classifier_v1.json", mode="wb", fileobj=raw, mtime=0) as f:
            f.write(payload)
    sha = hashlib.sha256(model_path.read_bytes()).hexdigest()
    exported["artifact_sha256"] = sha
    # The hash covers the gzip file; do not rewrite the compressed payload afterward.
    report["artifact"] = {"path": str(model_path.relative_to(ROOT)).replace("\\", "/"), "bytes": model_path.stat().st_size,
                          "compressed_payload_bytes": len(payload), "sha256": sha}
    if a.update_config:
        cp = ROOT / "config.json"
        cfg = json.loads(cp.read_text(encoding="utf-8"))
        dc = cfg.setdefault("classification", {}).setdefault("document_classifier", {})
        dc.update({"path": str(model_path.relative_to(ROOT)).replace("\\", "/") if model_path.is_relative_to(ROOT) else dc.get("path", ""),
                   "sha256": sha, "kind_threshold": a.threshold})
        cp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (report_dir/"training_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    md = ["# Classification model v1 training report", "", f"Model SHA256: `{sha}`", "",
          f"Synthetic seed: {len(train)} train + {len(test)} frozen held-out. Extra real reviewed kind examples used only for the kind head: {len(real_train)} train + {len(real_test)} held-out. Domain uses the 800 synthetic rows only.", ""]
    for task, m in report["tasks"].items():
        md += [f"## {task}", "", f"Accuracy **{m['accuracy']:.2%}**, macro-F1 **{m['macro_f1']:.4f}**, weighted-F1 {m['weighted_f1']:.4f}", "",
               "| label | precision | recall | F1 | support |", "|---|---:|---:|---:|---:|"]
        for lab,v in m["per_label"].items(): md.append(f"| {lab} | {v['precision']:.3f} | {v['recall']:.3f} | {v['f1']:.3f} | {v['support']} |")
        md += ["", "| accept threshold | coverage | accepted accuracy |", "|---:|---:|---:|"]
        for v in m["thresholds"]: md.append(f"| {v['threshold']:.2f} | {v['coverage']:.1%} | {v['accepted_accuracy']:.2%} |")
        md += ["", "Largest confusions: " + ", ".join(f"{x['expected']}→{x['predicted']} ({x['count']})" for x in m["confusions"][:6]), ""]
    md += ["These figures measure held-out wording from the same curated synthetic distribution. They are not production accuracy.", ""]
    (report_dir/"training_report.md").write_text("\n".join(md),encoding="utf-8")
    print(f"model={model_path} bytes={model_path.stat().st_size} sha256={sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
