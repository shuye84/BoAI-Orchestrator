"""Human review: terminal interaction, review events, and review.json persistence.

The reviewer is always a human. This module never calls a model, never calls
the writing step, and never imports workflow.
"""

import json
from datetime import datetime
from pathlib import Path


class ReviewAborted(Exception):
    """Raised when the human review is interrupted (EOF or Ctrl-C) at a prompt."""

    def __init__(self, run_id, run_dir):
        super().__init__(f"review aborted for run {run_id}")
        self.run_id = run_id
        self.run_dir = run_dir


def new_record(run_id, max_rewrites):
    return {
        "run_id": run_id,
        "reviewer": "human",
        "max_rewrites": max_rewrites,
        "rewrites_used": 0,
        "events": [],
        "final_status": None,
    }


def save(run_dir, record):
    path = Path(run_dir) / "review.json"
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _append_event(record, round_no, decision, feedback, writing_file):
    record["events"].append({
        "round": round_no,
        "decision": decision,
        "feedback": feedback,
        "writing_file": writing_file,
        "at": datetime.now().isoformat(timespec="seconds"),
    })


def _ask(round_no, writing_file, output):
    """Show the draft and prompt the human. Returns (decision, feedback)."""
    print(f"=== Review round {round_no}: {writing_file} ===")
    print(output)
    print(f"=== End of {writing_file} ===")
    while True:
        answer = input("Decision (approve/reject): ").strip().lower()
        if answer == "approve":
            return "approved", ""
        if answer == "reject":
            break
        print("Invalid decision. Type 'approve' or 'reject'.")
    while True:
        feedback = input("Feedback (required): ")
        if feedback.strip():
            return "rejected", feedback
        print("Feedback must not be empty.")


def review_round(record, run_dir, round_no, writing_file, output):
    """Run one human review round and append its event to the record.

    Returns "approved" or "rejected". For these two decisions the event is only
    appended in memory: the caller applies the matching counter/final_status
    change and saves once, so event and state change reach disk together.
    If the human interrupts a prompt, an "aborted" event is saved here and
    ReviewAborted is raised; no "rejected" event is left behind.
    """
    try:
        decision, feedback = _ask(round_no, writing_file, output)
    except (EOFError, KeyboardInterrupt):
        print()
        _append_event(record, round_no, "aborted", "", writing_file)
        save(run_dir, record)
        raise ReviewAborted(record["run_id"], str(run_dir)) from None
    _append_event(record, round_no, decision, feedback, writing_file)
    return decision
