"""Deterministic evaluator for policy-derived numeric and set predicates."""

from typing import Any

from app.modules.decision_engine.schemas import NumericPredicateSpec


def _coerce_float(val: Any) -> float | None:
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        cleaned = val.strip().rstrip("%")
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _normalize_scalar(val: Any) -> str:
    return str(val).strip().lower()


def evaluate_numeric_predicate(
    user_facts: dict[str, Any],
    spec: NumericPredicateSpec,
) -> tuple[bool | None, str]:
    """Evaluate a policy-extracted predicate against user facts.

    Returns (None, reason) when required input is missing or unparseable.
    """
    if spec.fact_key not in user_facts or user_facts[spec.fact_key] is None:
        return None, f"Missing required input '{spec.fact_key}' for rule: {spec.rule_summary}"

    raw_val = user_facts[spec.fact_key]

    if spec.operator in {"gte", "gt", "lte", "lt"}:
        actual = _coerce_float(raw_val)
        target = _coerce_float(spec.threshold)
        if actual is None or target is None:
            return (
                None,
                f"Cannot numerically compare '{spec.fact_key}'={raw_val!r} against {spec.threshold!r}.",
            )
        if spec.operator == "gte":
            passed = actual >= target
            sym = ">="
        elif spec.operator == "gt":
            passed = actual > target
            sym = ">"
        elif spec.operator == "lte":
            passed = actual <= target
            sym = "<="
        else:
            passed = actual < target
            sym = "<"
        verb = "meets" if passed else "does not meet"
        return passed, f"{spec.fact_key}={actual:g} {verb} policy condition ({sym} {target:g})."

    if spec.operator == "eq":
        if isinstance(raw_val, bool) or isinstance(spec.threshold, bool):
            passed = bool(raw_val) == bool(spec.threshold)
        else:
            a_num = _coerce_float(raw_val)
            b_num = _coerce_float(spec.threshold)
            if a_num is not None and b_num is not None:
                passed = a_num == b_num
            else:
                passed = _normalize_scalar(raw_val) == _normalize_scalar(spec.threshold)
        verb = "matches" if passed else "does not match"
        return passed, f"{spec.fact_key}={raw_val!r} {verb} policy value {spec.threshold!r}."

    if spec.operator in {"in_set", "not_in_set"}:
        allowed = (
            spec.threshold
            if isinstance(spec.threshold, list)
            else [spec.threshold]
        )
        normalized_set = {_normalize_scalar(x) for x in allowed}
        actual_norm = _normalize_scalar(raw_val)
        # Also handle integer-string equivalence like "2" vs "2nd year"
        in_set = actual_norm in normalized_set
        if spec.operator == "in_set":
            verb = "is within" if in_set else "is outside"
            return in_set, f"{spec.fact_key}={raw_val!r} {verb} allowed set {allowed}."
        passed = not in_set
        verb = "is not in" if passed else "is in excluded"
        return passed, f"{spec.fact_key}={raw_val!r} {verb} set {allowed}."

    return None, f"Unsupported predicate operator '{spec.operator}'."
