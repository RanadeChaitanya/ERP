"""The Confirm button. A tiny web page on this computer only, opened in the person's browser by the server.

It also serves the "what changed" preview: one page that steps through the Dolibarr page of each changed record.

The model can never confirm: there is no confirm tool, and the page's address (a long random token) is handed to the
browser, never written into anything the model reads. This works with every MCP client, so we do not depend on a client
showing its own question to a human."""

from __future__ import annotations

import html
import logging
import secrets
import threading
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

log = logging.getLogger("mcp.approval")

PAGE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dolibarr assistant</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f4f5f7;color:#1c1c1c}}header{{background:#263c5c;color:#fff;padding:14px 20px}}
main{{max-width:640px;margin:24px auto;background:#fff;padding:20px;border-radius:8px}}pre{{white-space:pre-wrap;font:inherit}}
button{{font:inherit;padding:10px 24px;border:0;border-radius:6px;margin-right:8px;cursor:pointer}}
.yes{{background:#263c5c;color:#fff}}input{{font:inherit;padding:8px;margin:0 0 12px}}</style>
<header>Dolibarr assistant</header><main>{body}</main>"""


# Next opens the following change in one Dolibarr tab, so the person is walked through them. Without scripts the
# links still work. {nonce} lets exactly this script run.
TOUR = """<p>{count} change(s). Press <b>Next change</b> to see each one in Dolibarr.</p><ol id="list">{items}</ol>
<button id="back">Back</button><button class="yes" id="next">Next change</button> <span id="at"></span>
<script nonce="{nonce}">
var links = document.querySelectorAll('#list a'), at = -1;
function go(n) {{
  if (n < 0 || n >= links.length) return;
  if (at >= 0) links[at].parentNode.style.fontWeight = '';
  at = n; links[at].parentNode.style.fontWeight = 'bold';
  window.open(links[at].href, 'dolibarr_preview');
  document.getElementById('at').textContent = (at + 1) + ' of ' + links.length;
}}
document.getElementById('next').onclick = function () {{ go(at + 1); }};
document.getElementById('back').onclick = function () {{ go(at - 1); }};
</script>"""


@dataclass
class Ask:
    text: str
    code: str | None = None  # a sensitive action may ask the person to type this
    answer: str | None = None  # "yes" | "no" | "cancelled"
    typed: str = ""
    done: threading.Event = field(default_factory=threading.Event)


class Approvals:
    def __init__(self, open_browser: Callable[[str], object] = webbrowser.open):
        self._open = open_browser
        self._asks: dict[str, Ask] = {}
        self._tours: dict[str, list[tuple[str, str]]] = {}  # token -> (what changed, page address)
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None

    # ---- the server side

    def ask(self, text: str, seconds: float, code: str | None = None) -> Ask:
        """Show `text` and wait for the click. No answer in time counts as no."""
        token, ask = secrets.token_urlsafe(32), Ask(text, code)
        with self._lock:
            self._asks[token] = ask
        self._browse(f"http://127.0.0.1:{self._port()}/a/{token}")
        ask.done.wait(seconds)
        with self._lock:
            self._asks.pop(token, None)
        return ask

    def show(self, changes: list[tuple[str, str]]) -> None:
        """Open the preview of `changes`, (what was done, Dolibarr page) pairs. Nothing waits for it."""
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._tours[token] = list(changes)
        self._browse(f"http://127.0.0.1:{self._port()}/t/{token}")

    def _browse(self, url: str) -> None:
        try:
            self._open(url)
        except (webbrowser.Error, OSError):  # without a browser nobody can say yes, so a waiting ask simply runs out
            log.warning("could not open the browser")

    def cancel_all(self) -> None:
        with self._lock:
            for ask in self._asks.values():
                ask.answer = ask.answer or "cancelled"
                ask.done.set()

    def _answer(self, token: str, answer: str, typed: str) -> bool:
        with self._lock:
            ask = self._asks.get(token)
            if ask is None or ask.done.is_set():
                return False
            ask.answer, ask.typed = answer, typed
            ask.done.set()
        return True

    # ---- the web side

    def _port(self) -> int:
        with self._lock:
            if self._server is None:
                self._server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(self))
                self._server.daemon_threads = True
                threading.Thread(target=self._server.serve_forever, daemon=True).start()
            return self._server.server_address[1]


def _handler(approvals: Approvals) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:  # the default writes the secret address to stderr, where a client keeps logs
            pass

        def _send(self, status: int, body: str, nonce: str = "") -> None:
            page = PAGE.format(body=body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"
                             + (f"; script-src 'nonce-{nonce}'" if nonce else ""))
            self.end_headers()
            self.wfile.write(page)

        def _token(self) -> str | None:
            # the Host check stops another web site from reaching this page through a name that points at 127.0.0.1
            own = f"127.0.0.1:{self.server.server_address[1]}"
            if self.headers.get("Host") != own or self.headers.get("Origin") not in (None, "null", f"http://{own}"):
                return None
            return self.path.removeprefix("/a/") if self.path.startswith("/a/") else None

        def _tour(self) -> bool:
            own = f"127.0.0.1:{self.server.server_address[1]}"
            changes = approvals._tours.get(self.path.removeprefix("/t/")) if self.path.startswith("/t/") and self.headers.get("Host") == own else None
            if changes is None:
                return False
            nonce = secrets.token_urlsafe(16)
            items = "".join(f'<li>{html.escape(text)}<br><a href="{html.escape(url)}" target="dolibarr_preview">Open in Dolibarr</a></li>' for text, url in changes)
            self._send(200, TOUR.format(count=len(changes), items=items, nonce=nonce), nonce)
            return True

        def do_GET(self) -> None:
            if self._tour():
                return
            ask = approvals._asks.get(self._token() or "")
            if ask is None:
                self._send(404, "<p>There is nothing waiting here. It was already answered, or it expired.</p>")
                return
            code = f'<p>Type the code <b>{html.escape(ask.code)}</b> to confirm:<br><input name="code" autocomplete="off"></p>' if ask.code else ""
            self._send(200, f'<pre>{html.escape(ask.text)}</pre><form method="post">{code}'
                            '<button class="yes" name="answer" value="yes">Confirm</button><button name="answer" value="no">Cancel</button></form>')

        def do_POST(self) -> None:
            token = self._token()
            form = parse_qs(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 2000)).decode(errors="replace"))
            answer = form.get("answer", [""])[0]
            if token and answer in ("yes", "no") and approvals._answer(token, answer, form.get("code", [""])[0].strip()):
                self._send(200, f"<p>{'Confirmed' if answer == 'yes' else 'Cancelled'}. You can close this tab and go back to your assistant.</p>")
            else:
                self._send(404, "<p>That is no longer waiting. Nothing was changed by this click.</p>")

    return Handler
