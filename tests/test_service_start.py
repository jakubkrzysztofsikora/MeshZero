#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Check the packaged namespace guard and late radio MAC discovery."""

import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile


def check_guard(path):
    missing = subprocess.run(
        ["sh", "-c", 'export LISTEN_PID=$$; exec "$1"', "guard", path],
        capture_output=True,
        text=True,
    )
    assert missing.returncode == 1 and "missing" in missing.stderr, missing
    same = subprocess.run(
        ["sh", "-c", 'exec 3</proc/self/ns/net 4<.; '
         'export LISTEN_PID=$$ LISTEN_FDS=2 LISTEN_FDNAMES=host-netns:host-net; exec "$1"', "guard", path],
        capture_output=True,
        text=True,
    )
    assert same.returncode == 1 and "without an isolated network namespace" in same.stderr, same


def check_radio_mac(path):
    radio_mac = runpy.run_path(path)["radio_mac"]
    os.environ.pop("MESHZERO_RADIO_MAC", None)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        config = root / "radio.yaml"
        config.write_text('General: {"MACAddressSource": custom0}\n')
        net = root / "net"
        net.mkdir()
        directory = os.open(net, os.O_RDONLY | os.O_DIRECTORY)
        try:
            try:
                radio_mac(config, directory)
            except ValueError as error:
                assert "will retry" in str(error), error
            else:
                raise AssertionError("a missing interface unexpectedly returned a MAC")
            (net / "custom0").mkdir()
            (net / "custom0" / "address").write_text("12:34:56:78:9a:bc\n")
            assert radio_mac(config, directory) == "12:34:56:78:9a:bc"
            config.write_text('General: {MACAddress: "72:34:56:78:9a:bc"}\n')
            assert radio_mac(config, directory) is None
        finally:
            os.close(directory)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        check_radio_mac(sys.argv[2])
    else:
        check_guard(sys.argv[1])
