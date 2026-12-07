"""Unit tests for System 1 DecisionRunner, PredicateEvaluator, and DecisionAggregator."""

import asyncio
import time
from typing import Any
from uuid import uuid4

import pytest

from app.modules.decision_engine.aggregator import DecisionAggregator
from app.modules.decision_engine.predicate_evaluator import evaluate_numeric_predicate
from app.modules.decision_engine.providers import System1ProviderError
from app.modules.decision_engine.runner import DecisionRunner
from app.modules.decision_engine.schemas import (
    DecisionPlan,
    DecisionTask,
    NumericPredicateSpec,
)
from app.modules.retrieval.schemas import RetrievedChunk


class FakeConcurrentSystem1Provider:
    """Simulates System 1 model latency and returns Choice/Noul/Score outputs."""

    def __init__(self, *, delay_sec: float = 0.08, fail_on: set[str] | None = None) -> None:
        self.delay_sec = delay_sec
        self.fail_on = fail_on or set()

    async def evaluate_task(
        self, *, state: dict[str, Any], task: DecisionTask
    ) -> dict[str, Any]:
        await asyncio.sleep(self.delay_sec)
        if task.decision_id in self.fail_on:
            raise System1ProviderError("Simulated System 1 inference outage")
        if task.decision_type == "choice":
            return {
                "type": "choice",
                "choice": "merit_tier_a",
                "answer_confidence": 0.91,
                "action": {"act_probability": 1.0},
            }
        if task.decision_type == "score":
            return {
                "type": "score",
                "score": 1.85,
                "legend": {"0": "not supported", "1": "partially supported", "2": "strongly supported"},
                "answer_confidence": 0.84,
                "action": {"act_probability": 1.0},
            }
        # boolean / noul
        return {
            "type": "noul",
            "noul": 0.92,
            "answer_confidence": 0.92,
            "action": {"act_probability": 1.0},
        }


def _sample_chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=uuid4(),
        document_id=uuid4(),
        document_name="Scholarship_Rules.pdf",
        page_number=4,
        chunk_index=0,
        content=(
            "Merit Scholarship requires 2nd or 3rd year, GPA >= 8.0. "
            "Students holding an existing sports scholarship are not eligible."
        ),
        token_count=20,
        vector_score=0.88,
        fts_score=0.5,
        hybrid_score=0.03,
    )


def test_numeric_predicate_evaluator_handles_valid_and_missing_inputs() -> None:
    gpa_rule = NumericPredicateSpec(
        fact_key="gpa",
        operator="gte",
        threshold=8.0,
        rule_summary="GPA must be at least 8.0",
    )
    passed, msg = evaluate_numeric_predicate({"gpa": 8.5}, gpa_rule)
    assert passed is True
    assert "meets" in msg

    failed, _ = evaluate_numeric_predicate({"gpa": 7.4}, gpa_rule)
    assert failed is False

    missing, _ = evaluate_numeric_predicate({}, gpa_rule)
    assert missing is None

    year_rule = NumericPredicateSpec(
        fact_key="year",
        operator="in_set",
        threshold=["2", "3"],
        rule_summary="Year must be 2 or 3",
    )
    assert evaluate_numeric_predicate({"year": 2}, year_rule)[0] is True
    assert evaluate_numeric_predicate({"year": 1}, year_rule)[0] is False


@pytest.mark.asyncio
async def test_concurrent_system1_execution_and_disqualifier_aggregation() -> None:
    chunk = _sample_chunk()
    plan = DecisionPlan(
        requires_decisions=True,
        combination_mode="all_of",
        tasks=[
            DecisionTask(
                decision_id="year_check",
                decision_name="Academic Year Eligibility",
                decision_type="boolean",
                instructions="Check if academic year is 2nd or 3rd year.",
                required_facts=["year"],
                numeric_predicate=NumericPredicateSpec(
                    fact_key="year",
                    operator="in_set",
                    threshold=["2", "3"],
                    rule_summary="2nd or 3rd year required",
                ),
                evidence_chunk_ids=[chunk.chunk_id],
            ),
            DecisionTask(
                decision_id="gpa_check",
                decision_name="Minimum GPA Requirement",
                decision_type="boolean",
                instructions="Check if GPA >= 8.0.",
                required_facts=["gpa"],
                numeric_predicate=NumericPredicateSpec(
                    fact_key="gpa",
                    operator="gte",
                    threshold=8.0,
                    rule_summary="GPA >= 8.0 required",
                ),
                evidence_chunk_ids=[chunk.chunk_id],
            ),
            DecisionTask(
                decision_id="sports_disqualifier",
                decision_name="Existing Sports Scholarship Exclusion",
                decision_type="boolean",
                instructions="Does the student hold an existing sports scholarship?",
                is_disqualifier=True,
                required_facts=["has_sports_scholarship"],
                evidence_chunk_ids=[chunk.chunk_id],
            ),
            DecisionTask(
                decision_id="policy_category",
                decision_name="Policy Tier Classification",
                decision_type="choice",
                instructions="Select policy category.",
                criteria={"merit_tier_a": "Standard merit", "excluded": "Excluded"},
                required_facts=["year"],
                evidence_chunk_ids=[chunk.chunk_id],
            ),
            DecisionTask(
                decision_id="policy_support",
                decision_name="Policy Alignment Score",
                decision_type="score",
                instructions="Rate policy support.",
                criteria=["not supported", "partially supported", "strongly supported"],
                required_facts=["gpa"],
                evidence_chunk_ids=[chunk.chunk_id],
            ),
        ],
    )

    runner = DecisionRunner(provider=FakeConcurrentSystem1Provider(delay_sec=0.08))
    started = time.perf_counter()
    results = await runner.execute_plan(
        plan=plan,
        user_facts={"year": 2, "gpa": 8.5, "has_sports_scholarship": True},
        chunks=[chunk],
    )
    elapsed = time.perf_counter() - started
    # 3 System 1 calls of 0.08s each should run concurrently in < 0.20s (not 0.24s)
    assert elapsed < 0.20
    assert len(results) == 5

    outcome = DecisionAggregator().aggregate(
        question_type="multi_condition_decision",
        plan=plan,
        decisions=results,
    )
    assert outcome.overall_outcome == "ineligible"
    assert "disqualifying condition" in outcome.summary_text.lower()
    assert outcome.needs_human_review is False


@pytest.mark.asyncio
async def test_missing_evidence_or_provider_failure_produces_indeterminate_review() -> None:
    chunk = _sample_chunk()
    plan = DecisionPlan(
        requires_decisions=True,
        combination_mode="all_of",
        tasks=[
            DecisionTask(
                decision_id="failing_check",
                decision_name="System 1 Check",
                decision_type="choice",
                instructions="Classify tier.",
                criteria={"a": "A", "b": "B"},
                required_facts=["tier"],
                evidence_chunk_ids=[chunk.chunk_id],
            ),
            DecisionTask(
                decision_id="missing_evidence_check",
                decision_name="Missing Evidence Check",
                decision_type="boolean",
                instructions="Verify condition.",
                required_facts=["tier"],
                evidence_chunk_ids=[],  # Missing evidence!
            ),
        ],
    )
    runner = DecisionRunner(provider=FakeConcurrentSystem1Provider(fail_on={"failing_check"}))
    results = await runner.execute_plan(plan=plan, user_facts={"tier": "gold"}, chunks=[chunk])
    assert results[0].status == "error"
    assert results[1].status == "indeterminate"

    outcome = DecisionAggregator().aggregate(
        question_type="multi_condition_decision",
        plan=plan,
        decisions=results,
    )
    assert outcome.overall_outcome == "indeterminate"
    assert outcome.needs_human_review is True
