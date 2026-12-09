
from src.schemas.self_rag_schema import SupportEvaluation


def evaluate_support(query, answer, documents, llm):

    # Handle empty evidence
    if not documents:
        return SupportEvaluation(
            support_status="unsupported",
            reason="No retrieved evidence is available to verify the answer.",
            unsupported_claims=[answer] if answer.strip() else []
        )

    # Prepare retrieved evidence
    document_text = "\n\n".join(
        f"Document ID: {index}\n"
        f"Content: {document.page_content}"
        for index, document in enumerate(documents)
    )

    # Create evaluation prompt
    prompt = f"""
    You are a Self-RAG support evaluator.

    Your task is to evaluate whether the generated
    answer is supported by the retrieved documents.

    USER QUERY:
    {query}

    GENERATED ANSWER:
    {answer}

    RETRIEVED EVIDENCE:
    {document_text}

    EVALUATION RULES:

    1. Evaluate the factual claims in the generated answer.

    2. Use "supported" when all factual claims are
       supported by the retrieved evidence.

    3. Use "partially_supported" when some factual
       claims are supported but others are not.

    4. Use "unsupported" when the answer contains
       no factual claims supported by the evidence.

    5. Identify every unsupported factual claim.

    6. Do not assume information that is not present
       in the retrieved documents.

    7. Provide a clear explanation for your decision.

    8. If the answer contains no factual claims,
       classify it as unsupported.

    Return only the structured evaluation.
    """

    # Configure structured LLM output
    structured_llm = llm.with_structured_output(
        SupportEvaluation
    )

    # Invoke the LLM
    evaluation = structured_llm.invoke(prompt)

    # Validate evaluation consistency
    if (
        evaluation.support_status == "supported"
        and evaluation.unsupported_claims
    ):
        raise ValueError(
            "Supported evaluation cannot contain unsupported claims."
        )

    if (
        evaluation.support_status == "unsupported"
        and not evaluation.unsupported_claims
    ):
        raise ValueError(
            "Unsupported evaluation must identify unsupported claims."
        )

    return evaluation
