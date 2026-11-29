"""Research step: receives the task text and returns a result dict."""

from . import providers

ROLE = "research"


def run(task, config):
    spec = config["roles"].get(ROLE)
    if not spec:
        raise RuntimeError(f"no '{ROLE}' role in config")
    prompt = f"ROLE={ROLE}\n{task}"
    output = providers.complete(spec["provider"], spec["model"], prompt, config["mode"], config["providers"].get(spec["provider"]))
    return {
        "step": ROLE,
        "provider": spec["provider"],
        "model": spec["model"],
        "input": task,
        "output": output,
        "status": "ok",
    }
