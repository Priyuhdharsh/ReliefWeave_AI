
from src.schemas.crag_schema import (
    CRAGEvaluation,
    EvidenceAssessment
)
from src.models.llm import get_llm


def evaluate_retrieval_quality(
    query,
    sub_queries,
    documents,
    essential_sub_queries=None
):
    llm = get_llm()

    # If priority classification is empty or not provided,
    # use all subqueries as essential.
    if essential_sub_queries:
        required_indexes = list(essential_sub_queries)
    else:
        required_indexes = list(range(len(sub_queries)))

    # Validate essential sub-query indexes.
    valid_indexes = set(range(len(sub_queries)))
    invalid_required = set(required_indexes) - valid_indexes

    if invalid_required:
        raise ValueError(
            f"Invalid essential sub-query indexes: {invalid_required}"
        )

    sub_query_text = "\n".join(
        f"{index}: {sub_query}"
        for index, sub_query in enumerate(sub_queries)
    )

    essential_query_text = ", ".join(
        str(index) for index in required_indexes
    )

    document_text = "\n\n".join(
        f"Document ID: {index}\n"
        f"Content: {document.page_content}"
        for index, document in enumerate(documents)
    )

    prompt = f"""
    You are a Corrective Retrieval-Augmented Generation (CRAG)
    evidence evaluator.

    Evaluate whether retrieved documents provide evidence
    to answer the ORIGINAL USER QUERY.

    ORIGINAL QUERY:
    {query}

    DECOMPOSED SUB-QUERIES:
    {sub_query_text}

    ESSENTIAL SUB-QUERY INDEXES:
    {essential_query_text}

    RETRIEVED DOCUMENTS:
    {document_text}

    EVALUATION RULES:
    1. Evaluate every sub-query independently.
    2. A sub-query is supported only when the documents contain
       actual evidence answering it.
    3. Identify the document IDs supporting each sub-query.
    4. Populate supported_sub_queries with all sub-query indexes
       that have supporting evidence, including supplementary
       sub-queries.
    5. Populate missing_sub_queries only with unsupported
       essential sub-queries.
    6. Never include unsupported supplementary sub-queries
       in missing_sub_queries.
    7. Do not assume information that is not present
       in the retrieved documents.
    8. Do not invent document IDs or sub-query indexes.
    9. Provide a concise reason explaining the evidence found
       and any missing essential information.

    The application will determine the final decision using
    the essential sub-query indexes.

    Return the evidence assessment only.
    """

    structured_llm = llm.with_structured_output(CRAGEvaluation)
    evaluation = structured_llm.invoke(prompt)

    # Validate supported indexes returned by the LLM.
    supported_indexes = set(evaluation.supported_sub_queries)

    invalid_indexes = supported_indexes - valid_indexes

    if invalid_indexes:
        raise ValueError(
            f"Invalid supported sub-query indexes: {invalid_indexes}"
        )

    # Only essential subqueries determine retrieval quality.
    supported_essential = (
        supported_indexes & set(required_indexes)
    )

    missing_essential = [
        index
        for index in required_indexes
        if index not in supported_indexes
    ]

    # Determine CRAG decision using deterministic Python logic.
    if not missing_essential:
        decision = "correct"
        reason = (
            "All essential sub-queries are supported by "
            "the retrieved documents. Retrieval evidence "
            "is sufficient for the essential requirements."
        )

    elif supported_essential:
        decision = "ambiguous"
        reason = (
            f"Some essential sub-queries are supported "
            f"({sorted(supported_essential)}), but the following "
            f"essential sub-queries are missing "
            f"({missing_essential}). More evidence is required."
        )

    else:
        decision = "incorrect"
        reason = (
            "None of the essential sub-queries are supported "
            "by the retrieved documents. Retrieval evidence "
            "is insufficient."
        )

    print("\n========== CRAG PRIORITY EVALUATION ==========")
    print("Essential indexes:", required_indexes)
    print("Supported indexes:", sorted(supported_indexes))
    print("Supported essential:", sorted(supported_essential))
    print("Missing essential:", missing_essential)
    print("Final CRAG decision:", decision)
    print("Reason:", reason)

    return CRAGEvaluation(
        decision=decision,
        reason=reason,
        supported_sub_queries=sorted(supported_indexes),
        missing_sub_queries=missing_essential,
        evidence=evaluation.evidence
    )
