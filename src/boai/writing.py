"""Writing step: receives the analysis output and returns a result dict."""

from . import providers

ROLE = "writing"


def run(analysis_output, config):
    spec = config["roles"].get(ROLE)
    if not spec:
        raise RuntimeError(f"no '{ROLE}' role in config")
    prompt = f"ROLE={ROLE}\n{analysis_output}"
    output = providers.complete(spec["provider"], spec["model"], prompt, config["mode"])
    return {
        "step": ROLE,
        "provider": spec["provider"],
        "model": spec["model"],
        "input": analysis_output,
        "output": output,
        "status": "ok",
    }
