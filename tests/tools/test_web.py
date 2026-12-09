import socket

import pytest

from agro.tools import web
from agro.tools.base import ToolError

REDIRECT = "//duckduckgo.com/l/?uddg=https%3A%2F%2Fdocs.python.org%2F3%2F&amp;rut=x"
SEARCH_PAGE = f"""
<div class="result"><a rel="nofollow" class="result__a" href="{REDIRECT}">Python <b>3</b> docs</a>
<a class="result__snippet" href="x">The official <b>documentation</b>.</a></div>
"""


def test_search_results_are_parsed_with_their_real_address() -> None:
    assert web.parse_search(SEARCH_PAGE) == [
        {"title": "Python 3 docs", "url": "https://docs.python.org/3/", "snippet": "The official documentation."}]


def test_page_text_drops_scripts_and_keeps_paragraphs() -> None:
    page = "<html><head><title>x</title><script>alert(1)</script></head><body><p>Hola</p><p>mundo &amp; más</p></body>"
    assert web.page_text(page) == "Hola\nmundo & más"


@pytest.mark.parametrize("url", ["http://127.0.0.1:8765/", "http://localhost/", "file:///C:/Windows/win.ini",
                                 "http://192.168.1.1/", "http://[::1]/"])
def test_local_and_private_addresses_are_refused(url: str) -> None:
    with pytest.raises(ToolError):
        web.check_public(url)


def test_a_redirect_to_the_local_network_is_refused_before_following_it(monkeypatch) -> None:
    """Un servidor «público» que redirige a 127.0.0.1: el salto se comprueba antes de hacer la petición."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    hits = []

    class Local(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            target = "/secreto" if self.path == "/" else None
            self.send_response(302 if target else 200)
            if target:
                self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}{target}")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Local)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    real = web._public_addresses
    port = server.server_port

    def pretend_first_hop_is_public(host, port_):
        if host == "publico.example":
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]
        return real(host, port_)
    monkeypatch.setattr(web, "_public_addresses", pretend_first_hop_is_public)
    try:
        with pytest.raises(ToolError, match="privada o local"):
            web._get(f"http://publico.example:{port}/")
        assert hits == ["/"]          # /secreto nunca se pidió
    finally:
        server.shutdown()


def test_multicast_and_reserved_addresses_are_refused(monkeypatch) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("224.0.0.1", 80))])
    with pytest.raises(ToolError):
        web.check_public("http://multidifusion.example/")


def test_fetching_pages_needs_permission_outside_automatic_mode() -> None:
    from agro.policy.modes import Risk

    assert next(tool for tool in web.TOOLS if tool.name == "web_fetch").risk is Risk.EXTERNAL


@pytest.mark.parametrize("address", ["::ffff:127.0.0.1", "64:ff9b::a00:1", "2002:c0a8:101::1", "fe80::1", "::1",
                                     "10.0.0.5", "169.254.169.254", "0.0.0.0"])
def test_wrapped_and_special_addresses_are_not_public(address: str) -> None:
    import ipaddress

    from agro.tools.web import _is_public
    assert not _is_public(ipaddress.ip_address(address))


def test_search_queries_are_short_and_need_permission() -> None:
    from agro.policy.modes import Risk
    from agro.tools.base import ToolError
    from agro.tools.web import TOOLS, web_search
    assert next(tool for tool in TOOLS if tool.name == "web_search").risk is Risk.EXTERNAL
    with pytest.raises(ToolError, match="resúmela"):
        web_search(None, {"consulta": "x " * 300})
