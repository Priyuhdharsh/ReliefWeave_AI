from src.retrieval.crag_schema import (
    CRAGEvaluation,
    EvidenceAssessment
)

from src.models.llm import get_llm


def evaluate_retrieval_quality(
    query,
    sub_queries,
    documents
):

    llm = get_llm()

    sub_query_text = "\n".join(
        f"{index}: {sub_query}"
        for index, sub_query in enumerate(sub_queries)
    )

    document_text = "\n\n".join(
        f"Document ID: {index}\n"
        f"Content: {document.page_content}"
        for index, document in enumerate(documents)
    )

    prompt = f"""
    You are a Corrective Retrieval-Augmented Generation (CRAG)
    evidence evaluator.

    Your task is to evaluate whether the retrieved documents
    provide sufficient evidence to answer the user's query.

    ORIGINAL QUERY:
    {query}

    SUB-QUERIES:
    {sub_query_text}

    RETRIEVED DOCUMENTS:
    {document_text}

    EVALUATION RULES:

    1. Evaluate every sub-query independently.

    2. A sub-query is supported only when the retrieved
       documents contain relevant evidence that answers it.

    3. Do not assume information that is not present
       in the retrieved documents.

    4. Identify which document IDs support each sub-query.

    5. Classify the overall retrieval quality:

       - correct:
         All sub-queries have sufficient supporting evidence.

       - ambiguous:
         Some sub-queries have supporting evidence,
         but others are missing or insufficient.

       - incorrect:
         No sub-query has sufficient supporting evidence.

    6. Return only evidence-based assessments.

    Do not invent document IDs or sub-query indexes.
    """
    structured_llm = llm.with_structured_output(
        CRAGEvaluation
    )

    evaluation = structured_llm.invoke(prompt)

    return evaluation
