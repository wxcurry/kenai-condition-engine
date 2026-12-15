"""Rehearse a replay-verified fishing issue in disposable local Worker storage."""

import argparse
import hashlib
import json
import os
import secrets
import signal
import socket
import subprocess
import time
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory

from cloudflare_site import build
from cloudflare_trial import WRANGLER

from kenai_engine.peninsula.public import export, validate
from kenai_engine.utils.time import utc_now


def rehearse(release: Path, receipt: Path | None = None):
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", 18796))
    raw = export(release)
    validate(release, raw, utc_now())
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "pilot"
        build(root, None, profile="fishing")
        secret = secrets.token_urlsafe(32)
        (root / ".dev.vars").write_text(f"PREVIEW_PASSWORD={secret}\n")
        (root / "issue.json").write_bytes(raw)
        env = {**os.environ, "WRANGLER_SEND_METRICS": "false", "WRANGLER_LOG": "error"}
        metadata = json.dumps({"sha256": hashlib.sha256(raw).hexdigest()})
        subprocess.run(
            [
                *WRANGLER,
                "kv",
                "key",
                "put",
                "current",
                "--binding",
                "RELEASES",
                "--path",
                "issue.json",
                "--local",
                "--metadata",
                metadata,
            ],
            cwd=root,
            env=env,
            check=True,
        )
        proc = subprocess.Popen(
            [
                *WRANGLER,
                "dev",
                "--local",
                "--ip",
                "127.0.0.1",
                "--port",
                "18796",
                "--show-interactive-dev-session=false",
            ],
            cwd=root,
            env=env,
            start_new_session=True,
        )
        try:
            for _ in range(90):
                if proc.poll() is not None:
                    raise RuntimeError("Local Worker stopped")
                conn = HTTPConnection("127.0.0.1", 18796, timeout=3)
                try:
                    conn.request("GET", "/")
                    if conn.getresponse().status != 401:
                        raise RuntimeError("Expected a restricted rehearsal")
                    break
                except OSError:
                    time.sleep(1)
                finally:
                    conn.close()
            else:
                raise RuntimeError("Local Worker failed to start")
            subprocess.run(
                ["node", str(Path(__file__).with_name("fishing.cjs"))],
                input=secret,
                text=True,
                check=True,
            )
            issue = json.loads(raw)
            if receipt:
                manifest = json.loads((root / "scope.json").read_text())
                manifest.update(
                    release=issue["release"],
                    issued=issue["issued"],
                    deadline=issue["deadline"],
                    issue_sha256=hashlib.sha256(raw).hexdigest(),
                )
                with receipt.open("x") as output:
                    json.dump(manifest, output, indent=2)
            print("Verified issue", issue["release"])
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    rehearse(args.release, args.receipt)
