from src.retrieval.query_rewriter import rewrite_query


query = "Where can I get food after a flood?"

rewritten_query = rewrite_query(query)

print("Original Query:", query)
print("Rewritten Query:", rewritten_query)