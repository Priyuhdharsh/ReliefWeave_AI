
from src.models.llm import get_llm


def classify_query_priority(
    original_query,
    sub_queries
):

    if not sub_queries:
        return {
            "essential_sub_queries": [],
            "supplementary_sub_queries": []
        }

    llm = get_llm()

    numbered_queries = "\n".join(
        f"{index}: {query}"
        for index, query in enumerate(sub_queries)
    )

    prompt = f"""
    You are a query priority classifier for an Agentic RAG system.

    Your task is to classify decomposed sub-queries based on
    the information explicitly requested in the original query.

    ORIGINAL USER QUERY:
    {original_query}

    DECOMPOSED SUB-QUERIES:
    {numbered_queries}

    CLASSIFICATION RULES:

    1. Essential:
       Information explicitly requested by the user or
       necessary to answer the original query correctly.

    2. Supplementary:
       Additional information that may improve the answer
       but is not necessary to answer the original query.

    3. Do not consider every decomposed sub-query essential.

    4. Preserve the original user's intent.

    5. Do not invent new sub-query indexes.

    Return the result in this exact format:

    Essential: [0, 2]
    Supplementary: [1, 3, 4]

    Return only the two classification lines.
    """

    response = llm.invoke(prompt)

    output = response.content.strip()

    essential = []
    supplementary = []

    for line in output.splitlines():

        line = line.strip()

        if line.startswith("Essential:"):
            values = line.split(":", 1)[1].strip()
            essential = [
                int(value.strip())
                for value in values.strip("[]").split(",")
                if value.strip()
            ]

        elif line.startswith("Supplementary:"):
            values = line.split(":", 1)[1].strip()
            supplementary = [
                int(value.strip())
                for value in values.strip("[]").split(",")
                if value.strip()
            ]

    # Validate classification indexes
    valid_indexes = set(range(len(sub_queries)))

    classified_indexes = essential + supplementary

    if (
        len(classified_indexes) != len(set(classified_indexes))
        or set(classified_indexes) != valid_indexes
    ):
        raise ValueError(
            "Invalid query priority classification. "
            "Every sub-query must be classified exactly once."
        )

    return {
        "essential_sub_queries": essential,
        "supplementary_sub_queries": supplementary
    }
