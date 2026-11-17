"""Fixed pipeline: research -> analysis -> writing.

This module owns the execution order, assembles the cumulative step inputs,
and saves each step's result as JSON in a per-run folder. It never calls a
model directly; the role modules do that through providers.complete().
"""

import json
from datetime import datetime
from pathlib import Path

from . import analysis, research, writing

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


def save_json(run_dir, step, record):
    path = run_dir / f"{step}.json"
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build_analysis_input(task, research_output):
    return f"TASK:\n{task}\n\nRESEARCH:\n{research_output}"


def build_writing_input(task, research_output, analysis_output):
    return f"TASK:\n{task}\n\nRESEARCH:\n{research_output}\n\nANALYSIS:\n{analysis_output}"


def failure_record(step, step_input, config, exc):
    spec = (config.get("roles") or {}).get(step) or {}
    return {
        "step": step,
        "provider": spec.get("provider"),
        "model": spec.get("model"),
        "input": step_input,
        "output": None,
        "status": "failed",
        "error": {"type": type(exc).__name__, "message": str(exc)},
    }


def run_step(step, func, step_input, config, run_id, run_dir):
    """Run one role, save its JSON, and raise WorkflowError if it failed."""
    print(f"[RUN] {step}")
    try:
        result = func(step_input, config)
    except Exception as exc:
        save_json(run_dir, step, failure_record(step, step_input, config, exc))
        print(f"[FAILED] {step}")
        print(f"Error in step '{step}': {type(exc).__name__}: {exc}")
        raise WorkflowError(step, type(exc).__name__, str(exc), run_id, str(run_dir)) from exc
    save_json(run_dir, step, result)
    print(f"[OK] {step}")
    return result


def run(task, config):
    run_id, run_dir = create_run_dir()
    steps = {}

    steps["research"] = run_step("research", research.run, task, config, run_id, run_dir)

    analysis_input = build_analysis_input(task, steps["research"]["output"])
    steps["analysis"] = run_step("analysis", analysis.run, analysis_input, config, run_id, run_dir)

    writing_input = build_writing_input(
        task, steps["research"]["output"], steps["analysis"]["output"]
    )
    steps["writing"] = run_step("writing", writing.run, writing_input, config, run_id, run_dir)

    return {
        "run_id": run_id,
        "run_dir": str(run_dir),
        "status": "completed",
        "steps": steps,
    }
