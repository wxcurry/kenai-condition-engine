"""Rehearse a synthetic update and recovery in disposable local Workers KV."""

import json
import os
import secrets
import signal
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from cloudflare_preview import LOCAL, build
from cloudflare_trial import WRANGLER

from kenai_engine.peninsula.archive import digest


def check(folder: Path):
    build(folder)
    issue = json.loads((folder / "issue.json").read_bytes())
    env = {**os.environ, "WRANGLER_SEND_METRICS": "false", "WRANGLER_LOG": "error"}

    def publish(filename):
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
                filename,
                "--local",
            ],
            check=True,
            cwd=folder,
            env=env,
        )

    # Preserve the original bytes outside the runtime and its disposable KV.
    backup = folder.parent / "backup.json"
    backup.write_bytes((folder / "issue.json").read_bytes())
    expected = digest(backup.read_bytes())
    password = secrets.token_urlsafe(32)
    (folder / ".dev.vars").write_text("PREVIEW_PASSWORD=" + password + "\n")
    with (
        subprocess.Popen(
            [
                *WRANGLER,
                "dev",
                "--local",
                "--ip",
                "127.0.0.1",
                "--port",
                "8788",
                "--show-interactive-dev-session=false",
            ],
            cwd=folder,
            env=env,
            start_new_session=True,
        ) as server,
        httpx.Client(base_url=LOCAL, trust_env=False, timeout=10) as client,
    ):
        try:
            until = time.monotonic() + 90
            while time.monotonic() < until and server.poll() is None:
                try:
                    status = client.get("/").status_code
                    if status == 401:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.5)
            else:
                raise RuntimeError("Local Worker did not present the test login")
            for path in ("/check.mjs", "/contract.mjs", "/api/v1/readings"):
                assert client.get(path).status_code == 401
            client.auth = ("scout", password)
            client.headers["Origin"] = LOCAL
            assert client.get("/").status_code == 200
            assert client.get("/issue.json").status_code == 404
            assert client.get("/api/v1/readings").status_code == 503
            publish("issue.json")
            current = client.get("/api/v1/readings")
            assert current.status_code == 200
            assert current.json() == json.loads(issue["readings"])
            assert digest(current.content) == current.headers["X-Kenai-SHA256"]
            assert client.post("/api/v1/refresh").content == current.content
            dates = current.json()["criteria"]
            assert dates["minimum_days"] == 2
            assert client.post("/api/v1/vacation", json=dates).status_code == 409
            client.headers["X-Kenai-Release"] = issue["release"]
            result = client.post("/api/v1/vacation", json=dates).json()
            assert result["release"] == issue["release"]
            assert result["vacation"]["mode"] == "synthetic"
            assert [
                (r["station_id"], r["matched_years"], r["complete_years"])
                for r in result["vacation"]["windows"]
            ] == [("40", 0, 4), ("41", 1, 4)]
            # Simulate an interrupted write, then restore the original pair.
            (folder / "invalid.json").write_bytes(backup.read_bytes()[:100])
            publish("invalid.json")
            assert client.get("/api/v1/readings").status_code == 503
            assert client.post("/api/v1/refresh").status_code == 503
            assert client.post("/api/v1/vacation", json=dates).status_code == 503
            assert digest(backup.read_bytes()) == expected
            assert issue["issued"] <= time.time() < issue["deadline"]
            publish(str(backup))
            restored = client.get("/api/v1/readings")
            assert restored.status_code == 200 and restored.content == current.content
            assert client.post("/api/v1/refresh").content == current.content
            assert client.post("/api/v1/vacation", json=dates).json() == result
            print("Local Worker authentication, comparison, rejection and recovery passed")
        finally:
            if server.poll() is None:
                os.killpg(server.pid, signal.SIGTERM)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="scout-ci-") as scratch:
        check(Path(scratch) / "preview")
