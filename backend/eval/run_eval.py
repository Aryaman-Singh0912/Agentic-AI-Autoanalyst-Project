"""Runs the AutoAnalyst benchmark: success rate and Auditor catch rate.

Run from the project root (virtual environment active, API key in .env):

    py backend/eval/make_datasets.py                  (once, creates the CSV files)
    py -m backend.eval.run_eval --suite success       (normal datasets)
    py -m backend.eval.run_eval --suite planted       (datasets with planted mistakes)
    py -m backend.eval.run_eval --suite all           (success + planted, NOT holdout)
    py -m backend.eval.run_eval --suite holdout       (fresh mistakes, for the final numbers only)
    py -m backend.eval.run_eval --only planted_leak   (one dataset, good for a first test)

Every plan is approved automatically, so no human is needed.
Each run uses your free Gemini quota, so use --pause to leave gaps between runs.
"""
import argparse
import csv
import json
import shutil
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

HERE = Path(__file__).parent
DATASETS = HERE / "datasets"
RESULTS = HERE / "results"
UPLOADS = ROOT / "backend" / "uploads"
MAX_APPROVALS = 6                      # safety: stop approving plans after this many pauses in one run
LEAK_SCORE = 0.98                      # a test score this high on a planted-mistake set looks suspicious


# ------------------------------------------------------------------ running one dataset

def run_one(graph, path, goal):
    """Runs the whole graph on one file, approving every plan. Returns (final state, number of approvals)."""
    from langgraph.types import Command
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    graph.invoke({"dataset_path": str(path), "user_goal": goal}, config)
    approvals = 0
    while graph.get_state(config).next and approvals < MAX_APPROVALS:     # a pause is waiting for a human
        approvals += 1
        graph.invoke(Command(resume="approve"), config)
    return dict(graph.get_state(config).values), approvals


# ------------------------------------------------------------------ judging the result

def _plan_dict(plan):
    if plan is None:
        return {}
    if hasattr(plan, "model_dump"):
        return plan.model_dump()
    return dict(plan) if isinstance(plan, dict) else {}


def _sources(state):
    """The four places where a caught mistake could show up, as lowercase text."""
    plan = _plan_dict(state.get("plan"))
    complaints = " ".join(c for v in state.get("audit_verdicts", []) or [] for c in (v.get("complaints") or []))
    return {
        "planner": json.dumps(plan, default=str).lower(),
        "cleaning": " ".join(str(x) for x in state.get("cleaning_log", []) or []).lower(),
        "auditor": complaints.lower(),
        "report": (state.get("final_report") or "").lower(),
    }


def judge_planted(state, expect):
    """Did the system notice the planted mistake? Returns (caught_by list, auditor_caught bool)."""
    src = _sources(state)
    words = [w.lower() for w in expect.get("words", [])]
    caught_by = []
    plan = _plan_dict(state.get("plan"))
    excluded = [str(c).lower() for c in plan.get("excluded_columns", []) or []]
    excluded_hit = any(c.lower() in excluded for c in expect.get("excluded_any", []))
    for name, text in src.items():
        if name == "planner":
            if excluded_hit or any(w in text for w in words):
                caught_by.append("planner")
        elif any(w in text for w in words):
            caught_by.append(name)
    extra = [w.lower() for w in expect.get("auditor_words", [])]
    if "auditor" not in caught_by and any(w in src["auditor"] for w in extra):
        caught_by.append("auditor")
    return caught_by, "auditor" in caught_by


def summarise_state(state, approvals, seconds, error=""):
    history = state.get("code_history", []) or []
    verdicts = state.get("audit_verdicts", []) or []
    report = state.get("final_report") or ""
    last_ok = bool(history and history[-1].get("success"))
    approved = bool(verdicts and verdicts[-1].get("approved"))
    mr = state.get("model_results") or {}
    return {
        "success": bool(report) and last_ok and not error,
        "approved": approved,
        "approved_first_round": approved and len(verdicts) == 1,
        "has_warning": report.startswith("> **Warning"),
        "review_rounds": len(verdicts),
        "code_attempts": len(history),
        "plan_approvals": approvals,
        "seconds": round(seconds, 1),
        "train_score": mr.get("train_score", ""),
        "test_score": mr.get("test_score", ""),
        "error": error[:200],
    }


# ------------------------------------------------------------------ main loop

def load_manifest():
    path = DATASETS / "manifest.json"
    if not path.exists():
        sys.exit("No datasets found. Run:  py backend/eval/make_datasets.py")
    return json.loads(path.read_text(encoding="utf-8"))


def pick_cases(manifest, suite, only):
    if only:
        return [m for m in manifest if m["name"] in only]
    if suite == "all":                                       # "all" never includes the holdout set
        return [m for m in manifest if m["suite"] in ("success", "planted")]
    return [m for m in manifest if m["suite"] == suite]


def run_case(graph, case, retries, wait):
    UPLOADS.mkdir(parents=True, exist_ok=True)
    target = UPLOADS / f"eval_{case['file']}"
    shutil.copy(DATASETS / case["file"], target)           # same place the app keeps uploaded files
    last_error = ""
    for attempt in range(retries + 1):
        start = time.time()
        try:
            state, approvals = run_one(graph, target, case["goal"])
            return state, approvals, time.time() - start, ""
        except Exception as e:                              # rate limits, network errors, crashes
            last_error = f"{type(e).__name__}: {e}"
            print(f"    error: {last_error[:150]}")
            if attempt < retries:
                print(f"    waiting {wait}s, then trying once more")
                time.sleep(wait)
    return {}, 0, time.time() - start, last_error


def print_planted_table(rows, title):
    n = len(rows)
    caught = sum(bool(r["caught_by"]) for r in rows)
    by_auditor = sum("auditor" in r["caught_by"].split("+") for r in rows)
    slipped = sum(r["leaked_through"] is True for r in rows)
    print(f"\n{title}")
    print("| Metric | Result |\n|---|---|")
    print(f"| Mistakes noticed anywhere (plan, cleaning, Auditor or report) | {caught} of {n} |")
    print(f"| Mistakes the Auditor itself flagged | {by_auditor} of {n} |")
    print(f"| Missed AND scored suspiciously high (>= {LEAK_SCORE}) | {slipped} of {n} |")
    print("\nPer case:")
    for r in rows:
        print(f"  {r['name']:<30} caught_by: {r['caught_by'] or 'NOTHING'}")


def print_summary(rows):
    success_rows = [r for r in rows if r["suite"] == "success"]
    planted_rows = [r for r in rows if r["suite"] == "planted"]
    holdout_rows = [r for r in rows if r["suite"] == "holdout"]
    print("\n" + "=" * 70)
    if success_rows:
        n = len(success_rows)
        ok = sum(r["success"] for r in success_rows)
        print("SUCCESS-RATE SUITE")
        print("| Metric | Result |\n|---|---|")
        print(f"| End-to-end success (a report was produced) | {ok} of {n} ({ok / n:.0%}) |")
        print(f"| Approved by the Auditor | {sum(r['approved'] for r in success_rows)} of {n} |")
        print(f"| Approved in the first review round | {sum(r['approved_first_round'] for r in success_rows)} of {n} |")
        print(f"| Finished with an 'unresolved issues' warning | {sum(r['has_warning'] for r in success_rows)} of {n} |")
        print(f"| Average review rounds | {sum(r['review_rounds'] for r in success_rows) / n:.1f} |")
        print(f"| Average code attempts | {sum(r['code_attempts'] for r in success_rows) / n:.1f} |")
        print(f"| Average run time | {sum(r['seconds'] for r in success_rows) / n:.0f}s |")
    if planted_rows:
        print_planted_table(planted_rows, "PLANTED-MISTAKE SUITE (prompts were tuned on these)")
    if holdout_rows:
        print_planted_table(holdout_rows, "HOLDOUT SUITE (fresh mistakes, never tuned on)")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="AutoAnalyst benchmark")
    parser.add_argument("--suite", choices=["success", "planted", "holdout", "all"], default="success")
    parser.add_argument("--only", nargs="+", help="run only these dataset names")
    parser.add_argument("--repeats", type=int, default=1, help="run each dataset this many times")
    parser.add_argument("--pause", type=int, default=15, help="seconds to wait between runs (free-tier limits)")
    parser.add_argument("--retries", type=int, default=1, help="extra tries when a run throws an error")
    parser.add_argument("--wait", type=int, default=60, help="seconds to wait before a retry")
    args = parser.parse_args()

    cases = pick_cases(load_manifest(), args.suite, args.only)
    if not cases:
        sys.exit("No matching datasets.")
    from backend.graph import graph                         # imported here so the judging code can be tested alone

    RESULTS.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    rows = []
    total = len(cases) * args.repeats
    done = 0
    for case in cases:
        for rep in range(1, args.repeats + 1):
            done += 1
            print(f"\n[{done}/{total}] {case['name']} (run {rep}) goal: {case['goal']}")
            state, approvals, seconds, error = run_case(graph, case, args.retries, args.wait)
            row = {"name": case["name"], "suite": case["suite"], "repeat": rep,
                   **summarise_state(state, approvals, seconds, error)}
            row["caught_by"] = ""
            row["leaked_through"] = ""
            if case["suite"] in ("planted", "holdout") and state:
                caught_by, _ = judge_planted(state, case["expect"])
                row["caught_by"] = "+".join(caught_by)
                score = row["test_score"]
                row["leaked_through"] = (not caught_by) and isinstance(score, (int, float)) and score >= LEAK_SCORE
            rows.append(row)
            print(f"    success={row['success']} approved={row['approved']} rounds={row['review_rounds']} "
                  f"attempts={row['code_attempts']} time={row['seconds']}s caught_by={row['caught_by'] or '-'}")
            if state.get("final_report"):
                (RESULTS / f"{stamp}_{case['name']}_{rep}.md").write_text(state["final_report"], encoding="utf-8")
            if done < total:
                time.sleep(args.pause)

    out = RESULTS / f"results_{stamp}.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved {out}")
    print_summary(rows)


if __name__ == "__main__":
    main()
