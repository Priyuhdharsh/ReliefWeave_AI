from src.retrieval.query_decomposer import decompose_query

query = "Where can disaster victims get clean water, food, and medical treatment?"

sub_queries = decompose_query(query)

print("\nOriginal Query:", query)
print("\nGenerated Sub Queries:")

for item in sub_queries:
    print("-", item)

print("\nTotal Sub Queries:", len(sub_queries))