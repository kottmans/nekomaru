"""
Route parameters are decoded exactly once (T-021). The release serves the
application with Waitress, which decodes PATH_INFO; the application used to
decode each parameter a second time.
"""

import http.client
import io
import json
import threading
import urllib.parse
from unittest.mock import Mock

import pytest

from szurubooru import db
from szurubooru.rest import app, middleware, routes

waitress = pytest.importorskip("waitress")


@pytest.fixture
def echo_routes(monkeypatch):
    table = {
        "/echo/(?P<name>.+)": {
            "GET": lambda ctx, params: {"name": params["name"], "url": ctx.url}
        },
        "/pair/(?P<first>[^/]+)/(?P<second>[^/]+)/?": {
            "GET": lambda ctx, params: dict(params)
        },
    }
    monkeypatch.setattr(routes, "routes", table)
    monkeypatch.setattr(middleware, "pre_hooks", [])
    monkeypatch.setattr(middleware, "post_hooks", [])
    monkeypatch.setattr(db, "session", Mock())


@pytest.fixture
def served(echo_routes):
    """The application behind a real Waitress server on loopback."""
    server = waitress.create_server(
        app.application, host="127.0.0.1", port=0, threads=1
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    port = server.effective_port

    def request(target):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            # The target goes on the request line exactly as given.
            conn.putrequest("GET", target, skip_accept_encoding=True)
            conn.putheader("Accept", "application/json")
            conn.endheaders()
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    yield request
    server.close()
    thread.join(timeout=5)


def encode(name):
    """As both clients encode a name: encodeURIComponent."""
    return urllib.parse.quote(name, safe="-_.!~*'()")


@pytest.mark.parametrize(
    "name",
    [
        "sample%20tag",
        "100%",
        "%2Fslash",
        "a/b",
        "a%2Fb/c",
        "plain",
        "spaced name",
        "question?mark",
        "hash#tag",
        "plus+sign",
        "ünïcödé_タグ",
        "back\\slash",
    ],
)
def test_a_name_reaches_the_handler_as_the_client_sent_it(served, name):
    status, body = served("/echo/" + encode(name))
    assert status == 200
    assert body["name"] == name


def test_an_encoded_slash_does_not_split_a_parameter(served):
    status, body = served("/pair/" + encode("a/b") + "/" + encode("c%2Fd"))
    assert status == 200
    assert body == {"first": "a/b", "second": "c%2Fd"}


def test_the_query_string_is_not_part_of_the_route(served):
    status, body = served("/echo/" + encode("x") + "?fields=name")
    assert status == 200
    assert body["name"] == "x"


def test_an_unknown_path_names_the_encoded_path(served):
    status, body = served("/nowhere/" + encode("a b"))
    assert status == 404
    assert (
        body["description"] == "Requested path /nowhere/a%20b was not found."
    )


def _call(env):
    statuses = []
    env = {
        "REQUEST_METHOD": "GET",
        "HTTP_ACCEPT": "application/json",
        "wsgi.input": io.BytesIO(b""),
        **env,
    }
    body = app.application(
        env, lambda status, headers: statuses.append(status)
    )
    return statuses[0], json.loads(b"".join(body))


@pytest.mark.parametrize("name", ["sample%20tag", "a/b", "ünï"])
def test_without_request_uri_the_decoded_path_is_used_once(echo_routes, name):
    # A WSGI server without REQUEST_URI: PATH_INFO, decoded per PEP 3333.
    path_info = ("/echo/" + name).encode("utf-8").decode("latin-1")
    status, body = _call({"PATH_INFO": path_info})
    assert status == "200"
    assert body["name"] == name


def test_an_absolute_form_request_uri_uses_its_path(echo_routes):
    status, body = _call(
        {
            "REQUEST_URI": "http://booru.test/echo/sample%2520tag?x=1",
            "PATH_INFO": "/echo/sample%20tag",
        }
    )
    assert status == "200"
    assert body["name"] == "sample%20tag"


def test_a_script_name_prefix_spelled_with_escapes_is_removed(echo_routes):
    # The server matched the prefix on the decoded path: %61 is "a".
    status, body = _call(
        {
            "REQUEST_URI": "/%61pi/echo/a%2Fb",
            "SCRIPT_NAME": "/api",
            "PATH_INFO": "/echo/a/b",
        }
    )
    assert status == "200"
    assert body["name"] == "a/b"


def test_a_segment_that_only_starts_with_the_prefix_is_kept(echo_routes):
    # "/apiecho/x" is not under "/api"; cutting the characters off would
    # route it to /echo/x.
    status, _body = _call(
        {
            "REQUEST_URI": "/apiecho/x",
            "SCRIPT_NAME": "/api",
            "PATH_INFO": "echo/x",
        }
    )
    assert status.startswith("404")


def test_a_script_name_prefix_is_removed(echo_routes):
    status, body = _call(
        {
            "REQUEST_URI": "/api/echo/a%2Fb",
            "SCRIPT_NAME": "/api",
            "PATH_INFO": "/echo/a/b",
        }
    )
    assert status == "200"
    assert body["name"] == "a/b"
