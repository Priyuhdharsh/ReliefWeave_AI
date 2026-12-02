
import re
from langchain_core.documents import Document


def tokenize(text):
    return set(re.findall(r"\b\w+\b", text.lower()))


def distill_context(
    query,
    documents,
    sub_queries,
    max_sentences=3
):

    if not documents or not sub_queries:
        return []

    distilled_docs = []

    # Track sentences to avoid duplicates
    seen_sentences = set()

    # Process each information need separately
    for sub_query in sub_queries:

        print("\nDistilling context for:", sub_query)

        sub_query_tokens = tokenize(sub_query)

        candidates = []

        # Evaluate sentences from all retrieved documents
        for doc in documents:

            sentences = re.split(
                r"(?<=[.!?])\s+",
                doc.page_content
            )

            for sentence in sentences:

                sentence = sentence.strip()

                if not sentence:
                    continue

                sentence_tokens = tokenize(sentence)

                # Calculate sentence relevance to this sub-query
                overlap = sub_query_tokens.intersection(
                    sentence_tokens
                )

                score = (
                    len(overlap) /
                    max(len(sub_query_tokens), 1)
                )

                if score > 0:

                    candidates.append({
                        "sentence": sentence,
                        "score": score,
                        "metadata": doc.metadata
                    })

        # Rank sentences for this information need
        candidates.sort(
            key=lambda item: item["score"],
            reverse=True
        )

        # Select top relevant sentences for this sub-query
        selected = candidates[:max_sentences]

        print("Selected sentences:", len(selected))

        # Convert selected sentences into Documents
        for item in selected:

            sentence = item["sentence"]
            sentence_key = sentence.lower()

            # Avoid duplicate sentences across sub-queries
            if sentence_key in seen_sentences:
                continue

            seen_sentences.add(sentence_key)

            metadata = item["metadata"].copy()

            metadata["sub_query"] = sub_query
            metadata["relevance_score"] = item["score"]

            distilled_docs.append(
                Document(
                    page_content=sentence,
                    metadata=metadata
                )
            )

    return distilled_docs
