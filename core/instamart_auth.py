"""OAuth 2.1 + PKCE login for the real Swiggy Instamart MCP server (dynamic client registration).
Requires Builders Club access with http://localhost:8766/callback allowlisted. Tokens are stored locally
in data/.instamart_tokens.json (gitignored)."""
import asyncio
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from mcp.client.auth import OAuthClientProvider, TokenStorage
from mcp.shared.auth import OAuthClientInformationFull, OAuthClientMetadata, OAuthToken

CALLBACK_PORT = 8766
REDIRECT_URI = f"http://localhost:{CALLBACK_PORT}/callback"
TOKEN_PATH = Path(__file__).resolve().parent.parent / "data" / ".instamart_tokens.json"


class FileTokenStorage(TokenStorage):
    def __init__(self, path: Path = TOKEN_PATH):
        self.path = Path(path)

    def _read(self) -> dict:
        return json.loads(self.path.read_text()) if self.path.exists() else {}

    def _write(self, key: str, value: dict) -> None:
        data = self._read()
        data[key] = value
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data))

    async def get_tokens(self) -> OAuthToken | None:
        t = self._read().get("tokens")
        return OAuthToken(**t) if t else None

    async def set_tokens(self, tokens: OAuthToken) -> None:
        self._write("tokens", tokens.model_dump(mode="json", exclude_none=True))

    async def get_client_info(self) -> OAuthClientInformationFull | None:
        c = self._read().get("client")
        return OAuthClientInformationFull(**c) if c else None

    async def set_client_info(self, client_info: OAuthClientInformationFull) -> None:
        self._write("client", client_info.model_dump(mode="json", exclude_none=True))


def parse_callback(path: str) -> tuple[str | None, str | None]:
    q = parse_qs(urlparse(path).query)
    return (q.get("code", [None])[0], q.get("state", [None])[0])


async def _open_browser(url: str) -> None:
    webbrowser.open(url)


async def _wait_for_callback() -> tuple[str, str | None]:
    """One-shot local HTTP server that captures ?code=&state= from the OAuth redirect."""
    result: dict = {}
    done = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            result["code"], result["state"] = parse_callback(self.path)
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h3>Signed in to Instamart. You can close this tab and return to the app.</h3>")
            done.set()

        def log_message(self, *args):
            pass

    server = HTTPServer(("localhost", CALLBACK_PORT), Handler)
    threading.Thread(target=server.handle_request, daemon=True).start()
    await asyncio.to_thread(done.wait, 300)
    server.server_close()
    if not result.get("code"):
        raise RuntimeError("Instamart sign-in was cancelled or failed")
    return result["code"], result.get("state")


def get_oauth(server_url: str, token_path: Path = TOKEN_PATH) -> OAuthClientProvider:
    metadata = OAuthClientMetadata(client_name="Diet Cart (coursework)", redirect_uris=[REDIRECT_URI],
                                   grant_types=["authorization_code", "refresh_token"], response_types=["code"],
                                   token_endpoint_auth_method="none")
    return OAuthClientProvider(server_url=server_url, client_metadata=metadata, storage=FileTokenStorage(token_path),
                               redirect_handler=_open_browser, callback_handler=_wait_for_callback)
