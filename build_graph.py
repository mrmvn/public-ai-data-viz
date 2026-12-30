#!/usr/bin/env python3
"""Validate the CSV files in data/ and build graph.json from them.

Standard library only. Any broken reference, duplicate id or malformed value stops the build.

Usage:
    python build_graph.py && python prep_viz.py
"""

import csv
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
MODALITIES = {"", "text", "code", "image", "audio", "multimodal"}
STAGES = {"", "pre-training", "post-training"}


def read(name):
    with open(os.path.join(DATA, name + ".csv"), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, strict=True))


def validate(orgs, datasets, models, edges):
    errors = []
    ids = {}
    for name, rows in (("organisations", orgs), ("datasets", datasets), ("models", models)):
        ids[name] = {r["id"] for r in rows}
        seen = set()
        for r in rows:
            if not r["id"] or r["id"] in seen:
                errors.append("%s: missing or duplicate id %r" % (name, r["id"]))
            seen.add(r["id"])
            if not r["name"]:
                errors.append("%s: %s has no name" % (name, r["id"]))

    def ref(where, value, target):
        if value and value not in ids[target]:
            errors.append("%s: %r is not in %s.csv" % (where, value, target))

    def url(where, value):
        if value and not re.match(r"https?://\S+$", value):
            errors.append("%s: invalid URL %r" % (where, value))

    for d in datasets:
        where = "datasets/" + d["id"]
        ref(where, d["curator"], "organisations")
        for v in [d["edition_of"], d["based_on"]] + d["has_part"].split(";"):
            ref(where, v, "datasets")
        url(where, d["url"])
        if d["modality"] not in MODALITIES:
            errors.append("%s: unknown modality %r" % (where, d["modality"]))
    for m in models:
        where = "models/" + m["id"]
        ref(where, m["developer"], "organisations")
        ref(where, m["based_on"], "models")
        url(where, m["gpai_summary_url"])
        url(where, m["paper_url"])
        for k in ("publication_date", "knowledge_cutoff"):
            if m[k] and not re.match(r"\d{4}-\d{2}(-\d{2})?$", m[k]):
                errors.append("%s: %s must be YYYY-MM or YYYY-MM-DD, got %r" % (where, k, m[k]))
    seen = set()
    for e in edges:
        where = "trained_on/%s -> %s" % (e["model"], e["dataset"])
        if not e["model"] or not e["dataset"]:
            errors.append(where + ": model and dataset are both required")
        ref(where, e["model"], "models")
        ref(where, e["dataset"], "datasets")
        url(where, e["source_url"])
        if e["stage"] not in STAGES:
            errors.append("%s: unknown stage %r" % (where, e["stage"]))
        key = (e["model"], e["dataset"], e["stage"])
        if key in seen:
            errors.append(where + ": duplicate row")
        seen.add(key)
    if errors:
        raise SystemExit("\n".join(errors))


def full_date(d):
    """Months are plotted on their first day."""
    return (d if len(d) == 10 else d + "-01") + "T00:00:00Z" if d else None


def main():
    orgs, datasets, models, edges = map(read, ("organisations", "datasets", "models", "trained_on"))
    validate(orgs, datasets, models, edges)
    hf = "https://huggingface.co/"
    graph = {
        "models": [{
            "id": m["id"], "label": m["name"],
            "url": m["gpai_summary_url"] or (m["hf_id"] and hf + m["hf_id"]) or m["paper_url"] or None,
            "gpai": m["gpai_summary_url"] or None, "paper": m["paper_url"] or None,
            "publication_date": full_date(m["publication_date"]),
            "knowledge_cutoff": full_date(m["knowledge_cutoff"]),
            "based_on": m["based_on"] or None} for m in models],
        "datasets": [{
            "id": d["id"], "label": d["name"],
            "url": d["url"] or (d["hf_id"] and hf + "datasets/" + d["hf_id"]) or None,
            "edition_of": d["edition_of"] or None, "based_on": d["based_on"] or None} for d in datasets],
        "edges": [{"model": e["model"], "dataset": e["dataset"], "stage": e["stage"] or None}
                  for e in edges]}
    with open(os.path.join(HERE, "graph.json"), "w", encoding="utf-8") as f:
        json.dump(graph, f, indent=2, ensure_ascii=False)
    print("wrote graph.json (%d models, %d datasets, %d edges)" % (len(models), len(datasets), len(edges)))


if __name__ == "__main__":
    main()
