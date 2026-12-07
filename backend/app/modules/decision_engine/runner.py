"""Concurrent execution runner for independent System 1 and predicate decisions."""

import asyncio
from typing import Any
from uuid import UUID

from app.modules.decision_engine.predicate_evaluator import evaluate_numeric_predicate
from app.modules.decision_engine.providers import (
    System1DecisionProvider,
    System1ProviderError,
    get_system1_provider,
)
from app.modules.decision_engine.schemas import (
    CitationRef,
    DecisionPlan,
    DecisionResult,
    DecisionTask,
)
from app.modules.retrieval.schemas import RetrievedChunk


def _build_citations(
    chunk_ids: list[UUID], chunk_by_id: dict[UUID, RetrievedChunk]
) -> list[CitationRef]:
    refs: list[CitationRef] = []
    seen: set[tuple[str, int]] = set()
    for cid in chunk_ids:
        chunk = chunk_by_id.get(cid)
        if chunk is None:
            continue
        key = (chunk.document_name, chunk.page_number)
        if key in seen:
            continue
        seen.add(key)
        refs.append(
            CitationRef(
                document_id=chunk.document_id,
                document_name=chunk.document_name,
                page_number=chunk.page_number,
                snippet=chunk.content[:240],
            )
        )
    return refs


def _interpret_laya_output(
    task: DecisionTask, raw: dict[str, Any]
) -> tuple[str | bool | int | float | None, float | None, bool, list[str], str]:
    confidence = raw.get("answer_confidence")
    conf_val = round(float(confidence), 4) if isinstance(confidence, (int, float)) else None
    abstain = bool(raw.get("abstain", False))
    action = raw.get("action")
    if (
        isinstance(action, dict)
        and isinstance(action.get("act_probability"), (int, float))
        and float(action["act_probability"]) < 0.5
    ):
        abstain = True
    pred_set = (
        [str(x) for x in raw.get("prediction_set", [])]
        if isinstance(raw.get("prediction_set"), list)
        else []
    )

    if task.decision_type == "choice":
        val = raw.get("choice")
        explanation = f"System 1 (Laya) selected '{val}'."
        return (str(val) if val is not None else None), conf_val, abstain, pred_set, explanation

    if task.decision_type == "score":
        val = raw.get("score")
        legend = raw.get("legend")
        if isinstance(val, (int, float)):
            rounded = round(float(val), 2)
            label = ""
            if isinstance(legend, dict) and legend:
                nearest_key = str(round(rounded))
                if nearest_key in legend:
                    label = f" ({legend[nearest_key]})"
            explanation = f"System 1 (Laya) scored policy support as {rounded}{label}."
            return rounded, conf_val, abstain, pred_set, explanation
        explanation = f"System 1 (Laya) scored policy support as '{val}'."
        return val, conf_val, abstain, pred_set, explanation

    # boolean ("noul" in Laya returns probability in [0, 1] or boolean)
    noul_raw = raw.get("noul")
    if isinstance(noul_raw, bool):
        bool_val = noul_raw
        prob = conf_val if conf_val is not None else (1.0 if bool_val else 0.0)
    elif isinstance(noul_raw, (int, float)):
        prob = round(float(noul_raw), 4)
        bool_val = prob >= 0.5
        conf_val = round(max(prob, 1.0 - prob), 4)
    else:
        return None, conf_val, True, pred_set, "System 1 boolean output was indeterminate."

    explanation = f"System 1 (Laya) evaluated boolean condition as {bool_val} (p={prob:.2f})."
    return bool_val, conf_val, abstain, pred_set, explanation


class DecisionRunner:
    """Executes independent structured DecisionTasks concurrently."""

    def __init__(self, provider: System1DecisionProvider | None = None) -> None:
        self.provider = provider or get_system1_provider()

    async def _run_single(
        self,
        *,
        task: DecisionTask,
        user_facts: dict[str, Any],
        chunk_by_id: dict[UUID, RetrievedChunk],
    ) -> DecisionResult:
        citations = _build_citations(task.evidence_chunk_ids, chunk_by_id)
        if not citations:
            return DecisionResult(
                decision_id=task.decision_id,
                decision_name=task.decision_name,
                decision_type=task.decision_type,
                input_summary={k: user_facts.get(k) for k in task.required_facts},
                result=None,
                status="indeterminate",
                abstain=True,
                is_disqualifier=task.is_disqualifier,
                evidence_references=[],
                explanation="Required policy evidence was not found in retrieved documents.",
            )

        relevant_inputs = {
            k: user_facts.get(k) for k in task.required_facts if k in user_facts
        }
        missing = [
            k for k in task.required_facts if k not in user_facts or user_facts.get(k) is None
        ]
        if missing:
            return DecisionResult(
                decision_id=task.decision_id,
                decision_name=task.decision_name,
                decision_type=task.decision_type,
                input_summary=relevant_inputs,
                result=None,
                status="indeterminate",
                abstain=True,
                is_disqualifier=task.is_disqualifier,
                evidence_references=citations,
                explanation=f"Missing required visitor information: {', '.join(missing)}.",
            )

        evidence_text = "\n\n".join(
            f"[{c.document_name} - Page {c.page_number}]: {chunk_by_id[cid].content}"
            for cid, c in zip(task.evidence_chunk_ids, citations, strict=False)
            if cid in chunk_by_id
        )
        if not evidence_text:
            evidence_text = "\n\n".join(
                f"[{c.document_name} - Page {c.page_number}]: {c.snippet}"
                for c in citations
            )

        # If an exact policy-derived numeric/set predicate exists, evaluate it deterministically
        # and also invoke System 1 for semantic/policy-alignment verification when helpful.
        if task.numeric_predicate is not None:
            passed, pred_explanation = evaluate_numeric_predicate(
                user_facts, task.numeric_predicate
            )
            if passed is None:
                return DecisionResult(
                    decision_id=task.decision_id,
                    decision_name=task.decision_name,
                    decision_type="predicate",
                    input_summary=relevant_inputs,
                    result=None,
                    status="indeterminate",
                    abstain=True,
                    is_disqualifier=task.is_disqualifier,
                    evidence_references=citations,
                    explanation=pred_explanation,
                )
            return DecisionResult(
                decision_id=task.decision_id,
                decision_name=task.decision_name,
                decision_type="predicate",
                input_summary=relevant_inputs,
                result=passed,
                status="decided",
                confidence=1.0,
                abstain=False,
                is_disqualifier=task.is_disqualifier,
                evidence_references=citations,
                explanation=pred_explanation,
            )

        facts_source = relevant_inputs or user_facts
        readable_facts = "; ".join(
            f"{k.replace('_', ' ')} is {v}" for k, v in facts_source.items()
        )
        state = {
            "policy_evidence": evidence_text,
            "visitor_profile": readable_facts,
        }
        try:
            raw = await self.provider.evaluate_task(state=state, task=task)
        except System1ProviderError as exc:
            return DecisionResult(
                decision_id=task.decision_id,
                decision_name=task.decision_name,
                decision_type=task.decision_type,
                input_summary=relevant_inputs,
                result=None,
                status="error",
                abstain=True,
                is_disqualifier=task.is_disqualifier,
                evidence_references=citations,
                explanation=f"Decision model unavailable: {exc}",
            )

        val, conf, abstain, pred_set, explanation = _interpret_laya_output(task, raw)
        status = "indeterminate" if (val is None or abstain) else "decided"
        return DecisionResult(
            decision_id=task.decision_id,
            decision_name=task.decision_name,
            decision_type=task.decision_type,
            input_summary=relevant_inputs,
            result=None if status == "indeterminate" else val,
            status=status,
            confidence=conf,
            abstain=abstain,
            prediction_set=pred_set,
            is_disqualifier=task.is_disqualifier,
            evidence_references=citations,
            explanation=explanation,
        )

    async def execute_plan(
        self,
        *,
        plan: DecisionPlan,
        user_facts: dict[str, Any],
        chunks: list[RetrievedChunk],
    ) -> list[DecisionResult]:
        """Run all independent decision tasks concurrently."""
        if not plan.tasks:
            return []
        chunk_by_id = {c.chunk_id: c for c in chunks}
        coros = [
            self._run_single(task=t, user_facts=user_facts, chunk_by_id=chunk_by_id)
            for t in plan.tasks
        ]
        return list(await asyncio.gather(*coros))
