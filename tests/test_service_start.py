#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the service's same-namespace guard with real Linux descriptors."""

import os
import subprocess
import sys


def main():
    path = sys.argv[1]
    shell = ["sh", "-c", 'export LISTEN_PID=$$; exec "$1"', "guard", path]

    missing = subprocess.run(shell, capture_output=True, text=True)
    assert missing.returncode == 1 and "missing" in missing.stderr, missing

    host = os.open("/proc/self/ns/net", os.O_RDONLY)
    try:
        same = subprocess.run(
            ["sh", "-c", 'export LISTEN_PID=$$ LISTEN_FDS=1 LISTEN_FDNAMES=host-netns; exec "$1" 3<&"$2"',
             "guard", path, str(host)],
            pass_fds=(host,),
            capture_output=True,
            text=True,
        )
        assert same.returncode == 1 and "without an isolated network namespace" in same.stderr, same
    finally:
        os.close(host)


if __name__ == "__main__":
    main()
