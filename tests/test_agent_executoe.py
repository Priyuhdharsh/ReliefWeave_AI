
from types import SimpleNamespace

import pytest

from src.agents import agent_executor
from src.schemas.agent_schema import TaskDefinition, TaskResult


# Test 1: Successful task execution
def test_execute_task_success(monkeypatch):

    documents = [
        SimpleNamespace(
            page_content="Food assistance is available at relief centers.",
            metadata={"source": "food_assistance.txt"}
        )
    ]

    monkeypatch.setattr(
        agent_executor,
        "retrieve_task_context",
        lambda task, resources: documents
    )

    class FakeLLM:

        def __init__(self):
            self.responses = [
                "Food assistance is available at relief centers.",
                "supported"
            ]

        def invoke(self, prompt):
            return SimpleNamespace(
                content=self.responses.pop(0)
            )

    monkeypatch.setattr(
        agent_executor,
        "get_llm",
        lambda: FakeLLM()
    )

    result = agent_executor.execute_task(
        task="Find food assistance",
        resources={},
        previous_results=[]
    )

    assert result["status"] == "completed"
    assert result["evidence_status"] == "supported"
    assert result["retrieved_documents"] == 1
    assert "Food assistance" in result["result"]


# Test 2: Empty task should raise ValueError
def test_execute_task_empty_task():

    with pytest.raises(ValueError, match="Task cannot be empty"):

        agent_executor.execute_task(
            task="",
            resources={}
        )


# Test 3: No relevant documents found
def test_execute_task_no_documents(monkeypatch):

    monkeypatch.setattr(
        agent_executor,
        "retrieve_task_context",
        lambda task, resources: []
    )

    result = agent_executor.execute_task(
        task="Find food assistance",
        resources={}
    )

    assert result["status"] == "completed"
    assert result["evidence_status"] == "not_found"
    assert result["retrieved_documents"] == 0

    assert (
        "No relevant supporting information"
        in result["result"]
    )


# Test 4: Multiple structured tasks execute successfully
def test_execute_tasks_success(monkeypatch):

    tasks = [
        TaskDefinition(
            task_id="T001",
            requirement_id="R001",
            description="Find food centers",
            priority="high",
            dependencies=[],
            acceptance_criteria=[
                "Identify available food centers"
            ]
        ),
        TaskDefinition(
            task_id="T002",
            requirement_id="R001",
            description="Identify available services",
            priority="medium",
            dependencies=["T001"],
            acceptance_criteria=[
                "Identify services offered"
            ]
        )
    ]

    resources = {"chunks": []}

    initialize_calls = []
    executed_tasks = []

    monkeypatch.setattr(
        agent_executor,
        "plan_tasks",
        lambda goal, structured=False: tasks
    )

    monkeypatch.setattr(
        agent_executor,
        "initialize_resources",
        lambda: initialize_calls.append(True) or resources
    )

    def fake_execute_task(
        task,
        resources,
        previous_results,
        acceptance_criteria=None
    ):

        executed_tasks.append(task)

        return {
            "status": "completed",
            "evidence_status": "supported",
            "retrieved_documents": 2,
            "result": f"Result for {task}"
        }

    monkeypatch.setattr(
        agent_executor,
        "execute_task",
        fake_execute_task
    )

    results = agent_executor.execute_tasks(
        "Find food assistance"
    )

    assert len(results) == 2

    assert all(
        isinstance(result, TaskResult)
        for result in results
    )

    assert results[0].task == "Find food centers"
    assert results[0].status == "completed"

    assert results[1].task == "Identify available services"
    assert results[1].status == "completed"

    assert executed_tasks == [
        "Find food centers",
        "Identify available services"
    ]

    assert len(initialize_calls) == 1


# Test 5: Empty goal should raise ValueError
def test_execute_tasks_empty_goal():

    with pytest.raises(ValueError, match="Goal cannot be empty"):

        agent_executor.execute_tasks("")


# Test 6: Tasks should execute in dependency order
def test_order_tasks_by_dependencies():

    task_2 = TaskDefinition(
        task_id="T002",
        requirement_id="R001",
        description="Find hospitals",
        priority="high",
        dependencies=["T001"],
        acceptance_criteria=["Identify hospitals"]
    )

    task_1 = TaskDefinition(
        task_id="T001",
        requirement_id="R001",
        description="Identify affected locations",
        priority="high",
        dependencies=[],
        acceptance_criteria=["Identify affected locations"]
    )

    ordered_tasks = agent_executor.order_tasks_by_dependencies(
        [task_2, task_1]
    )

    assert [
        task.task_id for task in ordered_tasks
    ] == ["T001", "T002"]


# Test 7: Dependent tasks should be blocked when prerequisite fails
def test_execute_tasks_blocks_dependent_tasks(monkeypatch):

    tasks = [
        TaskDefinition(
            task_id="T001",
            requirement_id="R001",
            description="Find food centers",
            priority="high",
            dependencies=[],
            acceptance_criteria=["Identify food centers"]
        ),
        TaskDefinition(
            task_id="T002",
            requirement_id="R001",
            description="Identify services at food centers",
            priority="medium",
            dependencies=["T001"],
            acceptance_criteria=["Identify available services"]
        )
    ]

    monkeypatch.setattr(
        agent_executor,
        "plan_tasks",
        lambda goal, structured=False: tasks
    )

    monkeypatch.setattr(
        agent_executor,
        "initialize_resources",
        lambda: {"chunks": []}
    )

    executed_tasks = []

    def fake_execute_task(
        task,
        resources,
        previous_results,
        acceptance_criteria=None
    ):

        executed_tasks.append(task)

        return {
            "status": "completed",
            "evidence_status": "not_found",
            "retrieved_documents": 0,
            "result": "No supporting evidence found."
        }

    monkeypatch.setattr(
        agent_executor,
        "execute_task",
        fake_execute_task
    )

    results = agent_executor.execute_tasks(
        "Find food assistance"
    )

    assert len(results) == 2

    # First task executes but has insufficient evidence.
    assert results[0].status == "completed"
    assert results[0].evidence_status == "not_found"

    # Second task must not execute.
    assert results[1].status == "failed"
    assert "BLOCKED" in results[1].result

    assert executed_tasks == ["Find food centers"]
