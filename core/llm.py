"""Provider-agnostic model access + LangFuse tracing config.

Free tiers fail in two common ways: the model is overloaded (503) or the quota is used up (429).
LLM_FALLBACK_MODELS lists models to try next, so a demo keeps working when the main model can't answer."""
import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain.embeddings import init_embeddings

load_dotenv()

CALL_TIMEOUT_S = 90   # no single model call may hang the app longer than this
RETRIES_PER_MODEL = 1  # then move on to the next model instead of retrying for minutes


def model_names() -> list[str]:
    main = os.getenv("LLM_MODEL", "openai:gpt-4o-mini")
    extra = [m.strip() for m in os.getenv("LLM_FALLBACK_MODELS", "").split(",") if m.strip()]
    return [main] + extra


def chat_models(temperature: float = 0.2) -> list:
    return [init_chat_model(m, temperature=temperature, timeout=CALL_TIMEOUT_S, max_retries=RETRIES_PER_MODEL)
            for m in model_names()]


class ResilientLLM:
    """Looks like a chat model to the chains: tries each model in order until one answers."""

    def __init__(self, models: list):
        self.models = models

    def _chain(self, runnables: list):
        return runnables[0].with_fallbacks(runnables[1:]) if len(runnables) > 1 else runnables[0]

    def with_structured_output(self, schema, **kw):
        return self._chain([m.with_structured_output(schema, **kw) for m in self.models])

    def invoke(self, *args, **kwargs):
        if len(self.models) == 1:
            return self.models[0].invoke(*args, **kwargs)
        last = None
        for m in self.models:
            try:
                return m.invoke(*args, **kwargs)
            except Exception as e:  # overloaded / quota / timeout: try the next model
                last = e
        raise last


def get_llm(temperature: float = 0.2) -> ResilientLLM:
    return ResilientLLM(chat_models(temperature))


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
