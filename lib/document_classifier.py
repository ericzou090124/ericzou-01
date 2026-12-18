# -*- coding: utf-8 -*-
"""Pure-standard-library inference for the exported document classifier.

The sklearn trainer exports char n-gram TF-IDF vectors and logistic-regression
weights.  Keeping inference here avoids adding sklearn/numpy to runtime.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
from collections import Counter
from pathlib import Path


def task_text(row: dict, task: str) -> str:
    folder = str(row.get("folder") or "").strip().replace("/", " / ")
    name = str(row.get("name") or "").strip()
    if task == "kind":
        return f"文件 {name} 目录 {folder}"
    if task == "domain":
        return f"目录 {folder} 文件 {name}"
    raise KeyError(task)


class DocumentClassifier:
    schema_version = 1

    def __init__(self, data: dict):
        self.data = data
        self.version = str(data.get("version") or "")
        self.threshold = float(data.get("abstain_probability", 0.6))
        self.tasks = data.get("tasks") or {}

    @classmethod
    def load(cls, path: str | Path) -> "DocumentClassifier":
        with gzip.open(path, "rt", encoding="utf-8") as f:
            obj = json.load(f)
        if obj.get("schema_version") != cls.schema_version:
            raise ValueError(f"unsupported classifier schema: {obj.get('schema_version')}")
        return cls(obj)

    @staticmethod
    def _normalise(text: str) -> str:
        # Matches the default sklearn char analyzer for the ASCII/CJK inputs we
        # train on. Full-width characters are intentionally left unchanged.
        return (text or "").lower()

    @staticmethod
    def _probs(head: dict, text: str) -> list[float]:
        text = DocumentClassifier._normalise(text)
        features = head["features"]
        pos = {g: i for i, g in enumerate(features)}
        counts: Counter[int] = Counter()
        # The trainer uses ngram_range=(1, 3) and analyzer='char'.
        for n in range(1, 4):
            if len(text) < n:
                continue
            for i in range(len(text) - n + 1):
                gram = text[i:i+n]
                j = pos.get(hashlib.sha256(gram.encode("utf-8")).hexdigest())
                if j is not None:
                    counts[j] += 1
        values = []
        norm = 0.0
        idf = head["idf"]
        for j, count in counts.items():
            v = (1.0 + math.log(count)) * idf[j]
            values.append((j, v)); norm += v * v
        norm = math.sqrt(norm) or 1.0
        weights = head["coef"]; intercept = head["intercept"]
        logits = []
        for row, b in zip(weights, intercept):
            logits.append(float(b) + sum(row[j] * v for j, v in values) / norm)
        m = max(logits)
        exps = [math.exp(x-m) for x in logits]
        total = sum(exps) or 1.0
        return [x/total for x in exps]

    def predict_task(self, row: dict, task: str) -> dict:
        head = self.tasks.get(task)
        if not head:
            raise KeyError(task)
        text = task_text(row, task)
        probs = self._probs(head, text)
        ranked = sorted(zip(head["labels"], probs), key=lambda x: -x[1])
        label, prob = ranked[0]
        margin = prob - (ranked[1][1] if len(ranked) > 1 else 0.0)
        return {"label": label, "probability": round(prob, 6), "margin": round(margin, 6),
                "needs_review": prob < self.threshold,
                "alternatives": [{"label": k, "probability": round(v, 6)} for k, v in ranked[1:4]]}

    def predict(self, row: dict) -> dict:
        suffix = Path(str(row.get("name") or "")).suffix.lower()
        out = {"version": self.version, "threshold": self.threshold, "extension": suffix}
        for task in self.tasks:
            out[task] = self.predict_task(row, task)
        return out

    def predict_labels(self, row: dict) -> dict:
        p = self.predict(row)
        return {
            "kind": p["kind"]["label"], "domain": p["domain"]["label"],
            "confidence": round(min(p["kind"]["probability"], p["domain"]["probability"]), 6),
            "needs_review": bool(p["kind"]["needs_review"] or p["domain"]["needs_review"]),
            "engine": "tfidf-logreg-v1", "reason": {
                "kind": p["kind"]["alternatives"], "domain": p["domain"]["alternatives"]},
        }
