
from src.agents.agent_executor import execute_tasks


def run_agent(goal: str):

    if goal is None or not goal.strip():
        raise ValueError("Goal cannot be empty.")

    results = execute_tasks(goal)

    return results


if __name__ == "__main__":

    goal = "Find food assistance available for disaster-affected families."

    results = run_agent(goal)

    print("\n========== FINAL EXECUTION RESULTS ==========")

    for item in results:
        print(item.model_dump_json(indent=2))
