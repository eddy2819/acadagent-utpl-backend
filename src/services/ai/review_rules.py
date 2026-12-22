"""Deterministic checks have priority over semantic recommendations."""

import hashlib
import json
from collections.abc import Collection

from src.enums import AIReviewDecision as Decision
from src.enums import AIReviewSeverity
from src.enums import AIReviewStatus as Status
from src.schemas.ai_academic_review import AcademicOutput, ReviewOutcome, ReviewScope
from src.schemas.ai_supervision import AIReviewResult, AISupervisionConfiguration


def fingerprint(data: object) -> str:
    payload = json.dumps(
        data, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def check_claims(
    output: AcademicOutput,
    *,
    required: frozenset[str],
    references: Collection[tuple[str, str]],
    policy: AISupervisionConfiguration,
    require_evidence: bool,
) -> tuple[str, ...]:
    issues = set()
    values: dict[str, tuple[bool, object]] = {}
    for claim in output.claims:
        key = claim.criterion
        value = claim.value
        if isinstance(value, str):
            value = " ".join(value.split()).casefold()
            if not value:
                issues.add("empty_claim")
        if (
            policy.check_consistency
            and key in values
            and values[key] != (isinstance(value, bool), value)
        ):
            issues.add("contradictory_claims")
        values[key] = (isinstance(value, bool), value)
        if (
            require_evidence or policy.require_traceable_evidence
        ) and not claim.evidence_refs:
            issues.add("missing_evidence")
        if policy.verify_citations or policy.require_traceable_evidence:
            if any((key, ref) not in references for ref in claim.evidence_refs):
                issues.add("unverified_citation")
    if policy.check_completeness and required.difference(values):
        issues.add("incomplete_criteria")
    return tuple(sorted(issues))


def decide(
    scope: ReviewScope,
    result: AIReviewResult | None,
    *,
    max_cycles: int,
    failure: str | None = None,
) -> ReviewOutcome:
    issues = set(scope.issues)
    if failure:
        issues.add(failure)
    if result is None:
        issues.add("review_failed")
    elif any(f.severity == AIReviewSeverity.CRITICAL for f in result.findings):
        issues.add("critical_finding")
    elif result.decision == Decision.ESCALATE_TO_HUMAN:
        issues.add("reviewer_escalation")
    elif result.decision != Decision.VALIDATE:
        issues.add(result.decision.value)

    def human() -> ReviewOutcome:
        return ReviewOutcome(
            status=Status.HUMAN_REVIEW_REQUIRED,
            decision=Decision.ESCALATE_TO_HUMAN,
            cycle=scope.cycle,
            reasons=tuple(sorted(issues)),
            missing_criteria=scope.missing_criteria,
            requires_human=True,
        )

    if failure or issues.intersection(
        {"review_failed", "critical_finding", "reviewer_escalation"}
    ):
        return human()
    if issues:
        if scope.cycle >= max_cycles:
            issues.add("correction_limit")
            return human()
        evidence = bool(
            issues.intersection(
                {
                    "missing_evidence",
                    "unverified_citation",
                    Decision.REQUEST_EVIDENCE.value,
                }
            )
        )
        return ReviewOutcome(
            status=Status.INSUFFICIENT_EVIDENCE
            if evidence
            else Status.CORRECTION_REQUIRED,
            decision=Decision.REQUEST_EVIDENCE
            if evidence
            else Decision.REQUEST_CORRECTION,
            cycle=scope.cycle + 1,
            reasons=tuple(sorted(issues)),
            missing_criteria=scope.missing_criteria,
            requires_human=False,
        )
    if scope.final:
        issues.add("final_human_review")
        return human()
    return ReviewOutcome(
        status=Status.VALIDATED,
        decision=Decision.VALIDATE,
        cycle=scope.cycle,
        reasons=(),
        requires_human=False,
    )
