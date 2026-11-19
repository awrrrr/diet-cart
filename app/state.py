"""Shared Streamlit session helpers."""
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from core import store  # noqa: E402
from core.models import Profile  # noqa: E402

DISCLAIMER = "This is not medical advice. Follow your doctor or dietitian; prescription rules always win."
FAISS_DIR = ROOT / "data" / "nutrition" / "faiss"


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


def sidebar() -> None:
    with st.sidebar:
        names = store.list_profiles() or ["demo"]
        current = profile_name() if profile_name() in names else names[0]
        st.session_state.profile_name = st.selectbox("Profile", names, index=names.index(current))
        st.caption(f"Cart: **{mode_label()}**")
        st.caption(f"Session `{session_id()}`")
