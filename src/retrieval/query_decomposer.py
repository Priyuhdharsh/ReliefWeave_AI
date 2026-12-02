from src.models.llm import get_llm


def decompose_query(query):

    llm = get_llm()

    prompt = f"""
    Break the user's question into smaller, independent search queries.

    Each query should focus on one distinct information need.

    Preserve the important context from the original question.

    Original question: {query}

    Return the result as a numbered list.
    """
    response = llm.invoke(prompt)
    sub_queries = response.content.strip().split("\n")

    cleaned_queries = []

    for item in sub_queries:

        query = item.strip()

        if query and query[0].isdigit():
            query = query.split(".", 1)[-1].strip()

        if query:
            cleaned_queries.append(query)

    return cleaned_queries
