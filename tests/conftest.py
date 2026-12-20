import os

# Do not load the RAG models when tests start the app.
os.environ.setdefault("RELIEFWEAVE_WARMUP", "0")
