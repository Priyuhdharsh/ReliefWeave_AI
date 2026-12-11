
import pytest

from src.agents.agent_planner import plan_tasks


def test_plan_tasks():
    goal = "Find food centers in T. Nagar, Chennai"

    tasks = plan_tasks(goal)

    assert isinstance(tasks, list)
    assert len(tasks) > 0
    assert all(isinstance(task, str) for task in tasks)
    assert all(task.strip() for task in tasks)


def test_plan_tasks_empty_goal():
    goal = ""

    with pytest.raises(ValueError, match="Goal cannot be empty."):
        plan_tasks(goal)
