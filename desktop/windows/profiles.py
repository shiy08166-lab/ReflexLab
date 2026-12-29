"""Translate the two role editors into the existing single-task grant protocol."""

from reflexlab.providers import DEEPSEEK, Qwen, workspace_url

PRESETS = {
    "planner": (DEEPSEEK, "deepseek-flash"),
    "decision": (workspace_url("token-plan"), Qwen.model),
}


def grant_request(values, *, client, adaptive=True):
    request = {
        "method": "arm_models",
        "consent": "one-task",
        "for": client,
        "policy": "adaptive" if adaptive else "serial",
    }
    for role, preset in PRESETS.items():
        url, model, key = (value.strip() for value in values[role])
        request[role + "Key"] = key
        if (url, model) == preset:
            request[role] = "deepseek" if role == "planner" else "qwen"
            if role == "decision":
                request["workspace"] = "token-plan"
        else:
            request[role] = (
                "systemone"
                if role == "decision" and url.rstrip("/").endswith("/systemone")
                else "chat"
            )
            request[role + "URL"] = url
            request[role + "Model"] = model
    return request
