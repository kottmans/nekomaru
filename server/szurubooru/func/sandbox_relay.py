"""Runs inside the downloader sandbox (SEC-001). Standard library only.

``run -- <command>``: listen on loopback and relay each connection to the
downloader proxy's Unix socket, run the command, and exit with its status.

``probe <json>``: check the sandbox from inside, print the results as JSON,
then wait for standard input to close, so the server can confirm this
process's namespaces from outside while it is still running.

Either way it first writes a start marker to standard error, by which the
server tells a sandbox that did not start from a command that failed.
"""

import json
import os
import socket
import subprocess
import sys
import threading

PROXY_SOCKET = "/run/nk/proxy.sock"
RELAY_PORT = 3128
STARTED_MARKER = "nk-sandbox-started"


def _pipe(source: socket.socket, sink: socket.socket) -> None:
    try:
        while True:
            data = source.recv(65536)
            if not data:
                break
            sink.sendall(data)
    except OSError:
        pass
    finally:
        for sock in (source, sink):
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def _serve(listener: socket.socket) -> None:
    while True:
        try:
            client, _ = listener.accept()
        except OSError:
            return
        upstream = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            upstream.connect(PROXY_SOCKET)
        except OSError:
            client.close()
            upstream.close()
            continue
        for source, sink in ((client, upstream), (upstream, client)):
            threading.Thread(
                target=_pipe, args=(source, sink), daemon=True
            ).start()


def run(command: list) -> int:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", RELAY_PORT))
    listener.listen(16)
    threading.Thread(target=_serve, args=(listener,), daemon=True).start()
    return subprocess.run(command, stdin=subprocess.DEVNULL).returncode


def _connects(family: int, address) -> bool:
    sock = socket.socket(family, socket.SOCK_STREAM)
    sock.settimeout(2)
    try:
        sock.connect(address)
        return True
    except OSError:
        return False
    finally:
        sock.close()


def probe(spec: dict) -> dict:
    fds_open = []
    for fd in spec["canary_fds"]:
        try:
            os.fstat(fd)
            fds_open.append(fd)
        except OSError:
            pass
    return {
        "interfaces": sorted(name for _, name in socket.if_nameindex()),
        "direct_ipv4": _connects(socket.AF_INET, ("1.1.1.1", 443)),
        "direct_ipv6": _connects(
            socket.AF_INET6, ("2606:4700:4700::1111", 443)
        ),
        "visible_paths": [
            p for p in spec["canary_paths"] if os.path.lexists(p)
        ],
        "canary_socket": _connects(socket.AF_UNIX, spec["canary_socket"]),
        "canary_env": spec["canary_env"] in os.environ,
        "open_fds": fds_open,
        "proxy_socket": _connects(socket.AF_UNIX, PROXY_SOCKET),
    }


def main(argv: list) -> int:
    sys.stderr.write(STARTED_MARKER + "\n")
    sys.stderr.flush()
    if len(argv) >= 2 and argv[0] == "run" and argv[1] == "--":
        return run(argv[2:])
    if len(argv) == 2 and argv[0] == "probe":
        sys.stdout.write(json.dumps(probe(json.loads(argv[1]))) + "\n")
        sys.stdout.flush()
        sys.stdin.read()
        return 0
    sys.stderr.write(
        "usage: sandbox_relay.py run -- <command> | probe <json>\n"
    )
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
