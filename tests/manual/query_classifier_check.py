from src.retrieval.query_classifier import classify_query

queries = [
    "Where can people get food assistance?",
    "Explain the food assistance process for disaster victims.",
    "How can families get food, medical help, and shelter after a flood?"
]

for query in queries:
    result = classify_query(query)

    print("\nQuery:", query)
    print("Classification:", result)