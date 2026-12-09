
from src.retrieval.query_priority import classify_query_priority


def test_query_priority():

    original_query = (
        "What food assistance is available for disaster-affected "
        "families, and where can they collect it?"
    )

    sub_queries = [
        "What food assistance programs are available?",
        "Which organizations provide food assistance?",
        "Where can families collect food assistance?",
        "What are the eligibility requirements?",
        "How can families apply for assistance?"
    ]

    result = classify_query_priority(
        original_query=original_query,
        sub_queries=sub_queries
    )

    print("\nQUERY PRIORITY RESULT:")
    print(result)

    assert set(result["essential_sub_queries"]).isdisjoint(
        result["supplementary_sub_queries"]
    )

    assert sorted(
        result["essential_sub_queries"]
        + result["supplementary_sub_queries"]
    ) == list(range(len(sub_queries)))
