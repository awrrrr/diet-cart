"""Test double for an LLM used via .with_structured_output(schema): returns queued objects in order."""
from langchain_core.runnables import RunnableLambda


class FakeStructuredLLM:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = []          # prompt values the chain sent

    def with_structured_output(self, schema, **kw):
        def _respond(prompt_value):
            self.calls.append(prompt_value)
            out = self.outputs.pop(0)
            return out(prompt_value) if callable(out) else out
        return RunnableLambda(_respond)
