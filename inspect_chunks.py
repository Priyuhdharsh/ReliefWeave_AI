from pathlib import Path

from src.ingestion.loader import load_txt
from src.ingestion.splitter import split_documents

project_root = Path(__file__).resolve().parent
data_path = project_root / "data" / "documents"

print("SCRIPT PATH:", Path(__file__).resolve())
print("DATA PATH:", data_path)

files = sorted(data_path.glob("*.txt"))

print("FILES FOUND:", len(files))
for file in files:
    print("-", file.name)

documents = [load_txt(str(file)) for file in files]
chunks = split_documents(documents)

print("\n========== ALL GROUND TRUTH CHUNKS ==========")
print("TOTAL CHUNKS:", len(chunks))

for chunk in chunks:
    print("\n" + "=" * 70)
    print("CHUNK ID:", chunk.metadata.get("chunk_id"))
    print("CONTENT:")
    print(chunk.page_content)

print("\n========== INSPECTION COMPLETED ==========")