"""End-to-end QA scenarios executing all 12 test questions across 2 seeded orgs."""

import json
import re
from pathlib import Path
from typing import TypeVar

import pytest
from httpx import AsyncClient
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.rate_limit import public_ask_rate_limiter
from app.modules.ai.llm_provider import LLMResponseUsage
from app.modules.ai.schemas import (
    CitationClaim,
    ExtractedFact,
    GroundedAnswerDraft,
    LLMDecisionPlan,
    LLMDecisionTask,
    LLMNumericPredicate,
    QueryAnalysis,
)
from app.modules.decision_engine.providers import get_system1_provider
from scripts.seed_demo_data import seed_database

SchemaT = TypeVar("SchemaT", bound=BaseModel)
ROOT_DIR = Path(__file__).resolve().parents[3]


class ScenarioLLMProvider:
    """Deterministic structured LLM stub for reproducible CI QA over real RAG + Laya."""

    async def generate_structured(
        self, *, system_instruction: str, prompt: str, response_schema: type[SchemaT]
    ) -> tuple[SchemaT, LLMResponseUsage]:
        usage = LLMResponseUsage(prompt_tokens=120, completion_tokens=45)

        if response_schema is QueryAnalysis:
            q = prompt.replace("Visitor Question:\n", "").strip()
            low = q.lower()
            facts: list[ExtractedFact] = []
            if "second year" in low or "2nd year" in low:
                facts.append(ExtractedFact(key="year", value="2"))
            elif "3rd year" in low or "third year" in low:
                facts.append(ExtractedFact(key="year", value="3"))
            gpa_m = re.search(r"gpa\s*(?:is|of)?\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*gpa", low)
            if gpa_m:
                facts.append(ExtractedFact(key="gpa", value=gpa_m.group(1) or gpa_m.group(2)))
            if "already have a sports scholarship" in low:
                facts.append(ExtractedFact(key="has_sports_scholarship", value="true"))
            elif "no sports scholarship" in low:
                facts.append(ExtractedFact(key="has_sports_scholarship", value="false"))
            hrs_m = re.search(r"(\d+)\s*hours per week", low)
            if hrs_m:
                facts.append(ExtractedFact(key="weekly_hours", value=hrs_m.group(1)))
            ten_m = re.search(r"(\d+)\s*months", low)
            if ten_m:
                facts.append(ExtractedFact(key="tenure_months", value=ten_m.group(1)))

            if "eligible" in low or "qualify" in low:
                q_type = "multi_condition_decision"
                req_dec = True
            elif "compare" in low:
                q_type = "comparison"
                req_dec = False
            elif "how do i" in low or "steps" in low:
                q_type = "procedural"
                req_dec = False
            elif "quiet hours" in low or "receipt" in low:
                q_type = "policy"
                req_dec = False
            else:
                q_type = "direct_info"
                req_dec = False

            return (
                QueryAnalysis(
                    question_type=q_type,  # type: ignore[arg-type]
                    requires_structured_decisions=req_dec,
                    extracted_facts=facts,
                    search_queries=[q],
                ),
                usage,
            )  # type: ignore[return-value]

        if response_schema is LLMDecisionPlan:
            low = prompt.lower()
            # Map retrieved chunk indices dynamically from prompt
            chunk_headers = re.findall(
                r"\[CHUNK_(\d+)\s*\|\s*document_name=([^\|\]]+)\s*\|\s*page_number=(\d+)\]",
                prompt,
            )
            first_idx = int(chunk_headers[0][0]) if chunk_headers else 1

            if "merit scholarship" in low:
                rule_idx = next(
                    (
                        int(i)
                        for i, doc, p in chunk_headers
                        if "Scholarship_Rules" in doc and p in {"2", "3"}
                    ),
                    first_idx,
                )
                return (
                    LLMDecisionPlan(
                        requires_decisions=True,
                        combination_mode="all_of",
                        missing_user_inputs=[],
                        tasks=[
                            LLMDecisionTask(
                                decision_id="academic_year_check",
                                decision_name="Academic Year Eligibility",
                                decision_type="boolean",
                                instructions="Check if student is in 2nd or 3rd year.",
                                required_facts=["year"],
                                numeric_predicate=LLMNumericPredicate(
                                    fact_key="year",
                                    operator="in_set",
                                    threshold_values=["2", "3"],
                                    rule_summary="2nd or 3rd year required",
                                ),
                                evidence_chunk_indices=[rule_idx],
                            ),
                            LLMDecisionTask(
                                decision_id="gpa_threshold_check",
                                decision_name="Minimum GPA Requirement",
                                decision_type="boolean",
                                instructions="Check if cumulative GPA >= 8.0.",
                                required_facts=["gpa"],
                                numeric_predicate=LLMNumericPredicate(
                                    fact_key="gpa",
                                    operator="gte",
                                    threshold_values=["8.0"],
                                    rule_summary="GPA >= 8.0 required",
                                ),
                                evidence_chunk_indices=[rule_idx],
                            ),
                            LLMDecisionTask(
                                decision_id="sports_scholarship_exclusion",
                                decision_name="Existing Sports Scholarship Exclusion",
                                decision_type="boolean",
                                instructions="Does the student hold an existing sports scholarship?",
                                is_disqualifier=True,
                                required_facts=["has_sports_scholarship"],
                                numeric_predicate=LLMNumericPredicate(
                                    fact_key="has_sports_scholarship",
                                    operator="eq",
                                    threshold_values=["true"],
                                    rule_summary="Existing sports scholarship holders are ineligible",
                                ),
                                evidence_chunk_indices=[rule_idx],
                            ),
                            LLMDecisionTask(
                                decision_id="scholarship_policy_support",
                                decision_name="System 1 Policy Alignment Score",
                                decision_type="score",
                                instructions="Rate how strongly policy supports awarding the scholarship.",
                                score_levels=[
                                    "not supported",
                                    "partially supported",
                                    "strongly supported",
                                ],
                                required_facts=["gpa"],
                                evidence_chunk_indices=[rule_idx],
                            ),
                        ],
                    ),
                    usage,
                )  # type: ignore[return-value]

            # NovaCare Parental Leave multi-condition plan
            leave_idx = next(
                (
                    int(i)
                    for i, doc, p in chunk_headers
                    if "Employee_Benefits_Guide" in doc and p == "3"
                ),
                first_idx,
            )
            return (
                LLMDecisionPlan(
                    requires_decisions=True,
                    combination_mode="all_of",
                    missing_user_inputs=[],
                    tasks=[
                        LLMDecisionTask(
                            decision_id="full_time_hours",
                            decision_name="Full-Time Weekly Hours",
                            decision_type="boolean",
                            instructions="Check if weekly_hours >= 30.",
                            required_facts=["weekly_hours"],
                            numeric_predicate=LLMNumericPredicate(
                                fact_key="weekly_hours",
                                operator="gte",
                                threshold_values=["30"],
                                rule_summary="30+ hours/week required",
                            ),
                            evidence_chunk_indices=[leave_idx],
                        ),
                        LLMDecisionTask(
                            decision_id="tenure_requirement",
                            decision_name="Continuous Service Tenure",
                            decision_type="boolean",
                            instructions="Check if tenure_months >= 12.",
                            required_facts=["tenure_months"],
                            numeric_predicate=LLMNumericPredicate(
                                fact_key="tenure_months",
                                operator="gte",
                                threshold_values=["12"],
                                rule_summary=">= 12 months service required",
                            ),
                            evidence_chunk_indices=[leave_idx],
                        ),
                        LLMDecisionTask(
                            decision_id="leave_category",
                            decision_name="System 1 Leave Program Category",
                            decision_type="choice",
                            instructions="Select applicable parental leave program.",
                            choice_criteria=[
                                {
                                    "option_key": "paid_parental_leave_16w",
                                    "description": "16 weeks 100% paid parental leave for eligible full-time staff",
                                },
                                {
                                    "option_key": "ineligible_contractor",
                                    "description": "Not eligible (contractor or insufficient tenure)",
                                },
                            ],
                            required_facts=["weekly_hours", "tenure_months"],
                            evidence_chunk_indices=[leave_idx],
                        ),
                    ],
                ),
                usage,
            )  # type: ignore[return-value]

        # Synthesis: pick top cited chunks from the prompt so citations remain strictly grounded
        chunk_headers = re.findall(
            r"\[CHUNK_(\d+)\s*\|\s*document_name=([^\|\]]+)\s*\|\s*page_number=(\d+)\]",
            prompt,
        )
        # Check if any chunk actually matches the core topic for Q07/Q12 unknown detection
        low_prompt = prompt.lower()
        q_part = low_prompt.split("retrieved knowledge base chunks:")[0]
        if "cryptocurrency" in q_part or "bitcoin" in q_part:
            return (
                GroundedAnswerDraft(
                    answer="The organization's knowledge base does not contain information about cryptocurrency payouts or Bitcoin 401k matching.",
                    cited_sources=[],
                    supported_by_evidence=False,
                ),
                usage,
            )  # type: ignore[return-value]
        if "novacare" in q_part and "novacare" not in low_prompt.split("retrieved knowledge base chunks:")[1]:
            return (
                GroundedAnswerDraft(
                    answer="Apex University's knowledge base does not contain information about NovaCare Health policies.",
                    cited_sources=[],
                    supported_by_evidence=False,
                ),
                usage,
            )  # type: ignore[return-value]

        citations = [
            CitationClaim(document_name=doc.strip(), page_number=int(page))
            for _, doc, page in chunk_headers[:2]
        ]
        return (
            GroundedAnswerDraft(
                answer="Grounded response generated from retrieved policy evidence and System 1 decision evaluation.",
                cited_sources=citations,
                supported_by_evidence=bool(citations),
            ),
            usage,
        )  # type: ignore[return-value]


@pytest.mark.asyncio
async def test_all_12_qa_scenarios_with_real_embeddings_and_laya(
    client: AsyncClient, clean_db, tmp_path: Path, monkeypatch
) -> None:
    await public_ask_rate_limiter.reset()
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path))
    get_settings.cache_clear()

    # Seed 2 organizations + 6 multi-page PDFs using real BAAI/bge-small-en-v1.5 embeddings
    seeded = await seed_database()
    assert set(seeded.keys()) == {"apex", "novacare"}

    stub_llm = ScenarioLLMProvider()
    monkeypatch.setattr("app.modules.ai.orchestrator.get_llm_provider", lambda: stub_llm)

    # Warm real Laya System 1 provider
    _ = get_system1_provider()

    questions = json.loads((ROOT_DIR / "sample_data" / "test_questions.json").read_text())
    assert len(questions) >= 10

    for item in questions:
        org_key = item["organization"]
        token = seeded[org_key]["token"]
        resp = await client.post(
            f"/api/v1/public/assistants/{token}/ask",
            json={"question": item["question"]},
        )
        assert resp.status_code == 200, f"Failed on {item['id']}: {resp.text}"
        body = resp.json()

        assert body["answer_status"] == item["expected_status"], (
            f"{item['id']} ({item['category']}): expected {item['expected_status']}, got {body}"
        )

        if item["expected_status"] == "insufficient_information":
            assert body["citations"] == []
            assert body["needs_human_review"] is True
        else:
            assert len(body["citations"]) >= 1
            cited_docs = {c["document_name"] for c in body["citations"]}
            assert item["expected_document"] in cited_docs, (
                f"{item['id']}: expected {item['expected_document']} in {cited_docs}"
            )
            if "expected_outcome" in item:
                assert body["decision_summary"] is not None
                assert body["decision_summary"]["overall_outcome"] == item["expected_outcome"], (
                    f"{item['id']}: {body['decision_summary']}"
                )
                assert len(body["decision_summary"]["decisions"]) >= 2

    get_settings.cache_clear()
