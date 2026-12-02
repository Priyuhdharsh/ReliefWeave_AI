
def evaluate_retrieval_coverage(sub_queries, documents):

    coverage_report = {}

    # Extract document contents
    document_contents = [
        doc.page_content.lower()
        for doc in documents
    ]

    # Evaluate each sub-query
    for query in sub_queries:

        query_words = set(query.lower().split())

        matching_documents = []

        best_match_ratio = 0.0

        # Compare query against retrieved documents
        for doc, content in zip(documents, document_contents):

            document_words = set(content.split())

            matching_words = query_words.intersection(document_words)

            # Calculate keyword match ratio
            match_ratio = (
                len(matching_words) / len(query_words)
                if query_words else 0.0
            )

            if match_ratio > best_match_ratio:
                best_match_ratio = match_ratio

            if match_ratio >= 0.20:
                matching_documents.append({
                    "document": doc,
                    "match_ratio": match_ratio,
                    "matching_words": list(matching_words)
                })

        # Determine coverage status
        if best_match_ratio >= 0.50:
            status = "covered"

        elif best_match_ratio >= 0.20:
            status = "partially_covered"

        else:
            status = "not_covered"

        coverage_report[query] = {
            "status": status,
            "matching_documents": matching_documents,
            "matching_count": len(matching_documents),
            "best_match_ratio": best_match_ratio
        }

    # Print coverage report
    print("\n========== RETRIEVAL COVERAGE EVALUATION ==========")

    for query, result in coverage_report.items():

        print("\nSub-query:", query)
        print("Status:", result["status"])
        print("Matching documents:", result["matching_count"])
        print(
            "Best match ratio:",
            f"{result['best_match_ratio'] * 100:.2f}%"
        )

    # Calculate overall coverage
    covered_count = sum(
        1 for result in coverage_report.values()
        if result["status"] in ["covered", "partially_covered"]
    )

    total_queries = len(sub_queries)

    coverage_percentage = (
        (covered_count / total_queries) * 100
        if total_queries > 0 else 0
    )

    print("\nTotal sub-queries:", total_queries)
    print("Covered or partially covered:", covered_count)
    print(f"Coverage: {coverage_percentage:.2f}%")

    return coverage_report
