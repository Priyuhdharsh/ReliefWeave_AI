
from src.schemas.self_rag_schema import UsefulnessEvaluation


def evaluate_usefulness(query, answer, llm):

    # Handle empty answer
    if not answer or not answer.strip():
        return UsefulnessEvaluation(
            usefulness="not_useful",
            reason="The generated answer is empty.",
            missing_information=[
                "A meaningful answer to the user's query."
            ]
        )

    # Create evaluation prompt
    prompt = f"""
    You are a Self-RAG usefulness evaluator.

    Your task is to evaluate whether the generated
    answer adequately addresses the user's query.

    USER QUERY:
    {query}

    GENERATED ANSWER:
    {answer}

    EVALUATION RULES:

    1. Evaluate how well the answer addresses the user's query.

    2. Use "useful" when the answer directly and
       sufficiently addresses the query.

    3. Use "partially_useful" when the answer addresses
       some aspects but misses important information.

    4. Use "not_useful" when the answer fails to
       address the user's query.

    5. Identify important missing information.

    6. Do not assume information that is not present
       in the generated answer.

    7. Provide a clear explanation for your decision.

    8. If the answer is empty or meaningless,
       classify it as "not_useful".

    Return only the structured evaluation.
    """

    # Configure structured LLM output
    structured_llm = llm.with_structured_output(
        UsefulnessEvaluation
    )

    # Invoke the LLM
    evaluation = structured_llm.invoke(prompt)

    # Validate evaluation consistency
    if (
        evaluation.usefulness == "useful"
        and evaluation.missing_information
    ):
        raise ValueError(
            "Useful evaluation cannot contain missing information."
        )

    if (
        evaluation.usefulness == "not_useful"
        and not evaluation.missing_information
    ):
        raise ValueError(
            "Not useful evaluation must identify missing information."
        )

    return evaluation
