"""A stand-in store that accepts connections but never answers must not hang the app."""
import socket
import threading
import time

import pytest

from core.instamart import InstamartClient, InstamartError, is_healthy


@pytest.fixture
def silent_server():
    """Listens and accepts, but never replies (like the wedged Nov 24 process)."""
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen()
    conns = []
    stop = threading.Event()

    def accept():
        srv.settimeout(0.2)
        while not stop.is_set():
            try:
                conns.append(srv.accept()[0])
            except OSError:
                pass
    threading.Thread(target=accept, daemon=True).start()
    yield f"http://127.0.0.1:{srv.getsockname()[1]}/mcp"
    stop.set()
    for c in conns:
        c.close()
    srv.close()


async def test_call_to_silent_store_times_out(silent_server):
    t = time.time()
    with pytest.raises(InstamartError):
        await InstamartClient(url=silent_server, timeout_s=2).get_cart("addr_home")
    assert time.time() - t < 15


async def test_is_healthy_false_for_silent_store(silent_server):
    assert await is_healthy(silent_server, timeout_s=2) is False


async def test_is_healthy_true_for_real_standin(standin_url):
    assert await is_healthy(standin_url, timeout_s=10) is True


def test_app_replaces_a_stuck_store(silent_server, monkeypatch, tmp_path):
    import subprocess
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
    import state
    from core.instamart import run_sync
    monkeypatch.setenv("INSTAMART_MODE", "standin")
    monkeypatch.setenv("STANDIN_URL", silent_server)
    monkeypatch.setenv("STANDIN_CART_PATH", str(tmp_path / "cart.json"))
    started = []
    real_popen = subprocess.Popen
    monkeypatch.setattr(state.subprocess, "Popen", lambda *a, **k: started.append(real_popen(*a, **k)) or started[-1])
    try:
        url = state.ensure_standin()
        assert url != silent_server
        assert run_sync(is_healthy(url, timeout_s=10)) is True
        assert state.os.environ["STANDIN_URL"] == url   # the rest of the app now talks to the fresh store
    finally:
        for p in started:
            p.terminate()
