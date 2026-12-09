from src.agents.agent_planner import plan_tasks
import pytest

def test_plan_tasks():
    goal = "Find food centers in the area"
    tasks = plan_tasks(goal)

    assert len(tasks) > 0
    assert isinstance(tasks, list)
    assert all(task.strip() for task in tasks)
    
  

def test_plan_tasks_empty_goal():
    goal = ""

    with pytest.raises(ValueError, match="Goal cannot be empty."):
        plan_tasks(goal)