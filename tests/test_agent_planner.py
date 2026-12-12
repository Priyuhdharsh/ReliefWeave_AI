
import pytest
from unittest.mock import MagicMock, patch

from src.agents.agent_planner import plan_tasks
from src.agents.goal_analyzer import (
    GoalAnalysisResult,
    GoalRequirement,
)
from src.schemas.agent_schema import TaskDefinition


@pytest.fixture
def valid_analysis():
    return GoalAnalysisResult(
        original_goal="Find food centers in T. Nagar, Chennai",
        requirements=[
            GoalRequirement(
                requirement_id="R001",
                description="Identify food centers in T. Nagar, Chennai",
                acceptance_criteria=[
                    "Identify relevant food centers"
                ],
                priority="high",
            )
        ],
        assumptions=[],
        clarification_needed=False,
        clarification_question=None,
    )


@pytest.fixture
def valid_task_plan():
    return [
        TaskDefinition(
            task_id="T001",
            requirement_id="R001",
            description="Search for food centers in T. Nagar, Chennai",
            priority="high",
            acceptance_criteria=[
                "Relevant food centers are identified"
            ],
            dependencies=[],
            status="pending",
        )
    ]


def test_plan_tasks(valid_analysis, valid_task_plan):

    mock_llm = MagicMock()
    mock_structured_llm = MagicMock()
    mock_retrying_llm = MagicMock()

    mock_llm.with_structured_output.return_value = mock_structured_llm
    mock_structured_llm.with_retry.return_value = mock_retrying_llm

    mock_retrying_llm.invoke.return_value = {
        "tasks": [
            task.model_dump()
            for task in valid_task_plan
        ]
    }

    with patch(
        "src.agents.agent_planner.analyze_goal",
        return_value=valid_analysis
    ), patch(
        "src.agents.agent_planner.get_llm",
        return_value=mock_llm
    ):

        tasks = plan_tasks(
            "Find food centers in T. Nagar, Chennai"
        )

    assert isinstance(tasks, list)
    assert len(tasks) > 0
    assert all(isinstance(task, str) for task in tasks)
    assert all(task.strip() for task in tasks)


def test_plan_tasks_empty_goal():

    with pytest.raises(ValueError, match="Goal cannot be empty."):
        plan_tasks("")


def test_plan_tasks_requires_clarification(valid_analysis):

    valid_analysis.clarification_needed = True
    valid_analysis.clarification_question = (
        "Which type of food center are you looking for?"
    )

    with patch(
        "src.agents.agent_planner.analyze_goal",
        return_value=valid_analysis
    ):

        from src.agents.agent_planner import TaskPlanningError

        with pytest.raises(
            TaskPlanningError,
            match="Goal clarification is required"
        ):
            plan_tasks("Find food centers in T. Nagar, Chennai")
