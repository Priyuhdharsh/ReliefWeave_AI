
from src.schemas.self_rag_schema import (
    RelevanceEvaluation,
    SupportEvaluation,
    UsefulnessEvaluation
)
from src.schemas.crag_schema import CRAGEvaluation


def evaluate_confidence(
    relevance_evaluation: RelevanceEvaluation | None,
    crag_evaluation: CRAGEvaluation | None,
    support_evaluation: SupportEvaluation | None,
    usefulness_evaluation: UsefulnessEvaluation | None
) -> dict:
    """
    Combine ISREL, CRAG, ISSUP and ISUSE results
    to determine the answer confidence level.

    Returns:
        confidence: high, medium or low
        decision: accept, review or fallback
        reasons: list of explanations
    """

    evaluations = [
        relevance_evaluation,
        crag_evaluation,
        support_evaluation,
        usefulness_evaluation
    ]

    if any(evaluation is None for evaluation in evaluations):
        return {
            "confidence": "low",
            "decision": "fallback",
            "reasons": ["One or more evaluation results are missing."]
        }

    reasons = []

    # 1. ISREL - Document relevance
    relevance_values = [
        assessment.relevance
        for assessment in relevance_evaluation.assessments
    ]

    if not relevance_values:
        return {
            "confidence": "low",
            "decision": "fallback",
            "reasons": ["No document relevance assessments available."]
        }

    has_relevant = "relevant" in relevance_values
    has_partial = "partially_relevant" in relevance_values

    if not has_relevant and not has_partial:
        return {
            "confidence": "low",
            "decision": "fallback",
            "reasons": ["No relevant supporting documents were found."]
        }

    if has_partial:
        reasons.append(
            "Some retrieved documents are only partially relevant."
        )

    # 2. CRAG - Evidence coverage
    if crag_evaluation.decision == "incorrect":
        return {
            "confidence": "low",
            "decision": "fallback",
            "reasons": ["CRAG identified insufficient evidence coverage."]
        }

    if crag_evaluation.decision == "ambiguous":
        reasons.append(
            "CRAG identified incomplete evidence coverage."
        )

    # 3. ISSUP - Factual answer support
    if support_evaluation.support_status == "unsupported":
        return {
            "confidence": "low",
            "decision": "fallback",
            "reasons": ["The generated answer is not supported by evidence."]
        }

    if support_evaluation.support_status == "partially_supported":
        reasons.append(
            "Some factual claims are not supported by evidence."
        )

    # 4. ISUSE - Answer usefulness
    if usefulness_evaluation.usefulness == "not_useful":
        return {
            "confidence": "low",
            "decision": "fallback",
            "reasons": [
                "The generated answer does not adequately address the query."
            ]
        }

    if usefulness_evaluation.usefulness == "partially_useful":
        reasons.append(
            "The answer is missing some requested information."
        )

    # 5. Final decision
    if (
        crag_evaluation.decision == "correct"
        and support_evaluation.support_status == "supported"
        and usefulness_evaluation.usefulness == "useful"
        and not has_partial
    ):
        return {
            "confidence": "high",
            "decision": "accept",
            "reasons": [
                "Evidence coverage, factual support and usefulness are strong."
            ]
        }

    return {
        "confidence": "medium",
        "decision": "review",
        "reasons": reasons
    }
