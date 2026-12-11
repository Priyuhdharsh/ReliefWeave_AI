
import re
from typing import TypedDict, Literal


# ==========================================
# DECISION TYPES
# ==========================================

DecisionType = Literal[
    "retrieve",
    "tool_use",
    "clarify",
    "direct_answer"
]


class DecisionResult(TypedDict):
    decision: DecisionType
    reason: str
    original_query: str


# ==========================================
# KEYWORD DEFINITIONS
# ==========================================

TOOL_ACTION_KEYWORDS = {
    "book",
    "send",
    "create",
    "update",
    "delete",
    "save",
    "schedule",
    "submit",
    "register",
    "notify",
    "cancel",
    "upload",
    "download"
}

RETRIEVAL_KEYWORDS = {
    "find",
    "search",
    "locate",
    "where",
    "which",
    "list",
    "available",
    "information",
    "details",
    "centres",
    "centers",
    "services",
    "shelter",
    "food",
    "medical",
    "assistance",
    "relief"
}

CLARIFICATION_PATTERNS = {
    "help me",
    "do it",
    "do that",
    "please do",
    "handle it",
    "what about that"
}


# ==========================================
# TEXT PREPROCESSING
# ==========================================

def normalize_query(query: str) -> str:
    """
    Normalize the incoming query.

    - Convert to lowercase
    - Remove extra spaces
    - Remove unnecessary punctuation
    """

    if not isinstance(query, str):
        raise TypeError("Query must be a string.")

    normalized = query.strip().lower()

    normalized = re.sub(
        r"\s+",
        " ",
        normalized
    )

    return normalized


# ==========================================
# KEYWORD MATCHING
# ==========================================

def contains_keyword(
    query: str,
    keywords: set
) -> bool:
    """
    Check whether the query contains
    any keyword from the supplied set.
    """

    words = set(
        re.findall(r"\b[\w]+\b", query)
    )

    return bool(words.intersection(keywords))


# ==========================================
# DECISION CLASSIFIER
# ==========================================

def classify_decision(query: str) -> DecisionResult:
    """
    Decide what the agent should do next.

    Possible decisions:

    1. retrieve
       Retrieve information from the knowledge base.

    2. tool_use
       Execute an action using an available tool.

    3. clarify
       Ask the user for missing information.

    4. direct_answer
       Answer without knowledge-base retrieval.
    """

    normalized_query = normalize_query(query)

    if not normalized_query:
        raise ValueError("Query cannot be empty.")

    print("\n========== DECISION CLASSIFICATION ==========")

    print("Query:", normalized_query)

    # --------------------------------------
    # DECISION 1: CLARIFICATION
    # --------------------------------------

    if normalized_query in CLARIFICATION_PATTERNS:

        result = {
            "decision": "clarify",
            "reason": (
                "The request is ambiguous. "
                "More information is required."
            ),
            "original_query": query
        }

    # --------------------------------------
    # DECISION 2: TOOL EXECUTION
    # --------------------------------------

    elif contains_keyword(
        normalized_query,
        TOOL_ACTION_KEYWORDS
    ):

        result = {
            "decision": "tool_use",
            "reason": (
                "The user requested an action "
                "that may require tool execution."
            ),
            "original_query": query
        }

    # --------------------------------------
    # DECISION 3: KNOWLEDGE RETRIEVAL
    # --------------------------------------

    elif contains_keyword(
        normalized_query,
        RETRIEVAL_KEYWORDS
    ):

        result = {
            "decision": "retrieve",
            "reason": (
                "The query requires information "
                "from the ReliefWeave knowledge base."
            ),
            "original_query": query
        }

    # --------------------------------------
    # DECISION 4: DIRECT RESPONSE
    # --------------------------------------

    else:

        result = {
            "decision": "direct_answer",
            "reason": (
                "The query does not appear to require "
                "knowledge-base retrieval or tool execution."
            ),
            "original_query": query
        }

    print("Decision:", result["decision"])
    print("Reason:", result["reason"])

    return result


# ==========================================
# ROUTING HELPER
# ==========================================

def route_decision(
    decision_result: DecisionResult
) -> str:
    """
    Convert the classifier result into
    a workflow route.
    """

    decision = decision_result["decision"]

    routes = {
        "retrieve": "retrieval",
        "tool_use": "tool_execution",
        "clarify": "clarification",
        "direct_answer": "response"
    }

    return routes[decision]


# ==========================================
# MAIN - MANUAL TESTING
# ==========================================

if __name__ == "__main__":

    test_queries = [
        "Where can disaster affected families get food assistance?",
        "Book a medical appointment",
        "Help me",
        "What is artificial intelligence?"
    ]

    for query in test_queries:

        result = classify_decision(query)

        route = route_decision(result)

        print("Final Decision:", result)
        print("Workflow Route:", route)
        print("-" * 60)
