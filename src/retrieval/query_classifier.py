from src.models.llm import get_llm

def classify_query(query):

    llm = get_llm()
    
    prompt = f"""
    Classify the following user query into exactly one category:

    1. focused - A specific question asking for one particular piece of information.
    2. broad - A question requiring a wider explanation or multiple aspects of one topic.
    3. multi_part - A question containing multiple distinct information needs.

    User query: {query}

    Return only one category:
    focused, broad, or multi_part.
    """
    response = llm.invoke(prompt)
    
    category = response.content.strip().lower()
    
    valid_categories = [
        "focused",
        "broad",
        "multi_part"
    ]

    if category not in valid_categories:
        raise ValueError(
            f"Invalid query category returned: {category}"
        )

    return category