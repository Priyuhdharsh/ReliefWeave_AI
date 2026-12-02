from src.models.llm import get_llm


def rewrite_query(query):

    llm = get_llm()

    prompt = f"""
    Rewrite the user's query to improve information retrieval.

    Instructions:
    - Preserve the original meaning and intent.
    - Make the query clear and specific.
    - Use relevant search-friendly keywords.
    - Do not introduce new information needs.
    - Return only the rewritten query.

    Original query: {query}
    """

    response = llm.invoke(prompt)

    rewritten_query = response.content.strip()
    
    return rewritten_query