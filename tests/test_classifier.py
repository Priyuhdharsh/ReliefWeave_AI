
import pytest

from src.decision.classifier import (
    normalize_query,
    contains_keyword,
    classify_decision,
    route_decision
)


# ==========================================
# QUERY NORMALIZATION TESTS
# ==========================================

def test_normalize_query_lowercase():

    result = normalize_query(
        "WHERE CAN I GET FOOD?"
    )

    assert result == "where can i get food?"


def test_normalize_query_removes_extra_spaces():

    result = normalize_query(
        "  Where   can   I   get   food?  "
    )

    assert result == "where can i get food?"


def test_normalize_query_rejects_non_string():

    with pytest.raises(TypeError):

        normalize_query(123)


# ==========================================
# KEYWORD MATCHING TESTS
# ==========================================

def test_contains_keyword_match():

    result = contains_keyword(
        "where can i find food assistance",
        {"food", "medical"}
    )

    assert result is True


def test_contains_keyword_no_match():

    result = contains_keyword(
        "what is artificial intelligence",
        {"food", "medical"}
    )

    assert result is False


def test_contains_keyword_avoids_partial_word_match():

    result = contains_keyword(
        "I want to create a profile",
        {"eat"}
    )

    assert result is False


# ==========================================
# DECISION CLASSIFICATION TESTS
# ==========================================

def test_classify_retrieval_query():

    result = classify_decision(
        "Where can disaster affected families get food assistance?"
    )

    assert result["decision"] == "retrieve"

    assert result["original_query"] == (
        "Where can disaster affected families get food assistance?"
    )


def test_classify_tool_use_query():

    result = classify_decision(
        "Book a medical appointment"
    )

    assert result["decision"] == "tool_use"


def test_classify_clarification_query():

    result = classify_decision(
        "Help me"
    )

    assert result["decision"] == "clarify"


def test_classify_direct_answer_query():

    result = classify_decision(
        "What is artificial intelligence?"
    )

    assert result["decision"] == "direct_answer"


# ==========================================
# DECISION REASON TESTS
# ==========================================

def test_retrieval_decision_has_reason():

    result = classify_decision(
        "Find emergency shelter services"
    )

    assert result["reason"]

    assert "knowledge base" in result["reason"]


def test_tool_decision_has_reason():

    result = classify_decision(
        "Create a new relief request"
    )

    assert result["reason"]

    assert "tool execution" in result["reason"]


def test_clarification_decision_has_reason():

    result = classify_decision(
        "Help me"
    )

    assert "ambiguous" in result["reason"]


def test_direct_answer_decision_has_reason():

    result = classify_decision(
        "What is Python?"
    )

    assert result["reason"]

    assert "direct_answer" in result["decision"]


# ==========================================
# INVALID INPUT TESTS
# ==========================================

def test_classify_empty_query():

    with pytest.raises(ValueError):

        classify_decision("")


def test_classify_whitespace_query():

    with pytest.raises(ValueError):

        classify_decision("   ")


def test_classify_non_string_query():

    with pytest.raises(TypeError):

        classify_decision(123)


# ==========================================
# WORKFLOW ROUTING TESTS
# ==========================================

@pytest.mark.parametrize(
    "query, expected_route",
    [
        (
            "Where can I get food assistance?",
            "retrieval"
        ),
        (
            "Book a medical appointment",
            "tool_execution"
        ),
        (
            "Help me",
            "clarification"
        ),
        (
            "What is artificial intelligence?",
            "response"
        )
    ]
)
def test_route_decision(query, expected_route):

    decision_result = classify_decision(query)

    result = route_decision(decision_result)

    assert result == expected_route


# ==========================================
# DECISION RESULT STRUCTURE TEST
# ==========================================

def test_decision_result_contains_required_fields():

    result = classify_decision(
        "Where can I find emergency food?"
    )

    assert "decision" in result

    assert "reason" in result

    assert "original_query" in result


def test_decision_result_preserves_original_query():

    query = "  Where can I get food assistance?  "

    result = classify_decision(query)

    assert result["original_query"] == query


# ==========================================
# INVALID ROUTING TEST
# ==========================================

def test_route_decision_rejects_invalid_decision():

    invalid_result = {
        "decision": "unknown",
        "reason": "Invalid decision",
        "original_query": "Test"
    }

    with pytest.raises(KeyError):

        route_decision(invalid_result)
