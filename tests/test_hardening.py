#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the proxy's protocol allowlist and packaged socket permissions."""

import errno
import os
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from meshtastic.protobuf.mesh_pb2 import ToRadio


def listener():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen()
    sock.settimeout(6)
    return sock


def send_request(client, request):
    body = request.SerializeToString()
    client.sendall(struct.pack(">BBH", 0x94, 0xC3, len(body)) + body)


def exercise(daemon, unix):
    with tempfile.TemporaryDirectory(prefix="mz-sec-") as directory, listener() as radio:
        state = Path(directory)
        api_path = str(state / "api.sock")
        for name in ("messages.log", "messages.log.1"):
            path = state / name
            path.touch(mode=0o644)
            path.chmod(0o644)

        with listener() as reservation:
            api_port = reservation.getsockname()[1]
        args = [daemon, "serve", "--radio-port", str(radio.getsockname()[1]), "--port", str(api_port)]
        if unix:
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as probe:
                    probe.bind(str(state / "probe.sock"))
            except OSError as error:
                if error.errno in (errno.EACCES, errno.EPERM, errno.EAFNOSUPPORT):
                    print(f"Unix socket unavailable in this environment: {error}")
                    return 77
                raise
            # Old Wi-Fi preferences must not make the packaged service open TCP.
            (state / "network-access").write_text("1\n")
            args += ["--socket", api_path]
        else:
            args += ["--listen", "127.0.0.1"]

        env = dict(os.environ, MESHZERO_STATE_DIR=directory)
        with subprocess.Popen(args, env=env) as proxy:
            try:
                upstream, _ = radio.accept()
                with upstream, upstream.makefile("rb") as frames:
                    deadline = time.monotonic() + 4
                    with socket.socket(socket.AF_UNIX if unix else socket.AF_INET, socket.SOCK_STREAM) as client:
                        while True:
                            try:
                                client.connect(api_path if unix else ("127.0.0.1", api_port))
                                break
                            except (FileNotFoundError, ConnectionRefusedError):
                                if time.monotonic() >= deadline:
                                    raise
                                time.sleep(0.05)

                        if unix:
                            assert stat.S_IMODE(os.stat(api_path).st_mode) == 0o660
                            with socket.socket() as tcp:
                                assert tcp.connect_ex(("127.0.0.1", api_port)) == errno.ECONNREFUSED
                        for name in ("messages.log", "messages.log.1"):
                            assert stat.S_IMODE((state / name).stat().st_mode) == 0o640

                        file_request = ToRadio()
                        file_request.xmodemPacket.SetInParent()
                        send_request(client, file_request)
                        heartbeat = ToRadio()
                        heartbeat.heartbeat.nonce = 12345
                        send_request(client, heartbeat)

                        while True:
                            first, second, size = struct.unpack(">BBH", frames.read(4))
                            assert (first, second) == (0x94, 0xC3)
                            message = ToRadio.FromString(frames.read(size))
                            assert message.WhichOneof("payload_variant") != "xmodemPacket"
                            if message.heartbeat.nonce == 12345:
                                break
            finally:
                proxy.terminate()
                proxy.wait(timeout=5)
    return 0


def check_readiness(daemon):
    with tempfile.TemporaryDirectory(prefix="mz-ready-") as directory:
        api_path = str(Path(directory) / "api.sock")
        notify_path = str(Path(directory) / "notify.sock")
        try:
            notify = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        except OSError as error:
            if error.errno in (errno.EACCES, errno.EPERM, errno.EAFNOSUPPORT):
                print(f"Unix notification socket unavailable: {error}")
                return 77
            raise
        with notify, listener() as radio:
            notify.bind(notify_path)
            notify.settimeout(5)
            args = [daemon, "serve", "--socket", api_path, "--isolated-radio",
                    "--radio-port", str(radio.getsockname()[1])]
            env = dict(os.environ, MESHZERO_STATE_DIR=directory, NOTIFY_SOCKET=notify_path)
            with subprocess.Popen(args, env=env) as proxy:
                try:
                    assert notify.recv(1024) == b"READY=1"
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as app:
                        app.connect(api_path)
                finally:
                    proxy.terminate()
                    proxy.wait(timeout=5)
    return 0


if __name__ == "__main__":
    daemon = sys.argv[1]
    if "--ready" in sys.argv[2:]:
        sys.exit(check_readiness(daemon))
    sys.exit(exercise(daemon, unix="--unix" in sys.argv[2:]))
