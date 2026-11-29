"""Fixed pipeline: research -> analysis -> writing.

This module owns the execution order, assembles the cumulative step inputs,
and saves each step's result as JSON in a per-run folder. It never calls a
model directly; the role modules do that through providers.complete().
"""

import json
from datetime import datetime
from pathlib import Path

from . import analysis, research, review, writing

ROOT = Path(__file__).resolve().parents[2]
RUNS_DIR = ROOT / "runs"


class WorkflowError(Exception):
    """Raised after a step failed and its failure record was saved."""

    def __init__(self, step, error_type, message, run_id, run_dir):
        super().__init__(f"Error in step '{step}': {error_type}: {message}")
        self.step = step
        self.error_type = error_type
        self.message = message
        self.run_id = run_id
        self.run_dir = run_dir


def create_run_dir(runs_dir=RUNS_DIR):
    """Create runs/<RUN_ID>/ without ever reusing an existing directory."""
    base_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    runs_dir.mkdir(parents=True, exist_ok=True)
    index = 0
    while True:
        run_id = base_id if index == 0 else f"{base_id}-{index:02d}"
        run_dir = runs_dir / run_id
        try:
            run_dir.mkdir()
        except FileExistsError:
            index += 1
            continue
        return run_id, run_dir


def save_json(run_dir, step, record, filename=None):
    from . import storage
    path = run_dir / (filename or f"{step}.json")
    storage.write_json(path, record)


def build_analysis_input(task, research_output):
    return f"TASK:\n{task}\n\nRESEARCH:\n{research_output}"


def build_writing_input(task, research_output, analysis_output):
    return f"TASK:\n{task}\n\nRESEARCH:\n{research_output}\n\nANALYSIS:\n{analysis_output}"


def failure_record(step, step_input, config, exc, role=None):
    spec = (config.get("roles") or {}).get(role or step) or {}
    return {
        "step": step,
        "provider": spec.get("provider"),
        "model": spec.get("model"),
        "input": step_input,
        "output": None,
        "status": "failed",
        "error": {"type": type(exc).__name__, "message": str(exc)},
    }


def build_rewrite_input(task, research_output, analysis_output, previous_writing, feedback):
    return (
        f"TASK:\n{task}\n\n"
        f"RESEARCH:\n{research_output}\n\n"
        f"ANALYSIS:\n{analysis_output}\n\n"
        f"PREVIOUS_WRITING:\n{previous_writing}\n\n"
        f"REVIEW_FEEDBACK:\n{feedback}"
    )


def validate_max_rewrites(config):
    """Accept only the integers 0 and 1 (bool is rejected explicitly)."""
    value = config["workflow"]["max_rewrites"]
    if type(value) is not int or value not in (0, 1):
        raise ValueError(
            f"workflow.max_rewrites must be the integer 0 or 1, "
            f"got {value!r} ({type(value).__name__})"
        )
    return value


def persisted_feedback(run_dir):
    """Read the latest rejected feedback back from the saved review.json."""
    saved = json.loads((run_dir / "review.json").read_text(encoding="utf-8"))
    rejected = [event for event in saved["events"] if event["decision"] == "rejected"]
    return rejected[-1]["feedback"]


def run_step(step, func, step_input, config, run_id, run_dir, filename=None, label=None, role=None):
    """Run one role, save its JSON, and raise WorkflowError if it failed."""
    label = label or step
    print(f"[RUN] {label}")
    try:
        result = func(step_input, config)
    except Exception as exc:
        save_json(run_dir, step, failure_record(step, step_input, config, exc, role), filename)
        print(f"[FAILED] {label}")
        print(f"Error in step '{step}': {type(exc).__name__}: {exc}")
        raise WorkflowError(step, type(exc).__name__, str(exc), run_id, str(run_dir)) from exc
    save_json(run_dir, step, result, filename)
    print(f"[OK] {label}")
    return result


def run(task, config):
    max_rewrites = validate_max_rewrites(config)
    run_id, run_dir = create_run_dir()
    steps = {}

    steps["research"] = run_step("research", research.run, task, config, run_id, run_dir)

    analysis_input = build_analysis_input(task, steps["research"]["output"])
    steps["analysis"] = run_step("analysis", analysis.run, analysis_input, config, run_id, run_dir)

    writing_input = build_writing_input(
        task, steps["research"]["output"], steps["analysis"]["output"]
    )
    steps["writing"] = run_step("writing", writing.run, writing_input, config, run_id, run_dir)

    # Human review starts only after the first draft was written successfully.
    record = review.new_record(run_id, max_rewrites)
    review.save(run_dir, record)

    decision = review.review_round(record, run_dir, 1, "writing.json", steps["writing"]["output"])
    if decision == "approved":
        record["final_status"] = "approved"
        review.save(run_dir, record)
    elif max_rewrites == 0:
        record["final_status"] = "rejected"
        review.save(run_dir, record)
    else:
        # Rejection event and rewrite counter reach disk together, before the rewrite starts.
        record["rewrites_used"] = 1
        review.save(run_dir, record)

        rewrite_input = build_rewrite_input(
            task,
            steps["research"]["output"],
            steps["analysis"]["output"],
            steps["writing"]["output"],
            persisted_feedback(run_dir),
        )
        try:
            steps["writing_rewrite"] = run_step(
                "writing", writing.run_rewrite, rewrite_input, config, run_id, run_dir,
                filename="writing_rewrite.json", label="writing (rewrite)",
                role="rewrite" if config["mode"] == "real" else None,
            )
        except WorkflowError:
            record["final_status"] = "failed"
            review.save(run_dir, record)
            raise

        decision = review.review_round(
            record, run_dir, 2, "writing_rewrite.json", steps["writing_rewrite"]["output"]
        )
        record["final_status"] = decision
        review.save(run_dir, record)

    return {
        "run_id": run_id,
        "run_dir": str(run_dir),
        "status": record["final_status"],
        "steps": steps,
    }
