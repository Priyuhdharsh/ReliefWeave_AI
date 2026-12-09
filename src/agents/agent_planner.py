# def plan_tasks(goal: str):
#     """
#     Plan tasks to achieve a goal.
#     """
#     if goal is None or goal.strip() == "":
#         raise ValueError("Goal cannot be empty.")

#     tasks = []

#     tasks.append(f"Identify the affected areas for: {goal}")
#     tasks.append(f"Find the available food centers for: {goal}")

#     return tasks

# task=plan_tasks("Find food centers in the area")

# for t in task:
#     print(t)

from langchain_core.prompts import ChatPromptTemplate

from src.models.llm import get_llm


def plan_tasks(goal: str):
    """
    Generate tasks dynamically using an LLM.
    """

    if goal is None or goal.strip() == "":
        raise ValueError("Goal cannot be empty.")

    # Step 1: Load LLM
    llm = get_llm()

    # Step 2: Create prompt
    prompt = ChatPromptTemplate.from_template(
        """
        You are an AI task planner.

        Understand the user's goal and break it into
        clear, actionable tasks.

        User Goal: {goal}

        Return only the tasks as a numbered list.
        """
    )

    # Step 3: Create LLM chain
    chain = prompt | llm

    # Step 4: Invoke LLM
    response = chain.invoke({"goal": goal})

    # Step 5: Extract tasks
    tasks = response.content.strip().split("\n")

    return tasks


if __name__ == "__main__":

    tasks = plan_tasks("Find food centers in the area")
    for task in tasks:
        print(f"Generated Task: {task}")
