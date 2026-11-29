"""Analysis step: receives the research output and returns a result dict."""

from . import providers

ROLE = "analysis"


def run(research_output, config):
    spec = config["roles"].get(ROLE)
    if not spec:
        raise RuntimeError(f"no '{ROLE}' role in config")
    prompt = f"ROLE={ROLE}\n{research_output}"
    output = providers.complete(spec["provider"], spec["model"], prompt, config["mode"], config["providers"].get(spec["provider"]))
    return {
        "step": ROLE,
        "provider": spec["provider"],
        "model": spec["model"],
        "input": research_output,
        "output": output,
        "status": "ok",
    }
