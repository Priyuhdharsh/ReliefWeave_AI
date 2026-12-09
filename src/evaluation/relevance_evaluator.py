
from src.schemas.self_rag_schema import RelevanceEvaluation
from langchain_core.documents import Document


def evaluate_relevance(query, documents, llm):

    # Handle empty retrieval results
    if not documents:
        return RelevanceEvaluation(assessments=[])

    # Prepare retrieved documents with unique IDs
    document_text = "\n\n".join(
        f"Document ID: {index}\n"
        f"Content: {document.page_content}"
        for index, document in enumerate(documents)
    )

    # Create evaluation prompt
    prompt = f"""
    You are a Self-RAG relevance evaluator.

    Your task is to evaluate whether each retrieved
    document is relevant to the user's query.

    USER QUERY:
    {query}

    RETRIEVED DOCUMENTS:
    {document_text}

    EVALUATION RULES:

    1. Evaluate every document independently.

    2. Use "relevant" when the document directly
       helps answer the user's query.

    3. Use "partially_relevant" when the document
       contains some useful information but does
       not fully address the query.

    4. Use "irrelevant" when the document does not
       help answer the user's query.

    5. Provide a clear reason for every assessment.

    6. Use only the document IDs provided above.

    Do not invent document IDs or evidence.
    """

    # Configure structured LLM output
    structured_llm = llm.with_structured_output(
        RelevanceEvaluation
    )

    # Invoke the LLM
    evaluation = structured_llm.invoke(prompt)

    # Validate returned document IDs
    expected_ids = set(range(len(documents)))

    actual_ids = [
        assessment.document_id
        for assessment in evaluation.assessments
    ]

    if len(actual_ids) != len(set(actual_ids)):
        raise ValueError(
            "Duplicate document IDs returned by evaluator."
        )

    if set(actual_ids) != expected_ids:
        raise ValueError(
            "Evaluator returned missing or unexpected document IDs."
        )

    # Maintain original document order
    evaluation.assessments.sort(
        key=lambda assessment: assessment.document_id
    )

    return evaluation
