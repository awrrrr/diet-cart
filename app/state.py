"""Shared Streamlit session helpers."""
import os
import socket
import subprocess
import sys
import time
import uuid
from urllib.parse import urlparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from core import store  # noqa: E402
from core.models import Profile  # noqa: E402

DISCLAIMER = "This is not medical advice. Follow your doctor or dietitian; prescription rules always win."
FAISS_DIR = ROOT / "data" / "nutrition" / "faiss"


def friendly_error(e: Exception) -> str:
    """Plain-language message for model/API failures, keeping the original detail."""
    text = str(e)
    if "503" in text or "UNAVAILABLE" in text or "overloaded" in text.lower():
        hint = "The AI model is overloaded right now (Google's side, not this app). Wait a minute and press the button again."
    elif "429" in text or "RESOURCE_EXHAUSTED" in text or "quota" in text.lower():
        hint = "The free-tier limit for this minute was reached. Wait about a minute and press the button again."
    elif "timed out" in text.lower() or "timeout" in text.lower():
        hint = "The AI model took too long to answer. Press the button again."
    else:
        hint = "Something went wrong talking to the AI model."
    return f"{hint}  \nDetails: {text[:300]}"


def is_new_upload(file_id: str, session) -> bool:
    """True only the first time a given uploaded file is seen, so extraction runs once per upload."""
    if session.get("extracted_upload_id") == file_id:
        return False
    session["extracted_upload_id"] = file_id
    return True


def session_id() -> str:
    if "session_id" not in st.session_state:
        st.session_state.session_id = uuid.uuid4().hex[:12]
    return st.session_state.session_id


def profile_name() -> str:
    return st.session_state.get("profile_name", "demo")


def current_profile() -> Profile | None:
    try:
        return store.load_profile(profile_name())
    except FileNotFoundError:
        return None


@st.cache_resource(show_spinner="Loading nutrition database…")
def get_index():
    from core.llm import get_embeddings
    from core.nutrition import NutritionIndex
    if not FAISS_DIR.exists():
        raise FileNotFoundError("Nutrition index missing. Run: python scripts/build_nutrition_index.py")
    return NutritionIndex.load(FAISS_DIR, get_embeddings())


@st.cache_resource
def get_catalogue():
    from core.prices import load_catalogue
    return load_catalogue()


def mode_label() -> str:
    return "Real Instamart" if os.getenv("INSTAMART_MODE", "standin") == "real" else "Stand-in store (demo)"


def reset_profile_edits() -> None:
    for key in ("creating_profile", "pending_constraints", "pending_report", "rules_editor", "slots"):
        st.session_state.pop(key, None)


def sidebar() -> None:
    with st.sidebar:
        names = store.list_profiles() or ["demo"]
        current = profile_name() if profile_name() in names else names[0]
        picked = st.selectbox("Profile", names, index=names.index(current))
        if picked != current:   # switched: drop anything half-edited for the previous profile
            reset_profile_edits()
        st.session_state.profile_name = picked
        st.caption(f"Cart: **{mode_label()}**")
        st.caption(f"Session `{session_id()}`")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def ensure_standin() -> str | None:
    """In stand-in mode, make sure a stand-in store is running AND answering. A store that listens but
    doesn't answer (e.g. a process left over from days ago) is bypassed: a fresh one starts on a free port
    and STANDIN_URL is pointed at it for the rest of this app process. Returns the URL in use."""
    from core.instamart import is_healthy, run_sync
    if os.getenv("INSTAMART_MODE", "standin") == "real":
        return None
    url = os.getenv("STANDIN_URL", "http://127.0.0.1:8765/mcp")
    if run_sync(is_healthy(url, timeout_s=3)):
        return url
    port = urlparse(url).port
    with socket.socket() as s:
        port_taken = s.connect_ex(("127.0.0.1", port)) == 0
    if port_taken:  # something is there but not answering: leave it, use a new port
        port = _free_port()
        url = f"http://127.0.0.1:{port}/mcp"
    subprocess.Popen([sys.executable, "-m", "standin_instamart.server"], cwd=ROOT,
                     env={**os.environ, "STANDIN_PORT": str(port)},
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        if run_sync(is_healthy(url, timeout_s=2)):
            break
        time.sleep(0.2)
    os.environ["STANDIN_URL"] = url
    return url


def instamart_client():
    from core.instamart import InstamartClient
    ensure_standin()
    return InstamartClient.from_env()
