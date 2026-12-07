"""System 1 decision model providers: Laya (primary) and TypeSafe Jev (optional)."""

import asyncio
import logging
import threading
from functools import lru_cache
from typing import Any, Protocol

import httpx

from app.core.config import get_settings
from app.modules.decision_engine.schemas import DecisionTask

logger = logging.getLogger("app.decision_engine.providers")


class System1ProviderError(Exception):
    """Raised when a System 1 model cannot execute a decision."""


class System1DecisionProvider(Protocol):
    """Protocol for specialized non-autoregressive System 1 decision models."""

    async def evaluate_task(
        self,
        *,
        state: dict[str, Any],
        task: DecisionTask,
    ) -> dict[str, Any]: ...


def _to_laya_question(task: DecisionTask) -> dict[str, Any]:
    if task.decision_type == "choice":
        criteria = (
            task.criteria
            if isinstance(task.criteria, dict) and task.criteria
            else {"option_a": "Applies", "option_b": "Does not apply"}
        )
        return {
            "type": "choice",
            "instructions": task.instructions,
            "criteria": criteria,
        }
    if task.decision_type == "score":
        criteria = (
            task.criteria
            if isinstance(task.criteria, list) and len(task.criteria) >= 2
            else ["low support", "moderate support", "strong support"]
        )
        return {
            "type": "score",
            "instructions": task.instructions,
            "criteria": criteria,
        }
    # boolean -> laya "noul" primitive
    q: dict[str, Any] = {
        "type": "noul",
        "instructions": task.instructions,
    }
    if isinstance(task.criteria, dict) and task.criteria:
        q["criteria"] = task.criteria
    return q


class LayaSystem1Provider:
    """Executes non-autoregressive System 1 decisions using Laya."""

    def __init__(self, model_id: str) -> None:
        self.model_id = model_id
        self._agent = None
        self._load_lock = threading.Lock()
        self._infer_lock = threading.Lock()

    def _get_agent(self):
        if self._agent is None:
            with self._load_lock:
                if self._agent is None:
                    import laya

                    target = self.model_id
                    if target == "convaiinnovations/laya-typed-decisions":
                        target = "typed-decisions"
                    logger.info("Loading Laya System 1 model: %s", target)
                    self._agent = laya.load(target)
        return self._agent

    def _predict_sync(
        self, state: dict[str, Any], task: DecisionTask
    ) -> dict[str, Any]:
        agent = self._get_agent()
        question_spec = _to_laya_question(task)
        with self._infer_lock:
            out = agent.predict(state=state, questions={task.decision_id: question_spec})
        answers = out.get("answers", {})
        ans = answers.get(task.decision_id)
        if not isinstance(ans, dict):
            raise System1ProviderError(
                f"Laya returned unexpected response shape for '{task.decision_id}'."
            )
        return ans

    async def evaluate_task(
        self,
        *,
        state: dict[str, Any],
        task: DecisionTask,
    ) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(self._predict_sync, state, task)
        except System1ProviderError:
            raise
        except Exception as exc:
            raise System1ProviderError(f"Laya inference failed: {exc}") from exc


class TypeSafeJevProvider:
    """Optional cloud System 1 adapter targeting TypeSafe Jev (/v1/systemone)."""

    def __init__(self, api_key: str, model: str = "jev-latest") -> None:
        self.api_key = api_key
        self.model = model

    async def evaluate_task(
        self,
        *,
        state: dict[str, Any],
        task: DecisionTask,
    ) -> dict[str, Any]:
        if not self.api_key:
            raise System1ProviderError("TYPESAFE_API_KEY is not configured.")
        payload = {
            "model": self.model,
            "state": state,
            "questions": {task.decision_id: _to_laya_question(task)},
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://api.typesafe.ai/v1/systemone",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
            )
        if resp.status_code >= 400:
            raise System1ProviderError(
                f"TypeSafe Jev API error ({resp.status_code})."
            )
        data = resp.json()
        ans = data.get("answers", {}).get(task.decision_id)
        if not isinstance(ans, dict):
            raise System1ProviderError("Invalid response shape from TypeSafe Jev.")
        return ans


@lru_cache(maxsize=1)
def get_system1_provider() -> System1DecisionProvider:
    """Return configured System 1 decision provider singleton."""
    settings = get_settings()
    if settings.system1_provider.lower() == "typesafe_jev":
        return TypeSafeJevProvider(api_key=settings.typesafe_api_key)
    return LayaSystem1Provider(model_id=settings.laya_model_id)
