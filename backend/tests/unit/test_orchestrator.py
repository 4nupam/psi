"""Unit tests for AIOrchestrator end-to-end collaboration and error handling."""

from typing import TypeVar
from uuid import uuid4

import pytest
from pydantic import BaseModel

from app.core.exceptions import AppError
from app.db.models import Assistant
from app.modules.ai.llm_provider import LLMProviderError, LLMResponseUsage
from app.modules.ai.orchestrator import AIOrchestrator
from app.modules.ai.schemas import (
    CitationClaim,
    ExtractedFact,
    GroundedAnswerDraft,
    LLMDecisionPlan,
    LLMDecisionTask,
    LLMNumericPredicate,
    QueryAnalysis,
)
from app.modules.decision_engine.providers import System1DecisionProvider
from app.modules.decision_engine.runner import DecisionRunner
from app.modules.decision_engine.schemas import DecisionTask
from app.modules.retrieval.schemas import RetrievalResult, RetrievedChunk

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class StubLLMProvider:
    def __init__(self, *, fail: bool = False, chunk_count: int = 1) -> None:
        self.fail = fail
        self.chunk_count = chunk_count

    async def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[SchemaT],
    ) -> tuple[SchemaT, LLMResponseUsage]:
        if self.fail:
            raise LLMProviderError("Simulated Gemini timeout")

        usage = LLMResponseUsage(prompt_tokens=100, completion_tokens=40)
        if response_schema is QueryAnalysis:
            return (
                QueryAnalysis(
                    question_type="multi_condition_decision",
                    requires_structured_decisions=True,
                    extracted_facts=[
                        ExtractedFact(key="year", value="2"),
                        ExtractedFact(key="gpa", value="8.5"),
                        ExtractedFact(key="has_sports_scholarship", value="true"),
                    ],
                    search_queries=["merit scholarship eligibility GPA sports scholarship"],
                ),
                usage,
            )  # type: ignore[return-value]

        if response_schema is LLMDecisionPlan:
            return (
                LLMDecisionPlan(
                    requires_decisions=True,
                    combination_mode="all_of",
                    missing_user_inputs=[],
                    tasks=[
                        LLMDecisionTask(
                            decision_id="gpa_check",
                            decision_name="GPA Requirement",
                            decision_type="boolean",
                            instructions="Check GPA >= 8.0",
                            required_facts=["gpa"],
                            numeric_predicate=LLMNumericPredicate(
                                fact_key="gpa",
                                operator="gte",
                                threshold_values=["8.0"],
                                rule_summary="GPA >= 8.0",
                            ),
                            evidence_chunk_indices=[1] if self.chunk_count else [],
                        ),
                        LLMDecisionTask(
                            decision_id="sports_check",
                            decision_name="Sports Scholarship Exclusion",
                            decision_type="boolean",
                            instructions="Is applicant disqualified due to sports scholarship?",
                            is_disqualifier=True,
                            required_facts=["has_sports_scholarship"],
                            evidence_chunk_indices=[1] if self.chunk_count else [],
                        ),
                    ],
                ),
                usage,
            )  # type: ignore[return-value]

        return (
            GroundedAnswerDraft(
                answer=(
                    "Although your GPA of 8.5 meets the 8.0 minimum, you are not eligible "
                    "because students with an existing sports scholarship are excluded."
                ),
                cited_sources=[
                    CitationClaim(document_name="Scholarship_Rules.pdf", page_number=4)
                ],
                supported_by_evidence=True,
            ),
            usage,
        )  # type: ignore[return-value]


class StubRetrievalService:
    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self.chunks = chunks

    async def retrieve(self, *, organization_id, queries, **kwargs) -> RetrievalResult:
        return RetrievalResult(
            chunks=self.chunks,
            has_relevant_evidence=bool(self.chunks),
            top_vector_score=0.91 if self.chunks else 0.0,
            top_hybrid_score=0.03 if self.chunks else 0.0,
        )


class StubSystem1Provider(System1DecisionProvider):
    async def evaluate_task(self, *, state, task: DecisionTask):
        return {
            "type": "noul",
            "noul": 0.95,
            "answer_confidence": 0.95,
            "action": {"act_probability": 1.0},
        }


class StubUsageRepo:
    def __init__(self) -> None:
        self.logged: list[dict] = []

    async def record_usage(self, **kwargs):
        self.logged.append(kwargs)


class DummySession:
    async def execute(self, *args, **kwargs):
        class _Res:
            def scalar_one_or_none(self):
                return None

        return _Res()

    async def flush(self):
        return None

    async def commit(self):
        return None


def _dummy_assistant() -> Assistant:
    return Assistant(
        id=uuid4(),
        organization_id=uuid4(),
        name="Scholarship Assistant",
        token_hash="h" * 64,
        token_encrypted="enc",
        token_prefix="ast_test...",
        is_active=True,
        settings={},
    )


@pytest.mark.asyncio
async def test_orchestrator_runs_full_collaborative_pipeline(monkeypatch) -> None:
    monkeypatch.setattr("app.modules.ai.orchestrator.bind_tenant_rls", lambda *a, **kw: _noop())

    chunk = RetrievedChunk(
        chunk_id=uuid4(),
        document_id=uuid4(),
        document_name="Scholarship_Rules.pdf",
        page_number=4,
        chunk_index=0,
        content="Merit Scholarship requires 2nd/3rd year, GPA >= 8.0, no sports scholarship.",
        token_count=15,
        vector_score=0.91,
    )
    orch = AIOrchestrator(
        DummySession(),  # type: ignore[arg-type]
        llm_provider=StubLLMProvider(),
        retrieval_service=StubRetrievalService([chunk]),  # type: ignore[arg-type]
        decision_runner=DecisionRunner(provider=StubSystem1Provider()),
    )
    usage_stub = StubUsageRepo()
    orch.usage_repo = usage_stub  # type: ignore[assignment]

    resp = await orch.answer_question(
        assistant=_dummy_assistant(),
        question="I'm in 2nd year, GPA 8.5, have a sports scholarship. Am I eligible?",
    )
    assert resp.answer_status == "answered"
    assert resp.decision_summary is not None
    assert resp.decision_summary.overall_outcome == "ineligible"
    assert len(resp.citations) == 1
    assert resp.citations[0].document_name == "Scholarship_Rules.pdf"
    assert resp.citations[0].page_number == 4
    assert len(usage_stub.logged) == 1


@pytest.mark.asyncio
async def test_orchestrator_returns_insufficient_information_when_no_chunks(monkeypatch) -> None:
    monkeypatch.setattr("app.modules.ai.orchestrator.bind_tenant_rls", lambda *a, **kw: _noop())

    orch = AIOrchestrator(
        DummySession(),  # type: ignore[arg-type]
        llm_provider=StubLLMProvider(),
        retrieval_service=StubRetrievalService([]),  # type: ignore[arg-type]
        decision_runner=DecisionRunner(provider=StubSystem1Provider()),
    )
    usage_stub = StubUsageRepo()
    orch.usage_repo = usage_stub  # type: ignore[assignment]

    resp = await orch.answer_question(
        assistant=_dummy_assistant(),
        question="What is the lunar shuttle schedule?",
    )
    assert resp.answer_status == "insufficient_information"
    assert resp.needs_human_review is True
    assert resp.citations == []


@pytest.mark.asyncio
async def test_orchestrator_handles_llm_provider_failure(monkeypatch) -> None:
    monkeypatch.setattr("app.modules.ai.orchestrator.bind_tenant_rls", lambda *a, **kw: _noop())

    orch = AIOrchestrator(
        DummySession(),  # type: ignore[arg-type]
        llm_provider=StubLLMProvider(fail=True),
        retrieval_service=StubRetrievalService([]),  # type: ignore[arg-type]
        decision_runner=DecisionRunner(provider=StubSystem1Provider()),
    )
    usage_stub = StubUsageRepo()
    orch.usage_repo = usage_stub  # type: ignore[assignment]

    with pytest.raises(AppError) as exc_info:
        await orch.answer_question(
            assistant=_dummy_assistant(),
            question="Am I eligible?",
        )
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "LLM_PROVIDER_UNAVAILABLE"
    assert usage_stub.logged[0]["answer_status"] == "error"


async def _noop() -> None:
    return None
