"""When the main model is overloaded (503) or out of quota (429), the next model answers."""
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel

from core import llm


class Out(BaseModel):
    x: int


class Down:
    """Stands in for a model that is overloaded / out of quota."""
    def with_structured_output(self, schema, **kw):
        return RunnableLambda(self._fail)

    def _fail(self, _):
        raise RuntimeError("429 RESOURCE_EXHAUSTED")

    def invoke(self, *_a, **_k):
        self._fail(None)


class Up:
    def with_structured_output(self, schema, **kw):
        return RunnableLambda(lambda _: schema(x=7))

    def invoke(self, *_a, **_k):
        return AIMessage(content="ok")


def test_structured_output_falls_back_to_next_model():
    chain = llm.ResilientLLM([Down(), Up()]).with_structured_output(Out)
    assert chain.invoke("hi") == Out(x=7)


def test_plain_invoke_falls_back():
    assert llm.ResilientLLM([Down(), Up()]).invoke("hi").content == "ok"


def test_single_model_still_works():
    assert llm.ResilientLLM([Up()]).with_structured_output(Out).invoke("hi") == Out(x=7)


def test_model_names_from_env(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "google_genai:a")
    monkeypatch.setenv("LLM_FALLBACK_MODELS", "google_genai:b, google_genai:c")
    assert llm.model_names() == ["google_genai:a", "google_genai:b", "google_genai:c"]


def test_model_names_without_fallbacks(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "openai:gpt-4o-mini")
    monkeypatch.delenv("LLM_FALLBACK_MODELS", raising=False)
    assert llm.model_names() == ["openai:gpt-4o-mini"]


async def test_shopping_agent_gets_fallback_models(monkeypatch):
    import core.shopping_agent as sa
    from core.models import Constraints, ProposedCart, Recipe, RecipeIngredient
    seen = {}

    class FakeAgent:
        async def ainvoke(self, inp, config):
            return {"structured_response": ProposedCart(items=[])}

    def fake_create_agent(model, tools, **kw):
        seen["model"], seen["middleware"] = model, kw.get("middleware", ())
        return FakeAgent()

    monkeypatch.setattr(sa, "create_agent", fake_create_agent)
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    main, b1, b2 = (GenericFakeChatModel(messages=iter([])) for _ in range(3))
    monkeypatch.setattr(sa, "chat_models", lambda temperature=0: [main, b1, b2])
    recipe = Recipe(meal_name="Dal", steps=["x"], ingredients=[RecipeIngredient(name="toor dal", grams=50, display_qty="x")])
    await sa.propose_cart(recipe, Constraints(), client=None, address_id="a", session_id="s")
    assert seen["model"] is main
    [mw] = seen["middleware"]
    assert type(mw).__name__ == "ModelFallbackMiddleware"
