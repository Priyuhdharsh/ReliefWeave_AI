import hashlib
import re
from pathlib import Path
from collections import defaultdict

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document


def _generate_chunk_id(source: str, chunk_index: int, content: str) -> str:
    """
    Generate a deterministic chunk ID using source, chunk position,
    and content hash.
    """

    source_name = Path(source).stem.lower()

    source_prefix = re.sub(
        r"[^a-z0-9]+",
        "_",
        source_name
    ).strip("_")

    content_hash = hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()[:12]

    return f"{source_prefix}_{chunk_index:03d}_{content_hash}"


def split_documents(docs, chunk_size=500, chunk_overlap=100):

    if not isinstance(docs, list):
        raise TypeError("docs must be a list of Document objects")

    if not docs:
        raise ValueError("docs cannot be empty")

    if not all(isinstance(doc, Document) for doc in docs):
        raise TypeError("All items in docs must be Document objects")

    if not isinstance(chunk_size, int) or isinstance(chunk_size, bool):
        raise TypeError("chunk_size must be an integer")

    if not isinstance(chunk_overlap, int) or isinstance(chunk_overlap, bool):
        raise TypeError("chunk_overlap must be an integer")

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")

    if chunk_overlap < 0:
        raise ValueError("chunk_overlap cannot be negative")

    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap
    )

    chunks = splitter.split_documents(docs)

    # Maintain an independent chunk index for each source document.
    source_counters = defaultdict(int)

    for chunk in chunks:

        source = chunk.metadata.get("source", "unknown_source")

        chunk_index = source_counters[source]
        source_counters[source] += 1

        chunk_id = _generate_chunk_id(
            source=source,
            chunk_index=chunk_index,
            content=chunk.page_content
        )

        # Preserve existing metadata and add chunk identity.
        chunk.metadata = {
            **chunk.metadata,
            "chunk_id": chunk_id,
            "chunk_index": chunk_index
        }

    return chunks