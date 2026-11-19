from core import llm


def test_run_config_without_langfuse_keys(monkeypatch):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    cfg = llm.run_config("x")
    assert cfg["callbacks"] == []
    assert cfg["run_name"] == "x"


def test_run_config_session_metadata(monkeypatch):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    assert llm.run_config("x", session_id="s1")["metadata"] == {"langfuse_session_id": "s1"}
