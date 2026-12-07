"""Deterministic application logic combining independent System 1 decisions."""

from app.modules.decision_engine.schemas import (
    AggregatedDecisionOutcome,
    DecisionPlan,
    DecisionResult,
)


def _is_condition_satisfied(res: DecisionResult) -> bool | None:
    """Interpret a single DecisionResult as pass/fail/None(indeterminate)."""
    if res.status != "decided" or res.result is None:
        return None
    if res.decision_type in {"boolean", "predicate"}:
        passed = bool(res.result)
        return (not passed) if res.is_disqualifier else passed
    if res.decision_type == "choice":
        val_lower = str(res.result).lower()
        if res.is_disqualifier:
            return "disqualif" not in val_lower and "ineligible" not in val_lower
        return "ineligible" not in val_lower and "not_eligible" not in val_lower
    if res.decision_type == "score":
        # Score on 0..N scale (0 = not supported, >= 0.5 rounds to >= 1 partially/strongly supported)
        if isinstance(res.result, (int, float)):
            return res.result >= 0.5
        return "not" not in str(res.result).lower()
    return None


class DecisionAggregator:
    """Combines independent decision outputs using explicit deterministic rules."""

    def aggregate(
        self,
        *,
        question_type: str,
        plan: DecisionPlan,
        decisions: list[DecisionResult],
    ) -> AggregatedDecisionOutcome:
        missing_info = list(plan.missing_user_inputs)

        if not decisions:
            return AggregatedDecisionOutcome(
                question_type=question_type,
                overall_outcome="indeterminate" if missing_info else "informational",
                combination_rule=plan.combination_mode,
                needs_human_review=bool(missing_info),
                missing_information=missing_info,
                decisions=[],
                summary_text=(
                    "Additional visitor details are required before evaluating eligibility."
                    if missing_info
                    else "No structured eligibility decision required."
                ),
            )

        has_error = any(d.status == "error" for d in decisions)
        has_indeterminate = any(d.status == "indeterminate" for d in decisions)
        ambiguous_conformal = any(len(d.prediction_set) > 1 for d in decisions)

        # 1. Disqualifier override: if any disqualifier explicitly triggered,
        # outcome is ineligible even if other conditions pass.
        disqualifiers_triggered = [
            d
            for d in decisions
            if d.is_disqualifier
            and d.status == "decided"
            and (
                (isinstance(d.result, bool) and d.result is True)
                or (isinstance(d.result, str) and "disqualif" in d.result.lower())
            )
        ]
        if disqualifiers_triggered:
            names = ", ".join(d.decision_name for d in disqualifiers_triggered)
            return AggregatedDecisionOutcome(
                question_type=question_type,
                overall_outcome="ineligible",
                combination_rule=f"{plan.combination_mode}_with_disqualifier_override",
                needs_human_review=False,
                missing_information=missing_info,
                decisions=decisions,
                summary_text=f"Applicant is ineligible due to disqualifying condition: {names}.",
            )

        # 2. If any error or indeterminate or missing input prevents a definitive decision:
        if has_error or has_indeterminate or missing_info:
            return AggregatedDecisionOutcome(
                question_type=question_type,
                overall_outcome="indeterminate",
                combination_rule=plan.combination_mode,
                needs_human_review=True,
                missing_information=missing_info,
                decisions=decisions,
                summary_text=(
                    "One or more required policy checks could not be finalized due to missing "
                    "information or model uncertainty; human review or clarification is needed."
                ),
            )

        # 3. Evaluate combination modes
        statuses = [_is_condition_satisfied(d) for d in decisions]
        if plan.combination_mode == "all_of":
            all_passed = all(s is True for s in statuses)
            failed_names = [
                d.decision_name for d, s in zip(decisions, statuses, strict=True) if s is False
            ]
            outcome = "eligible" if all_passed else "ineligible"
            summary = (
                "All required policy conditions were satisfied."
                if all_passed
                else f"Did not satisfy required condition(s): {', '.join(failed_names)}."
            )
            return AggregatedDecisionOutcome(
                question_type=question_type,
                overall_outcome=outcome,
                combination_rule="all_of",
                needs_human_review=ambiguous_conformal,
                missing_information=[],
                decisions=decisions,
                summary_text=summary,
            )

        if plan.combination_mode == "any_of":
            any_passed = any(s is True for s in statuses)
            outcome = "eligible" if any_passed else "ineligible"
            return AggregatedDecisionOutcome(
                question_type=question_type,
                overall_outcome=outcome,
                combination_rule="any_of",
                needs_human_review=ambiguous_conformal,
                missing_information=[],
                decisions=decisions,
                summary_text=(
                    "At least one qualifying policy path was satisfied."
                    if any_passed
                    else "None of the qualifying policy paths were satisfied."
                ),
            )

        # categorize_and_score
        choice_results = [d for d in decisions if d.decision_type == "choice"]
        primary = (
            str(choice_results[0].result)
            if choice_results and choice_results[0].result is not None
            else "categorized"
        )
        return AggregatedDecisionOutcome(
            question_type=question_type,
            overall_outcome=primary,
            combination_rule="categorize_and_score",
            needs_human_review=ambiguous_conformal,
            missing_information=[],
            decisions=decisions,
            summary_text=f"Policy categorization resolved to '{primary}'.",
        )
