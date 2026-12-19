import pytest
from unittest.mock import MagicMock

from src.agents.goal_analyzer import (
    GoalExtraction,
    GoalExtractionError,
    analyze_goal,
)


def make_extraction(*, clarification_needed=False, clarification_question=None):
    return GoalExtraction(
        requirements=[
            {
                "description": "Assess the requested emergency situation",
                "acceptance_criteria": [
                    "Return findings supported by available records"
                ],
                "priority": "high",
            }
        ],
        assumptions=[],
        clarification_needed=clarification_needed,
        clarification_question=clarification_question,
    )


class FakeStructuredModel:
    def __init__(self, extraction):
        self.extraction = extraction

    def with_structured_output(self, *_args, **_kwargs):
        return self

    def with_retry(self, **_kwargs):
        return self

    def invoke(self, _prompt):
        return self.extraction


def test_ordinary_flood_request_defaults_to_latest_available_records():
    llm = FakeStructuredModel(
        make_extraction(
            clarification_needed=True,
            clarification_question=(
                "What is the specific timeframe for assessing flood incidents?"
            ),
        )
    )
    result = analyze_goal(
        "Assess flood incidents in Chennai and identify available hospitals, shelters and resources.",
        llm=llm,
    )
    assert result.clarification_needed is False
    assert result.clarification_question is None
    assert any("latest available records" in item for item in result.assumptions)


def test_timeframe_wording_is_handled():
    llm = FakeStructuredModel(
        make_extraction(
            clarification_needed=True,
            clarification_question="What timeframe should be used for this flood assessment?",
        )
    )
    result = analyze_goal("Assess flooding in Chennai.", llm=llm)
    assert result.clarification_needed is False


@pytest.mark.parametrize(
    "goal",
    [
        "Analyze historical flood incidents in Chennai.",
        "Forecast flood risk in Chennai next week.",
        "Predict flooding for the next 48 hours in Chennai.",
    ],
)
def test_explicit_historical_or_forecast_intent_is_not_overridden(goal):
    llm = FakeStructuredModel(
        make_extraction(
            clarification_needed=True,
            clarification_question="What timeframe should be used for this assessment?",
        )
    )
    result = analyze_goal(goal, llm=llm)
    assert result.clarification_needed is True
    assert result.clarification_question is not None


def test_non_temporal_ambiguity_is_not_suppressed():
    llm = FakeStructuredModel(
        make_extraction(
            clarification_needed=True,
            clarification_question="Which district should the emergency response cover?",
        )
    )
    result = analyze_goal(
        "Assess flood incidents and identify shelters.",
        llm=llm,
    )
    assert result.clarification_needed is True
    assert "Which district" in result.clarification_question


def test_non_emergency_temporal_ambiguity_is_not_suppressed():
    llm = FakeStructuredModel(
        make_extraction(
            clarification_needed=True,
            clarification_question="What timeframe should be used for this market analysis?",
        )
    )
    result = analyze_goal("Analyze market trends.", llm=llm)
    assert result.clarification_needed is True


def test_empty_goal_is_rejected_before_llm_call():
    llm = MagicMock()
    with pytest.raises(ValueError, match="Goal cannot be empty"):
        analyze_goal("   ", llm=llm)
    llm.with_structured_output.assert_not_called()


def test_invalid_structured_output_fails_safely():
    llm = FakeStructuredModel({"requirements": []})
    with pytest.raises(GoalExtractionError):
        analyze_goal("Assess flood incidents in Chennai.", llm=llm)
