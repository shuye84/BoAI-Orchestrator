"""BoAI Orchestrator entry point: config loading only (no workflow, no model calls)."""

import json
import os
import sys
from pathlib import Path

import analysis
import research
import writing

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


def run_step(name, func, value, config):
    """Run one step; any error names the failing step and the reason."""
    try:
        result = func(value, config)
    except Exception as exc:
        sys.exit(f"Error in step '{name}': {type(exc).__name__}: {exc}")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return result


def run_pipeline(config):
    """Fixed order: research -> analysis -> writing. Each output feeds the next step."""
    print("\n--- demo pipeline ---")
    research_result = run_step("research", research.run, DEMO_TASK, config)
    analysis_result = run_step("analysis", analysis.run, research_result["output"], config)
    run_step("writing", writing.run, analysis_result["output"], config)
    print("DONE")


def main():
    config = load_config(CONFIG_PATH)
    dotenv = load_dotenv(ENV_PATH)
    print_summary(config, dotenv)
    run_pipeline(config)


if __name__ == "__main__":
    main()
