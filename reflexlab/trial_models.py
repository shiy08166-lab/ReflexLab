"""User-selected endpoints for an authorized practice or live desktop task."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from urllib.parse import urlsplit

from .models import Stopped, candidate_payload, now, validate
from .providers import DEEPSEEK, Qwen, plan_steps, system_one_choice, workspace_url


class InvalidModel(Stopped):
    """Only a fixed UI status can leave the setup helper."""


def _custom_url(value, protocol):
    if not isinstance(value, str) or not 0 < len(value) <= 768:
        raise ValueError
    if (
        not value.isascii()
        or not value.isprintable()
        or re.search(r"[\s\\@?#%]", value)
    ):
        raise ValueError
    url = urlsplit(value)
    if not url.hostname or url.netloc.endswith(":") or url.port == 0:
        raise ValueError
    if url.hostname != "::1" and not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", url.hostname):
        raise ValueError
    if url.hostname == "::1" and not re.fullmatch(r"\[::1\](?::\d+)?", url.netloc):
        raise ValueError
    local = url.hostname in ("127.0.0.1", "localhost", "::1")
    if url.scheme != "https" and not (local and url.scheme == "http"):
        raise ValueError
    path = url.path.rstrip("/")
    if not re.fullmatch(r"[/a-zA-Z0-9._~-]*", path) or {"..", "."}.intersection(
        path.split("/")
    ):
        raise ValueError
    suffix = "/chat/completions" if protocol == "chat" else "/systemone"
    if not path.endswith(suffix):
        if not path.endswith("/v1"):
            raise ValueError
        path += suffix
    return url._replace(path=path).geturl(), local


@dataclass(frozen=True)
class Endpoint:
    protocol: str
    model: str
    url: str = field(repr=False)
    key: str = field(repr=False)

    def send(self, client, payload):
        headers = {"Authorization": "Bearer " + self.key} if self.key else {}
        try:
            response = client.post(self.url, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()
        except Exception:
            raise Stopped("Model request failed") from None

    def ask(self, client, prompt):
        payload = dict(model=self.model, messages=[{"role": "user", "content": prompt}])
        if self.protocol == "deepseek":
            payload.update(thinking={"type": "disabled"}, max_tokens=160)
        try:
            content = self.send(client, payload)["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError
            return content.strip()
        except (KeyError, TypeError, IndexError, ValueError):
            raise Stopped("Invalid chat response") from None

    def plan(self, client, goal, steps):
        return plan_steps(lambda text: self.ask(client, text), goal, steps)

    def choose(self, client, intent, candidates):
        if self.protocol in ("qwen", "systemone"):
            return system_one_choice(
                lambda payload: self.send(client, payload),
                self.model,
                intent,
                candidates,
            )
        start = now()
        text = self.ask(
            client,
            "Choose one supplied candidate for the intent. Return only a JSON object "
            'with "id" (an exact candidate ID) and "confidence" (a number from 0 to 1). '
            + json.dumps(
                {"intent": intent, "candidates": candidate_payload(candidates)}
            ),
        )
        try:
            data = json.loads(text.removeprefix("```json").removesuffix("```").strip())
            return validate(data, candidates, self.model, now() - start)
        except (TypeError, ValueError):
            raise Stopped("Invalid decision response") from None


def _role(request, role):
    default = "deepseek" if role == "planner" else "qwen"
    kind = request.get(role, default)
    # Old clients used provider-specific names. Never reuse those keys for a custom URL.
    key = request.get(role + "Key", request.get(default, "") if kind == default else "")
    local = False
    if kind == "deepseek" and role == "planner":
        model, url = "deepseek-flash", DEEPSEEK
    elif kind == "qwen" and role == "decision":
        model, url = Qwen.model, workspace_url(request.get("workspace"))
    elif kind == "chat" or (kind == "systemone" and role == "decision"):
        url, local = _custom_url(request.get(role + "URL"), kind)
        model = request.get(role + "Model")
        if not isinstance(model, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.:/+@-]{0,159}", model
        ):
            raise ValueError
    else:
        raise ValueError
    if not isinstance(key, str) or (not key and not local):
        raise ValueError
    if key and (not re.fullmatch(r"[!-~]{1,512}", key) or url.startswith("http://")):
        raise ValueError
    return Endpoint(kind, model, url, key)


def model_pair(request, *, consent="one-sample"):
    """Validate both roles before the first request, without environment fallbacks."""
    if request.get("consent") != consent:
        raise Stopped("No consent")
    endpoints = []
    for role in ("planner", "decision"):
        try:
            endpoints.append(_role(request, role))
        except (ValueError, TypeError, Stopped):
            raise InvalidModel(role) from None
    return tuple(endpoints)
