
from langchain_core.documents import Document

from src.retrieval.retrieval_evaluator import evaluate_retrieval_coverage


documents = [
    Document(
        page_content="Food assistance programs provide essential food supplies to disaster-affected families."
    ),
    Document(
        page_content="Relief organizations coordinate volunteers during emergencies."
    ),
    Document(
        page_content="Families can collect food supplies from designated relief centres."
    )
]

sub_queries = [
    "Food assistance programs for disaster-affected families",
    "Organizations providing emergency relief",
    "Locations to collect food supplies",
    "Government application process for food assistance"
]

print("Starting retrieval coverage test...")

coverage_report = evaluate_retrieval_coverage(
    sub_queries=sub_queries,
    documents=documents
)

print("\n========== TEST RESULTS ==========")

for query, result in coverage_report.items():
    print(query, ":", result["status"])
