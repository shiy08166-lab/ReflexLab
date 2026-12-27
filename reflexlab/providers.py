"""Opt-in text APIs. Targets remain local. No screenshots, redirects or automatic retries."""

import json
import os
import re

from .models import Stopped, candidate_payload, now, validate

DEEPSEEK = "https://api.deepseek.com/chat/completions"
QWEN = "https://cn-beijing.maas.qianwenaiapi.com/compatible-mode/v1/systemone"


def workspace_url(workspace):
    if not isinstance(workspace, str) or not re.fullmatch(
        r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", workspace
    ):
        raise Stopped("Expected a Beijing workspace ID or token-plan")
    return (
        f"https://{workspace}.cn-beijing.maas.aliyuncs.com/compatible-mode/v1/systemone"
    )


def plan_steps(ask, goal, steps):
    start = now()
    answer = ask(
        f"Split this GUI task into exactly {steps} ordered, short English imperatives. Return only a JSON array of strings. "
        + goal
    )
    try:
        items = json.loads(answer.removeprefix("```json").removesuffix("```").strip())
    except ValueError:
        raise Stopped("Planner returned invalid JSON") from None
    if (
        not isinstance(items, list)
        or len(items) != steps
        or not all(isinstance(x, str) and 0 < len(x) < 180 for x in items)
    ):
        raise Stopped("Invalid plan")
    return items, now() - start


def system_one_choice(
    send,
    model,
    intent,
    candidates,
    instructions="Select the visible control for this goal. ",
):
    start = now()
    question = dict(
        type="choice",
        instructions=instructions + intent,
        criteria={c.id: c.label for c in candidates},
    )
    body = send(dict(model=model, state=intent, questions={"button": question}))
    try:
        a = body["answers"]["button"]
        return validate(
            dict(id=a["choice"], confidence=a["confidence"]),
            candidates,
            model,
            now() - start,
        )
    except (ValueError, TypeError, KeyError):
        raise Stopped("Invalid decision response") from None


class Cloud:
    def __init__(self, client, *, qwen_key=None, deepseek_key=None, workspace=None):
        self.client = client
        self.counts = {"deepseek": 0, "qwen": 0}
        self.qwen_url = QWEN
        if workspace is not None:
            if not qwen_key:
                raise Stopped("A workspace requires an explicit key")
            self.qwen_url = workspace_url(workspace)
        if deepseek_key is not None:
            if not qwen_key or not qwen_key.strip() or not deepseek_key.strip():
                raise Stopped("Both provider keys are required")
            self.keys = {"qwen": qwen_key.strip(), "deepseek": deepseek_key.strip()}
            return
        if qwen_key is not None:
            if not qwen_key.strip():
                raise Stopped("Decision mode requires QWEN_API_KEY")
            self.keys = {"qwen": qwen_key.strip()}
            return
        self.keys = {
            k: os.environ.get(k.upper() + "_API_KEY", "").strip() for k in self.counts
        }
        if not all(self.keys.values()):
            raise Stopped("Cloud mode requires DEEPSEEK_API_KEY and QWEN_API_KEY")

    def post(self, provider, payload):
        if provider not in self.keys:
            raise Stopped("Provider unavailable in this mode")
        if self.counts[provider] >= 80:
            raise Stopped("API budget exhausted")
        self.counts[provider] += 1
        url = {"deepseek": DEEPSEEK, "qwen": self.qwen_url}[provider]
        try:
            response = self.client.post(
                url,
                json=payload,
                headers={"Authorization": "Bearer " + self.keys[provider]},
            )
            response.raise_for_status()
            return response.json()
        except Exception:
            raise Stopped(
                provider + " request failed. Check account, region and quota."
            ) from None

    def ask(self, prompt):
        body = self.post(
            "deepseek",
            dict(
                model="deepseek-flash",
                thinking={"type": "disabled"},
                max_tokens=160,
                messages=[dict(role="user", content=prompt)],
            ),
        )
        return body["choices"][0]["message"]["content"].strip()

    def plan(self, goal, steps):
        return plan_steps(self.ask, goal, steps)

    def choose(self, intent, candidates):
        start = now()
        answer = self.ask(
            intent
            + " Return only one candidate ID. "
            + json.dumps(candidate_payload(candidates))
        )
        return validate(
            dict(id=answer, confidence=1), candidates, "deepseek-flash", now() - start
        )


class Qwen:
    model = "decision-model"

    def __init__(self, cloud):
        self.cloud = cloud

    def choose(
        self,
        intent,
        candidates,
        *,
        instructions="Select the visible control for this goal. ",
    ):
        return system_one_choice(
            lambda payload: self.cloud.post("qwen", payload),
            self.model,
            intent,
            candidates,
            instructions,
        )


class ModelDecision:
    """Lazy Sculta feature classification. A locally resolved plan touches no key."""

    model = Qwen.model

    def __init__(self, key_source=None, *, cache=True):
        from .model_semantics import DecisionCache

        self.cache = DecisionCache() if cache else None
        self.key_source = key_source or (lambda: os.environ.get("QWEN_API_KEY", ""))

    def choose(self, intent, candidates):
        try:
            import httpx
        except ImportError:
            raise Stopped("Install the cloud extra to enable decision mode.") from None
        try:
            key = self.key_source()
            if not key:
                raise Stopped("Missing Qwen key.")
            with httpx.Client(
                timeout=10, trust_env=False, follow_redirects=False
            ) as client:
                return Qwen(Cloud(client, qwen_key=key)).choose(
                    intent,
                    candidates,
                    instructions=(
                        "Interpret this single CAD feature. Select an equivalent "
                        "operation. Choose STOP if ambiguous, contradictory or unsupported. "
                    ),
                )
        except Stopped:
            raise
        except Exception:
            raise Stopped("Modeling decision unavailable.") from None
