#!/usr/bin/env python3
"""Helper for the weekly "recent notes" update of notes.html.

  python3 scripts/add_recent_notes.py --list [--weeks 2]
      Print new guideline / meta-analysis candidates from the latest weekly
      data files that are not yet cited anywhere in data/notes.json.

  python3 scripts/add_recent_notes.py --add new_notes.json
      new_notes.json = [{"cat": "critical", "pmid": "43123456", "text": "...", "zh": "繁體中文翻譯"}]
      Appends each note to that category's "recent" list (label and title are
      built from the weekly data), bumps "version" and sets "updated" to today.

Standard library only.
"""
import argparse
import datetime as dt
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOTES = os.path.join(ROOT, "data", "notes.json")
WEEKS = os.path.join(ROOT, "data", "weeks")
CATS = ["general", "critical", "pediatric", "ems", "toxicology", "ultrasound",
        "disaster", "hyperbaric", "sports", "geriatric", "neurology", "trauma"]


def load_notes():
    with open(NOTES, encoding="utf-8") as f:
        return json.load(f)


def cited_pmids(notes):
    out = set()
    for c in notes["categories"]:
        for part in ("core", "recent"):
            for n in c[part]:
                for r in n["refs"]:
                    out.add(str(r["pmid"]))
    return out


def week_articles(n_weeks):
    files = sorted(glob.glob(os.path.join(WEEKS, "*.json")))
    arts = {}
    for f in (files[-n_weeks:] if n_weeks else files):
        with open(f, encoding="utf-8") as fh:
            for a in json.load(fh).get("articles", []):
                arts[str(a["pmid"])] = a
    return arts


def journal_if():
    p = os.path.join(ROOT, "data", "journal_metrics.json")
    try:
        with open(p, encoding="utf-8") as f:
            m = json.load(f)
        return {k: (v or {}).get("if", 0) or 0 for k, v in m.items() if isinstance(v, dict)}
    except Exception:
        return {}


def label_for(a):
    au = (a.get("authors") or [""])[0]
    last = au.rsplit(" ", 1)[0] if " " in au else au
    year = (a.get("date") or "")[:4]
    lab = f"{last} et al. {a.get('journal', '')} {year}".strip()
    return lab


def cmd_list(n_weeks):
    notes = load_notes()
    used = cited_pmids(notes)
    jif = journal_if()
    rows = []
    for p, a in week_articles(n_weeks).items():
        if a.get("type") not in ("guideline", "meta") or p in used or not a.get("abstract"):
            continue
        rows.append((a["type"] != "guideline", -jif.get(a.get("journal"), 0), p, a))
    rows.sort()
    for _, negif, p, a in rows:
        concl = ""
        for part in a["abstract"]:
            if part.get("label", "").upper().startswith(("CONCLUSION", "INTERPRETATION")):
                concl = part["text"]
        if not concl:
            concl = a["abstract"][-1]["text"]
        print(f"\n## {p} | {a['type']} | IF~{-negif:.1f} | {a.get('journal')} {a.get('date')} | cats={','.join(a.get('cats', []))}")
        print(a["title"])
        print("CONCLUSION:", concl[:900])
    print(f"\n{len(rows)} candidate(s).", file=sys.stderr)


def cmd_add(path):
    with open(path, encoding="utf-8") as f:
        new = json.load(f)
    notes = load_notes()
    used = cited_pmids(notes)
    arts = week_articles(0)
    bycat = {c["id"]: c for c in notes["categories"]}
    added = 0
    for item in new:
        cat, pmid, text = item["cat"], str(item["pmid"]), item["text"].strip()
        if cat not in bycat:
            sys.exit(f"Unknown category: {cat} (use one of {CATS})")
        if pmid in used:
            print(f"skip {pmid}: already cited")
            continue
        a = arts.get(pmid)
        if not a:
            sys.exit(f"PMID {pmid} not found in data/weeks; add label manually")
        note = {"text": text, "refs": [{"pmid": pmid, "label": label_for(a), "title": a["title"]}]}
        zh = (item.get("zh") or "").strip()
        if zh:
            note["zh"] = zh
        else:
            print(f"warning {pmid}: no zh (Traditional Chinese) text")
        bycat[cat]["recent"].append(note)
        used.add(pmid)
        added += 1
    if added:
        notes["version"] = int(notes.get("version", 0)) + 1
        notes["updated"] = dt.date.today().isoformat()
        with open(NOTES, "w", encoding="utf-8") as f:
            json.dump(notes, f, ensure_ascii=False, indent=1)
    total = sum(len(c["core"]) + len(c["recent"]) for c in notes["categories"])
    print(f"added {added}; total notes {total}; version {notes['version']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--weeks", type=int, default=2)
    ap.add_argument("--add")
    a = ap.parse_args()
    if a.add:
        cmd_add(a.add)
    else:
        cmd_list(a.weeks)
