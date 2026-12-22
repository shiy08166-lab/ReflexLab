"""Opt-in text APIs. Targets remain local. No screenshots, redirects or automatic retries."""

import json
import os

from .models import Stopped, candidate_payload, now, validate

DEEPSEEK = "https://api.deepseek.com/chat/completions"
QWEN = "https://cn-beijing.maas.qianwenaiapi.com/compatible-mode/v1/systemone"


class Cloud:
    def __init__(self, client):
        self.client = client
        self.counts = {"deepseek": 0, "qwen": 0}
        self.keys = {
            k: os.environ.get(k.upper() + "_API_KEY", "").strip() for k in self.counts
        }
        if not all(self.keys.values()):
            raise Stopped("Cloud mode requires DEEPSEEK_API_KEY and QWEN_API_KEY")

    def post(self, provider, payload):
        if self.counts[provider] >= 80:
            raise Stopped("API budget exhausted")
        self.counts[provider] += 1
        url = {"deepseek": DEEPSEEK, "qwen": QWEN}[provider]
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
        start = now()
        answer = self.ask(
            f"Split this GUI task into exactly {steps} ordered, short English imperatives. Return only a JSON array of strings. "
            + goal
        )
        try:
            items = json.loads(
                answer.removeprefix("```json").removesuffix("```").strip()
            )
        except ValueError:
            raise Stopped("Planner returned invalid JSON") from None
        if (
            not isinstance(items, list)
            or len(items) != steps
            or not all(isinstance(x, str) and 0 < len(x) < 180 for x in items)
        ):
            raise Stopped("Invalid plan")
        return items, now() - start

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

    def choose(self, intent, candidates):
        start = now()
        question = dict(
            type="choice",
            instructions="Select the visible control for this goal. " + intent,
            criteria={c.id: c.label for c in candidates},
        )
        body = self.cloud.post(
            "qwen", dict(model=self.model, state=intent, questions={"button": question})
        )
        try:
            a = body["answers"]["button"]
            return validate(
                dict(id=a["choice"], confidence=a["confidence"]),
                candidates,
                self.model,
                now() - start,
            )
        except (ValueError, TypeError, KeyError):
            raise Stopped("Invalid decision response") from None
