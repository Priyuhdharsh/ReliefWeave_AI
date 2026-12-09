
from src.models.llm import get_llm
from src.evaluation.relevance_evaluator import evaluate_relevance


def should_retrieve(query, llm):

    prompt = f"""
    You are a retrieval decision evaluator.

    Your task is to determine whether the user's
    query requires external knowledge retrieval.

    USER QUERY:
    {query}

    RULES:

    1. If the query requires current, external,
       or organization-specific information,
       return YES.

    2. If the query can be answered using
       general knowledge, return NO.

    3. Return only YES or NO.
    """

    response = llm.invoke(prompt)

    decision = response.content.strip().upper()

    if decision == "YES":
        return True

    elif decision == "NO":
        return False

    else:
        raise ValueError(
            f"Invalid retrieval decision from LLM: {decision}"
        )


def evaluate_retrieved_documents(query, documents, llm):

    # Handle empty retrieval results
    if not documents:
        return {
            "relevant_documents": [],
            "relevance_evaluation": None
        }

    # Evaluate retrieved documents using ISREL
    evaluation = evaluate_relevance(
        query=query,
        documents=documents,
        llm=llm
    )

    relevant_documents = []

    # Map evaluation results to original documents
    for assessment in evaluation.assessments:

        document = documents[assessment.document_id]

        if assessment.relevance in [
            "relevant",
            "partially_relevant"
        ]:
            relevant_documents.append(document)

    # Return filtered documents and evaluation report
    return {
        "relevant_documents": relevant_documents,
        "relevance_evaluation": evaluation
    }

# if __name__ == "__main__":

#     llm = get_llm()

#     decision = should_retrieve(
#         "What is 2 + 2?",
#         llm
#     )
#     print(f"Decision: {decision}")

#     decision = should_retrieve(
#         "Current volunteer count in Hospital A?",
#         llm
#     )
#     print(f"Decision: {decision}")
