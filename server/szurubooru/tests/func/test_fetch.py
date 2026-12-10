"""The guarded fetch (T-008, SEC-001)."""

import ipaddress
import socket
import threading
import time

import pytest

from szurubooru.func import fetch
from szurubooru.tests.fake_web import PUBLIC_ADDRESS, Route

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
SECRET = "synthetic-secret-marker"


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector({"user_agent": None, "max_dl_filesize": 1000})


# --- Address and URL rules -------------------------------------------------


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.1.2.3",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "100.64.0.1",
        "0.0.0.0",
        "224.0.0.1",
        "240.0.0.1",
        "255.255.255.255",
        "192.0.2.1",
        "::1",
        "::",
        "fe80::1",
        "fe80::1%2",
        "fc00::1",
        "fd12:3456::1",
        "ff02::1",
        "::ffff:127.0.0.1",
        "::ffff:10.0.0.1",
        "64:ff9b::7f00:1",
        "64:ff9b::a00:1",
        "64:ff9b:1::1",
        "2002:7f00:1::1",
        "2002:a00:1::1",
        "2001::1",
        "2001:db8::1",
        # Site-local, deprecated but still routable inside some networks.
        "fec0::1",
        "feff:ffff::1",
    ],
)
def test_refused_addresses(address):
    assert not fetch.is_public_address(ipaddress.ip_address(address))


@pytest.mark.parametrize(
    "address",
    [
        "93.184.215.14",
        "1.1.1.1",
        "2606:4700:4700::1111",
        "::ffff:93.184.215.14",
        "64:ff9b::5db8:d70e",
        "2002:5db8:d70e::1",
    ],
)
def test_public_addresses(address):
    assert fetch.is_public_address(ipaddress.ip_address(address))


def test_configured_networks_are_refused(config_injector):
    config_injector({"url_import": {"refused_networks": ["93.184.215.0/24"]}})
    assert not fetch.is_public_address(PUBLIC_ADDRESS)
    assert fetch.is_public_address(ipaddress.ip_address("1.1.1.1"))


@pytest.mark.parametrize(
    "network,address",
    [
        ("64:ff9b::/96", "64:ff9b::5db8:d70e"),
        ("2002:5db8:d70e::/48", "2002:5db8:d70e::1"),
        ("::ffff:0:0/96", "::ffff:93.184.215.14"),
        ("64:ff9b::5db8:d70e/128", "64:ff9b::5db8:d70e"),
    ],
)
def test_configured_networks_apply_to_the_ipv6_address_itself(
    config_injector, network, address
):
    # The IPv4 address each embeds (93.184.215.14) is public; the exclusion
    # names the IPv6 address the connector would dial.
    config_injector({"url_import": {"refused_networks": [network]}})
    assert not fetch.is_public_address(ipaddress.ip_address(address))
    assert fetch.is_public_address(PUBLIC_ADDRESS)


def test_configured_ipv4_networks_apply_to_embedded_addresses(
    config_injector,
):
    config_injector({"url_import": {"refused_networks": ["93.184.215.0/24"]}})
    assert not fetch.is_public_address(
        ipaddress.ip_address("64:ff9b::5db8:d70e")
    )


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://media.test/a.png",
        "gopher://media.test/",
        "http://user:pass@media.test/a.png",
        "http://user@media.test/a.png",
        "http:///a.png",
        "http://media.test:99999/a.png",
        "http://media.test/a b.png",
        "",
    ],
)
def test_refused_urls(url):
    with pytest.raises(fetch.DownloadRefusedError):
        fetch.parse_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/a.png",
        "http://[::1]/a.png",
        "http://169.254.169.254/",
    ],
)
def test_refused_literal_destinations(url):
    with pytest.raises(fetch.DownloadRefusedError):
        fetch.fetch(url)


def test_a_host_with_any_refused_address_is_refused(fake_web):
    fake_web.names["media.test"] = [
        PUBLIC_ADDRESS,
        ipaddress.ip_address("10.0.0.5"),
    ]
    fake_web.routes["/a.png"] = Route(body=PNG)

    with pytest.raises(fetch.DownloadRefusedError):
        fetch.fetch(fake_web.url("/a.png"))
    assert fake_web.connections == []


# --- Behavior --------------------------------------------------------------


def test_fetch_returns_the_body_and_sends_origin_referer(fake_web):
    fake_web.routes["/a.png?x=1"] = Route(body=PNG)

    result = fetch.fetch(fake_web.url("/a.png?x=1"))

    assert result.content == PNG
    headers = fake_web.requests[0]["headers"]
    assert headers["Referer"] == "http://media.test:%d/" % fake_web.http_port
    assert headers["User-Agent"] == fetch.DEFAULT_USER_AGENT


def test_connection_goes_to_the_checked_address(fake_web, monkeypatch):
    answers = [[PUBLIC_ADDRESS], [ipaddress.ip_address("10.0.0.5")]]
    calls = []

    def changing_resolver(host, port):
        calls.append(host)
        return answers[len(calls) - 1]

    monkeypatch.setattr(fetch, "resolver", changing_resolver)
    fake_web.routes["/a.png"] = Route(body=PNG)

    assert fetch.fetch(fake_web.url("/a.png")).content == PNG
    assert calls == ["media.test"]
    assert fake_web.connections == [(str(PUBLIC_ADDRESS), fake_web.http_port)]


@pytest.mark.parametrize(
    "url,host_header",
    [
        ("https://media.test/a", b"Host: media.test"),
        ("http://media.test/a", b"Host: media.test"),
        ("https://media.test:8443/a", b"Host: media.test:8443"),
        ("http://media.test:8080/a", b"Host: media.test:8080"),
    ],
)
def test_the_host_header_names_only_a_non_default_port(url, host_header):
    ours, theirs = socket.socketpair()
    connection = fetch._PinnedConnection(
        fetch.parse_url(url), ours, time.monotonic() + 5
    )
    connection.request("GET", "/a")
    request = theirs.recv(4096)
    ours.close()
    theirs.close()
    assert host_header + b"\r\n" in request


def test_tls_verifies_the_original_host_name(fake_web):
    fake_web.routes["/a.png"] = Route(body=PNG)

    assert fetch.fetch(fake_web.tls_url("/a.png")).content == PNG

    wrong = "https://media.test:%d/a.png" % fake_web.wrong_tls_port
    with pytest.raises(fetch.DownloadError) as ex:
        fetch.fetch(wrong)
    assert "secure connection" in str(ex.value)


def test_redirects_are_followed_and_recorded(fake_web):
    fake_web.routes["/r1"] = Route(302, {"Location": "/r2"})
    fake_web.routes["/r2"] = Route(
        301, {"Location": fake_web.url("/a.png", host="cdn.test")}
    )
    fake_web.routes["/a.png"] = Route(body=PNG)

    result = fetch.fetch(fake_web.url("/r1"))

    assert result.content == PNG
    assert result.chain == [
        fake_web.url("/r1"),
        fake_web.url("/r2"),
        fake_web.url("/a.png", host="cdn.test"),
    ]


@pytest.mark.parametrize(
    "location",
    [
        "http://127.0.0.1/a.png",
        "http://[::ffff:10.0.0.1]/a.png",
        "file:///etc/passwd",
        "http://user:pass@media.test/a.png",
    ],
)
def test_a_redirect_to_a_refused_destination_is_refused(fake_web, location):
    fake_web.routes["/r"] = Route(302, {"Location": location})

    with pytest.raises(fetch.DownloadRefusedError):
        fetch.fetch(fake_web.url("/r"))


def test_a_sixth_redirect_is_refused(fake_web):
    for hop in range(7):
        fake_web.routes["/r%d" % hop] = Route(
            302, {"Location": "/r%d" % (hop + 1)}
        )
    fake_web.routes["/r5"] = Route(body=PNG)

    assert fetch.fetch(fake_web.url("/r0")).content == PNG
    fake_web.routes["/r5"] = Route(302, {"Location": "/r6"})
    with pytest.raises(fetch.DownloadRefusedError):
        fetch.fetch(fake_web.url("/r0"))


def test_api_requests_follow_no_redirects(fake_web):
    fake_web.routes["/api"] = Route(302, {"Location": "/elsewhere"})

    with pytest.raises(fetch.DownloadError) as ex:
        fetch.fetch(fake_web.url("/api"), follow_redirects=False)
    assert "redirect" in str(ex.value)


def test_proxy_settings_in_the_environment_are_ignored(fake_web, monkeypatch):
    for name in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")
    fake_web.routes["/a.png"] = Route(body=PNG)

    assert fetch.fetch(fake_web.url("/a.png")).content == PNG


# --- Size and time ---------------------------------------------------------


def test_a_declared_length_over_the_limit_is_refused(fake_web):
    fake_web.routes["/big"] = Route(body=b"x" * 1001)

    with pytest.raises(fetch.DownloadTooLargeError) as ex:
        fetch.fetch(fake_web.url("/big"))
    assert str(ex.value) == "Download target exceeds maximum. (1000)"


def test_a_streamed_body_over_the_limit_is_refused(fake_web):
    fake_web.routes["/big"] = Route(body=b"x" * 400, chunk_delay=0, chunks=3)

    with pytest.raises(fetch.DownloadTooLargeError):
        fetch.fetch(fake_web.url("/big"))


def test_a_body_exactly_at_the_limit_is_accepted(fake_web):
    fake_web.routes["/file"] = Route(body=b"x" * 1000)

    assert len(fetch.fetch(fake_web.url("/file")).content) == 1000


def test_a_slow_lookup_ends_at_the_deadline(fake_web, monkeypatch):
    release = threading.Event()

    def hanging_resolver(host, port):
        release.wait(10)
        return [PUBLIC_ADDRESS]

    monkeypatch.setattr(fetch, "resolver", hanging_resolver)
    started = time.monotonic()
    try:
        with pytest.raises(fetch.DownloadTimeoutError):
            fetch.fetch(fake_web.url("/a.png"), deadline_seconds=0.5)
    finally:
        release.set()
    assert time.monotonic() - started < 2


def test_a_full_lookup_pool_fails_as_busy(fake_web, monkeypatch):
    release = threading.Event()

    def hanging_resolver(host, port):
        release.wait(10)
        return [PUBLIC_ADDRESS]

    monkeypatch.setattr(fetch, "resolver", hanging_resolver)
    workers = [
        threading.Thread(
            target=lambda: pytest.raises(
                fetch.DownloadError,
                fetch.fetch,
                fake_web.url("/a.png"),
                deadline_seconds=3,
            )
        )
        for _ in range(fetch.DNS_POOL_SIZE)
    ]
    try:
        for worker in workers:
            worker.start()
        time.sleep(0.3)
        with pytest.raises(fetch.DownloadBusyError):
            fetch.fetch(fake_web.url("/a.png"))
    finally:
        release.set()
        for worker in workers:
            worker.join(5)


def test_a_slow_connection_ends_in_a_timeout(fake_web, monkeypatch):
    def slow_connector(address, port, timeout):
        raise socket.timeout("timed out")

    monkeypatch.setattr(fetch, "connector", slow_connector)

    with pytest.raises(fetch.DownloadTimeoutError):
        fetch.fetch(fake_web.url("/a.png"))


def test_a_server_that_never_answers_ends_in_a_timeout(fake_web, monkeypatch):
    monkeypatch.setattr(fetch, "READ_GAP", 0.3)
    fake_web.routes["/slow"] = Route(body=PNG, delay_before_headers=2)

    started = time.monotonic()
    with pytest.raises(fetch.DownloadTimeoutError):
        fetch.fetch(fake_web.url("/slow"))
    assert time.monotonic() - started < 1.5


def test_a_trickling_response_head_ends_at_the_total_deadline(fake_web):
    # Each header line arrives well within the read gap; only the total
    # deadline can end this.
    fake_web.routes["/head"] = Route(header_delay=0.2, chunks=60)

    started = time.monotonic()
    with pytest.raises(fetch.DownloadTimeoutError):
        fetch.fetch(fake_web.url("/head"), deadline_seconds=1)
    assert time.monotonic() - started < 2


def test_a_trickling_body_ends_at_the_total_deadline(fake_web):
    fake_web.routes["/trickle"] = Route(body=b"x", chunk_delay=0.2, chunks=50)

    started = time.monotonic()
    with pytest.raises(fetch.DownloadTimeoutError):
        fetch.fetch(fake_web.url("/trickle"), deadline_seconds=1)
    assert time.monotonic() - started < 2


# --- Credentials and diagnostics ------------------------------------------


def test_credentials_go_only_to_their_https_origin(fake_web):
    fake_web.routes["/api"] = Route(body=b"{}")
    origin = "https://media.test:%d" % fake_web.tls_port
    credentials = {"Authorization": "Basic " + SECRET}

    fetch.fetch(
        fake_web.tls_url("/api"),
        credential_headers=credentials,
        credential_origin=origin,
    )
    fetch.fetch(
        fake_web.url("/api"),
        credential_headers=credentials,
        credential_origin=origin,
    )
    fetch.fetch(
        "https://other.test:%d/api" % fake_web.wrong_tls_port,
        credential_headers=credentials,
        credential_origin=origin,
    )

    assert fake_web.requests[0]["headers"].get("Authorization") == (
        "Basic " + SECRET
    )
    assert "Authorization" not in fake_web.requests[1]["headers"]
    assert "Authorization" not in fake_web.requests[2]["headers"]


@pytest.mark.parametrize(
    "route",
    [
        Route(404, body=b"no"),
        Route(404, body=b"no", reason="Not Found " + SECRET),
        Route(body=b"x" * 2000),
        Route(302, {"Location": "http://127.0.0.1/"}),
    ],
)
def test_errors_name_no_url(fake_web, route):
    path = "/%s/file.png?token=%s" % (SECRET, SECRET)
    fake_web.routes[path] = route

    with pytest.raises(fetch.DownloadError) as ex:
        fetch.fetch(fake_web.url(path))
    assert SECRET not in str(ex.value)
    assert not ex.value.extra_fields


def test_an_http_error_reports_only_the_numeric_status(fake_web):
    fake_web.routes["/gone"] = Route(410, reason="Gone %s" % SECRET)

    with pytest.raises(fetch.DownloadHTTPError) as ex:
        fetch.fetch(fake_web.url("/gone"))
    assert str(ex.value) == "Download target returned HTTP 410."
    assert ex.value.status == 410
