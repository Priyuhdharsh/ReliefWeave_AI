from unittest.mock import MagicMock
import pytest

from src.evaluation.support_evaluator import evaluate_support

from src.schemas.self_rag_schema import SupportEvaluation

from langchain_core.documents import Document

def test_evaluate_support_success():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.return_value = SupportEvaluation(
        support_status="supported",
        reason="All claims are supported by the evidence.",
        unsupported_claims=[]
    )

    documents = [
        Document(
            page_content="Volunteers must complete the registration form."
        )
    ]

    result = evaluate_support(
        "How can volunteers register?",
        "Volunteers must complete the registration form.",
        documents,
        llm
    )

    assert result.support_status == "supported"
    assert result.unsupported_claims == []
def test_evaluate_support_partially_supported():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.return_value = SupportEvaluation(
        support_status="partially_supported",
        reason="Registration is supported, but the fee is not.",
        unsupported_claims=["Volunteers must pay ₹500."]
    )

    documents = [
        Document(
            page_content="Volunteers must complete the registration form."
        )
    ]

    result = evaluate_support(
        "How can volunteers register?",
        "Volunteers must register and pay ₹500.",
        documents,
        llm
    )

    assert result.support_status == "partially_supported"
    assert len(result.unsupported_claims) == 1
def test_evaluate_support_unsupported():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.return_value = SupportEvaluation(
        support_status="unsupported",
        reason="The answer is not supported by the evidence.",
        unsupported_claims=["Registration costs ₹500."]
    )

    documents = [
        Document(
            page_content="Volunteers must complete the registration form."
        )
    ]

    result = evaluate_support(
        "How much does registration cost?",
        "Registration costs ₹500.",
        documents,
        llm
    )

    assert result.support_status == "unsupported"
def test_evaluate_support_empty_documents():

    llm = MagicMock()

    result = evaluate_support(
        "How can volunteers register?",
        "Volunteers must register online.",
        [],
        llm
    )

    assert result.support_status == "unsupported"
    llm.with_structured_output.assert_not_called()
def test_evaluate_support_invalid_response():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.return_value = SupportEvaluation(
        support_status="unsupported",
        reason="No evidence supports the answer.",
        unsupported_claims=[]
    )

    documents = [
        Document(page_content="Volunteer registration details.")
    ]

    with pytest.raises(ValueError):
        evaluate_support(
            "How can volunteers register?",
            "Registration costs ₹500.",
            documents,
            llm
        )
def test_evaluate_support_llm_failure():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.side_effect = RuntimeError(
        "LLM API failed"
    )

    documents = [
        Document(page_content="Volunteer registration details.")
    ]

    with pytest.raises(RuntimeError):
        evaluate_support(
            "How can volunteers register?",
            "Volunteers can register online.",
            documents,
            llm
        )