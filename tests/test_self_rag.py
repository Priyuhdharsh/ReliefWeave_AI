from unittest.mock import MagicMock
import pytest

from src.retrieval.self_rag import should_retrieve
from unittest.mock import patch
from langchain_core.documents import Document

from src.retrieval.self_rag import evaluate_retrieved_documents

def test_should_retrieve_yes():

    # Arrange
    llm = MagicMock()
    llm.invoke.return_value.content = "YES"

    # Act
    result = should_retrieve("What is 2 + 2?", llm)

    # Assert
    assert result == True

def test_should_retrieve_no():

    # Arrange
    llm = MagicMock()
    llm.invoke.return_value.content = "NO"

    # Act
    result = should_retrieve("What is 2 + 2?", llm)

    # Assert
    assert result == False

def test_should_retrieve_llm_failure():

    # Arrange
    llm = MagicMock()
    llm.invoke.side_effect = RuntimeError("LLM API failed")

    # Act & Assert
    with pytest.raises(RuntimeError):
        should_retrieve("What is 2 + 2?", llm)
        
def test_should_retrieve_invalid_response():

    # Arrange
    llm = MagicMock()
    llm.invoke.return_value.content = "MAYBE"

    # Act & Assert
    with pytest.raises(ValueError):
        should_retrieve("What is 2 + 2?", llm)

def test_evaluate_retrieved_documents_success():

    documents = [
        Document(page_content="Volunteer registration process."),
        Document(page_content="Food distribution details."),
        Document(page_content="Volunteer application process.")
    ]

    mock_evaluation = MagicMock()

    mock_evaluation.assessments = [
        MagicMock(document_id=0, relevance="relevant"),
        MagicMock(document_id=1, relevance="irrelevant"),
        MagicMock(document_id=2, relevance="partially_relevant")
    ]

    llm = MagicMock()

    with patch(
        "src.retrieval.self_rag.evaluate_relevance",
        return_value=mock_evaluation
    ):

        result = evaluate_retrieved_documents(
            "How can volunteers register?",
            documents,
            llm
        )

    assert len(result["relevant_documents"]) == 2

    assert result["relevant_documents"][0] is documents[0]
    assert result["relevant_documents"][1] is documents[2]

    assert result["relevance_evaluation"] is mock_evaluation

def test_evaluate_retrieved_documents_all_irrelevant():

    documents = [
        Document(page_content="Food distribution."),
        Document(page_content="Medical assistance.")
    ]

    mock_evaluation = MagicMock()

    mock_evaluation.assessments = [
        MagicMock(document_id=0, relevance="irrelevant"),
        MagicMock(document_id=1, relevance="irrelevant")
    ]

    with patch(
        "src.retrieval.self_rag.evaluate_relevance",
        return_value=mock_evaluation
    ):

        result = evaluate_retrieved_documents(
            "How can volunteers register?",
            documents,
            MagicMock()
        )

    assert result["relevant_documents"] == []

def test_evaluate_retrieved_documents_empty():

    llm = MagicMock()

    result = evaluate_retrieved_documents(
        "How can volunteers register?",
        [],
        llm
    )

    assert result["relevant_documents"] == []
    assert result["relevance_evaluation"] is None
    
def test_evaluate_retrieved_documents_calls_evaluator():

    documents = [
        Document(page_content="Volunteer registration.")
    ]

    mock_evaluation = MagicMock()

    mock_evaluation.assessments = [
        MagicMock(document_id=0, relevance="relevant")
    ]

    with patch(
        "src.retrieval.self_rag.evaluate_relevance",
        return_value=mock_evaluation
    ) as mock_evaluator:

        evaluate_retrieved_documents(
            "How can volunteers register?",
            documents,
            MagicMock()
        )

        mock_evaluator.assert_called_once()