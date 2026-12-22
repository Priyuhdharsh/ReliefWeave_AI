from src.models.llm import get_llm

llm = get_llm()

print("LLM initialized successfully!")
print(llm.invoke("Say hello in one sentence.").content)