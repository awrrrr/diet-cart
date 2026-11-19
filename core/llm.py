"""Provider-agnostic model access + LangFuse tracing config."""
import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain.embeddings import init_embeddings

load_dotenv()


def get_llm(temperature: float = 0.2):
    return init_chat_model(os.getenv("LLM_MODEL", "openai:gpt-4o-mini"), temperature=temperature)


def get_embeddings():
    return init_embeddings(os.getenv("EMBED_MODEL", "openai:text-embedding-3-small"))


def run_config(run_name: str, session_id: str | None = None) -> dict:
    """Config for .invoke()/.batch(): run name, LangFuse callback (if keys set), session grouping."""
    callbacks = []
    if os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"):
        from langfuse.langchain import CallbackHandler
        callbacks.append(CallbackHandler())
    metadata = {"langfuse_session_id": session_id} if session_id else {}
    return {"run_name": run_name, "callbacks": callbacks, "metadata": metadata}
