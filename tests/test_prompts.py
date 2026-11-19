from core import prompts


def test_load_prompt_text(tmp_path, monkeypatch):
    (tmp_path / "hello.md").write_text("Hi {name}")
    monkeypatch.setattr(prompts, "PROMPTS_DIR", tmp_path)
    assert prompts.load_prompt_text("hello.md") == "Hi {name}"
