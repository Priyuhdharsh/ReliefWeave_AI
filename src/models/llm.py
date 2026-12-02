from langchain_openai import ChatOpenAI

from src.core.config import load_config
from src.utils.env_utils import get_env_variable


def get_llm():

    config = load_config()

    provider = config.llm.provider

    if provider == "openai":

        api_key = get_env_variable("OPENAI_API_KEY")

        llm = ChatOpenAI(
            model=config.llm.openai.model,
            api_key=api_key,
            temperature=0
        )

    else:
        raise ValueError(f"Unsupported LLM provider: {provider}")

    return llm