"""BoAI Orchestrator entry point: CLI, config loading, and handing off to the workflow."""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from . import review, workflow

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config" / "config.json"
ENV_PATH = ROOT / ".env"
DEMO_TASK = "Explain what multi-AI orchestration is and why it is useful."


def load_dotenv(path):
    """Tiny .env parser: KEY=VALUE lines, '#' comments, optional quotes."""
    values = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip("\"'")
    return values


def get_api_key(env_name, dotenv):
    """Real environment first, then .env. Returns None when absent or empty."""
    return os.environ.get(env_name) or dotenv.get(env_name) or None


def load_config(path):
    if not path.is_file():
        sys.exit(f"Error: config file not found: {path}")
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        sys.exit(f"Error: invalid JSON in {path}: {exc}")
    if not isinstance(config, dict):
        sys.exit(f"Error: {path} must contain a JSON object at the top level")
    for section in ("mode", "providers", "roles", "workflow"):
        if section not in config:
            sys.exit(f"Error: config is missing required section '{section}'")
    if config["mode"] not in ("mock", "real"):
        sys.exit(f"Error: config 'mode' must be 'mock' or 'real', got {config['mode']!r}")
    for name, provider in config["providers"].items():
        if "api_key_env" not in provider:
            sys.exit(f"Error: provider '{name}' is missing 'api_key_env'")
    if "max_rewrites" not in config["workflow"]:
        sys.exit("Error: workflow is missing 'max_rewrites'")
    return config


def print_summary(config, dotenv):
    print(f"mode: {config['mode']}")
    print("roles:")
    for role, spec in config["roles"].items():
        if spec.get("type") == "human":
            print(f"  {role}: type=human")
        else:
            print(f"  {role}: provider={spec.get('provider')} model={spec.get('model')}")
    print(f"max_rewrites: {config['workflow']['max_rewrites']}")
    print("api keys:")
    for name, provider in config["providers"].items():
        status = "set" if get_api_key(provider["api_key_env"], dotenv) else "missing"
        print(f"  {name} ({provider['api_key_env']}): {status}")


RUNS_DIR = ROOT / "runs"
RUN_ID_PATTERN = re.compile(r"[0-9]{8}-[0-9]{6}(-[0-9]{2})?")
STEP_FILES = (
    ("research", "research.json"),
    ("analysis", "analysis.json"),
    ("writing", "writing.json"),
    ("writing_rewrite", "writing_rewrite.json"),
)
STEP_STATUSES = ("ok", "failed")
REVIEW_FINAL_STATUSES = ("approved", "rejected", "failed", None)
EVENT_DECISIONS = ("approved", "rejected", "aborted")


def read_json_file(path):
    """Return (state, data, detail). state is 'missing', 'unreadable' or 'ok'."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return "missing", None, ""
    except (OSError, UnicodeDecodeError) as exc:
        return "unreadable", None, f"{type(exc).__name__}: {exc}"
    try:
        return "ok", json.loads(text), ""
    except json.JSONDecodeError as exc:
        return "unreadable", None, f"{type(exc).__name__}: {exc}"


def field(data, key):
    """Display value of a non-required field: 'missing' only when the key is absent."""
    if key not in data:
        return "missing"
    value = data[key]
    return "null" if value is None else str(value)


def step_problems(data):
    if not isinstance(data, dict):
        return ["root is not an object"]
    if "status" not in data:
        return ["missing required field 'status'"]
    status = data["status"]
    if not isinstance(status, str) or status not in STEP_STATUSES:
        return [f"invalid status {status!r}"]
    problems = []
    if status == "failed":
        error = data.get("error")
        if not isinstance(error, dict):
            problems.append("failed step has no 'error' object")
        else:
            for key in ("type", "message"):
                if not isinstance(error.get(key), str):
                    problems.append(f"error.{key} missing or not a string")
    return problems


def load_step(run_dir, name, filename):
    state, data, detail = read_json_file(run_dir / filename)
    if state == "ok":
        problems = step_problems(data)
        if problems:
            state, detail = "abnormal", "; ".join(problems)
    return {"name": name, "file": filename, "state": state, "data": data, "detail": detail}


def review_file_problems(data):
    if not isinstance(data, dict):
        return ["root is not an object"]
    problems = []
    if not isinstance(data.get("events"), list):
        problems.append("'events' missing or not a list")
    if "final_status" not in data:
        problems.append("missing required field 'final_status'")
    elif data["final_status"] not in REVIEW_FINAL_STATUSES:
        problems.append(f"unknown final_status {data['final_status']!r}")
    return problems


def event_problem(event):
    if not isinstance(event, dict):
        return "event is not an object"
    if "decision" not in event:
        return "missing required field 'decision'"
    decision = event["decision"]
    if not isinstance(decision, str) or decision not in EVENT_DECISIONS:
        return f"invalid decision {decision!r}"
    return None


def load_review(run_dir):
    state, data, detail = read_json_file(run_dir / "review.json")
    event_problems = 0
    if state == "ok":
        problems = review_file_problems(data)
        if problems:
            state, detail = "abnormal", "; ".join(problems)
        elif isinstance(data.get("events"), list):
            event_problems = sum(1 for event in data["events"] if event_problem(event))
    return {"state": state, "data": data, "detail": detail, "event_problems": event_problems}


def print_steps(steps):
    print("Steps:")
    for step in steps:
        label = f"  {step['name']} ({step['file']}):"
        if step["state"] == "missing":
            print(f"{label} not present")
        elif step["state"] in ("unreadable", "abnormal"):
            print(f"{label} {step['state']}: {step['file']}: {step['detail']}")
        else:
            data = step["data"]
            print(f"{label} status={data['status']} provider={field(data, 'provider')} "
                  f"model={field(data, 'model')}")
            if data["status"] == "failed":
                print(f"    error: {data['error']['type']}: {data['error']['message']}")


def print_review(review_info):
    print("Review (review.json):")
    state, data = review_info["state"], review_info["data"]
    if state == "missing":
        print("  not present")
        return
    if state == "unreadable":
        print(f"  unreadable: review.json: {review_info['detail']}")
        return
    if not isinstance(data, dict):
        print(f"  abnormal: review.json: {review_info['detail']}")
        return
    print(f"  recorded run_id: {field(data, 'run_id')}")
    print(f"  reviewer: {field(data, 'reviewer')}")
    print(f"  max_rewrites: {field(data, 'max_rewrites')}")
    print(f"  rewrites_used: {field(data, 'rewrites_used')}")
    if isinstance(data.get("events"), list):
        for number, event in enumerate(data["events"], start=1):
            problem = event_problem(event)
            if problem:
                print(f"  event {number}: abnormal: review.json: {problem}")
                continue
            print(f"  event {number}: round={field(event, 'round')} decision={event['decision']} "
                  f"writing_file={field(event, 'writing_file')} at={field(event, 'at')}")
            print(f"    feedback: {field(event, 'feedback')}")
    if state == "abnormal":
        print(f"  abnormal: review.json: {review_info['detail']}")


def final_status_line(review_info, steps):
    state = review_info["state"]
    if state == "unreadable":
        return "Final status: not determined (review.json unreadable)"
    if state == "abnormal":
        return f"Final status: abnormal (review.json: {review_info['detail']})"
    if state == "ok":
        final_status = review_info["data"]["final_status"]
        return f"Final status: {'incomplete' if final_status is None else final_status}"
    # No review.json (WP3-era run): report step facts only, never a review verdict.
    previous = "none"
    for step in steps[:3]:
        if step["state"] == "missing":
            return (f"Final status: no review recorded; steps completed through {previous}; "
                    f"{step['name']} not present")
        if step["state"] in ("unreadable", "abnormal"):
            return f"Final status: no review recorded; {step['name']} {step['state']}"
        if step["data"]["status"] == "failed":
            return f"Final status: no review recorded; {step['name']} failed"
        previous = step["name"]
    return "Final status: steps completed, no review recorded"


def draft_problem(step):
    """Return why this step file cannot serve as a final draft, or None if it is valid."""
    if step["state"] == "unreadable":
        return f"{step['file']} unreadable"
    if step["state"] == "abnormal":
        return f"{step['file']} abnormal: {step['detail']}"
    data = step["data"]
    if data["status"] != "ok":
        return f"{step['file']} status is {data['status']!r}"
    if "output" not in data:
        return f"{step['file']} has no 'output' field"
    if not isinstance(data["output"], str):
        return f"{step['file']} 'output' is not a string"
    return None


def print_final_draft(steps):
    writing_step, rewrite_step = steps[2], steps[3]
    if rewrite_step["state"] != "missing":
        problem = draft_problem(rewrite_step)
        if problem:  # never fall back to the first draft
            print(f"Final draft: rewrite draft unavailable ({problem})")
        else:
            print(f"Final draft (source: {rewrite_step['file']}):")
            print(rewrite_step["data"]["output"])
        return
    if writing_step["state"] == "missing":
        print("Final draft: not present")
        return
    problem = draft_problem(writing_step)
    if problem:
        print(f"Final draft: first draft unavailable ({problem})")
    else:
        print(f"Final draft (source: {writing_step['file']}):")
        print(writing_step["data"]["output"])


def show(run_id):
    """Read-only display of one run. Exit 1 only when data cannot be read reliably."""
    if not RUN_ID_PATTERN.fullmatch(run_id):
        print(f"Error: invalid RUN_ID {run_id!r}: expected YYYYMMDD-HHMMSS "
              f"or YYYYMMDD-HHMMSS-NN (looked under {RUNS_DIR})", file=sys.stderr)
        return 1
    run_dir = RUNS_DIR / run_id
    if run_dir.resolve().parent != RUNS_DIR.resolve():
        print(f"Error: invalid RUN_ID {run_id!r}: resolves outside {RUNS_DIR}", file=sys.stderr)
        return 1
    if not run_dir.is_dir():
        print(f"Error: run not found: {run_id} (looked in {run_dir})", file=sys.stderr)
        return 1

    steps = [load_step(run_dir, name, filename) for name, filename in STEP_FILES]
    review_info = load_review(run_dir)

    print(f"RUN_ID: {run_id}")
    print(f"RUN_DIR: {run_dir}")
    print_steps(steps)
    print_review(review_info)
    print(final_status_line(review_info, steps))
    print_final_draft(steps)

    broken = any(step["state"] in ("unreadable", "abnormal") for step in steps)
    broken = broken or review_info["state"] in ("unreadable", "abnormal")
    broken = broken or review_info["event_problems"] > 0
    return 1 if broken else 0


def preflight_real(config):
    """Check what the REAL run will actually use. Called with the exact config passed to workflow.run.

    Keys are checked in os.environ after .env injection, which is exactly what providers.py reads.
    An empty value (for example an exported empty variable) counts as missing.
    """
    problems = []
    providers_cfg = config["providers"]
    for role, spec in config["roles"].items():
        if not isinstance(spec, dict) or spec.get("type") == "human":
            continue
        provider = spec.get("provider")
        if provider not in providers_cfg:
            problems.append(f"role '{role}': provider {provider!r} is not defined in providers")
        else:
            key_env = providers_cfg[provider]["api_key_env"]
            if not os.environ.get(key_env):
                problems.append(f"role '{role}': API key {key_env} (provider '{provider}') is missing or empty")
        model = spec.get("model")
        if not isinstance(model, str) or not model.strip() or model == "MODEL_NAME":
            problems.append(f"role '{role}': model is not set (got {model!r})")
    if config["workflow"]["max_rewrites"] != 0 and not isinstance(config["roles"].get("rewrite"), dict):
        problems.append("role 'rewrite': not defined in roles (required in real mode when max_rewrites is not 0)")
    if problems:
        sys.exit("Error: REAL mode preflight failed:\n  " + "\n  ".join(problems))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(prog="boai")
    subparsers = parser.add_subparsers(dest="command", required=True)
    show_parser = subparsers.add_parser("show", help="show a saved run (read-only)")
    show_parser.add_argument("run_id", help="e.g. 20261117-165929")
    run_parser = subparsers.add_parser("run", help="run the fixed pipeline on the demo task")
    run_parser.add_argument(
        "--mode",
        choices=("mock", "real"),
        help="override config.json mode for this run only (not written back)",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.command == "show":
        return show(args.run_id)
    config = load_config(CONFIG_PATH)
    if args.mode:
        config["mode"] = args.mode  # in-memory override only
    dotenv = load_dotenv(ENV_PATH)
    for name, value in dotenv.items():
        os.environ.setdefault(name, value)  # real environment variables keep priority
    print_summary(config, dotenv)
    print()
    if config["mode"] == "real":  # effective mode, after the --mode override
        preflight_real(config)

    try:
        result = workflow.run(DEMO_TASK, config)
    except workflow.WorkflowError as exc:
        print(f"Run {exc.run_id} failed at step '{exc.step}'. Partial results: {exc.run_dir}",
              file=sys.stderr)
        return 1
    except review.ReviewAborted as exc:
        print(f"Run {exc.run_id} incomplete: review aborted. Partial results: {exc.run_dir}",
              file=sys.stderr)
        return 1

    print()
    print(f"RUN_ID: {result['run_id']}")
    print(f"RUN_DIR: {result['run_dir']}")
    print(f"Status: {result['status']}")
    print("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
