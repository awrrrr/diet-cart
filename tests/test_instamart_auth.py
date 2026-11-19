from mcp.client.auth import OAuthClientProvider
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

from core.instamart_auth import REDIRECT_URI, FileTokenStorage, get_oauth, parse_callback


async def test_token_storage_roundtrip(tmp_path):
    s = FileTokenStorage(tmp_path / "t.json")
    assert await s.get_tokens() is None
    await s.set_tokens(OAuthToken(access_token="a", token_type="Bearer"))
    await s.set_client_info(OAuthClientInformationFull(client_id="c", redirect_uris=[REDIRECT_URI]))
    s2 = FileTokenStorage(tmp_path / "t.json")
    assert (await s2.get_tokens()).access_token == "a"
    assert (await s2.get_client_info()).client_id == "c"


def test_parse_callback():
    assert parse_callback("/callback?code=abc&state=xyz") == ("abc", "xyz")
    assert parse_callback("/callback?error=access_denied") == (None, None)


def test_get_oauth_builds_provider(tmp_path):
    auth = get_oauth("https://mcp.swiggy.com/im", token_path=tmp_path / "t.json")
    assert isinstance(auth, OAuthClientProvider)
