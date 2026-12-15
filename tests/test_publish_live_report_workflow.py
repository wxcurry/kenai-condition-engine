import os
import shutil
import subprocess
from pathlib import Path

import pytest

WORKFLOW = Path(".github/workflows/publish-live-report.yml")
SCRIPT = Path(".github/scripts/publish-report.sh").resolve()


def git(cwd, *args):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def test_workflow_uploads_only_successful_checkout():
    workflow = WORKFLOW.read_text()
    assert "bash .github/scripts/publish-report.sh" in workflow
    assert "python -m kenai_engine.cli run-daily" in workflow
    assert "path: ${{ steps.report.outputs.public_dir }}" in workflow
    assert "needs: build" in workflow


@pytest.mark.parametrize("race", ["once", "always", "denied", "unchanged", "lost_ack"])
def test_publish_against_concurrent_main(tmp_path, race):
    remote, editor, runner = (tmp_path / name for name in ("remote", "editor", "runner"))
    git(tmp_path, "init", "--bare", "-b", "main", str(remote))
    git(tmp_path, "clone", str(remote), str(editor))
    git(editor, "config", "user.name", "Test editor")
    git(editor, "config", "user.email", "test@example.com")
    public = editor / "data/public"
    (public / "v1").mkdir(parents=True)
    (public / ".nojekyll").touch()
    (public / "index.html").write_text("old")
    (public / "v1/latest.json").write_text("old")
    (public / "v1/run-history.json").write_text("original\n")
    git(editor, "add", ".")
    git(editor, "commit", "-m", "Initial report")
    git(editor, "push", "origin", "main")
    git(tmp_path, "clone", "--depth=1", remote.as_uri(), str(runner))
    if race == "denied":
        hook = remote / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
    if race == "lost_ack":
        # Publish to the test remote but lose the success response.
        wrapper = tmp_path / "git"
        wrapper.write_text(
            '#!/bin/sh\nset -e\n"$REAL_GIT" "$@"\nif [ "$1" = push ]; then exit 1; fi\n'
        )
        wrapper.chmod(0o755)
    output = tmp_path / "output"
    attempts = tmp_path / "attempts"
    build = """
        echo attempt >> "$ATTEMPTS"
        p=data/public
        cp "$p/index.html" "$p/v1/report.html"
        if [[ $RACE != unchanged ]]; then
          echo generated >> "$p/v1/run-history.json"
          cat "$p/index.html" > "$p/v1/latest.json"
        fi
        if [[ $RACE == always || ($RACE == once && $(wc -l < "$ATTEMPTS") -eq 1) ]]; then
          echo upstream >> "$EDITOR_DIR/$p/index.html"
          echo concurrent >> "$EDITOR_DIR/$p/v1/run-history.json"
          git -C "$EDITOR_DIR" commit -am upstream
          git -C "$EDITOR_DIR" push origin main
        fi
    """
    result = subprocess.run(
        ["bash", str(SCRIPT), "bash", "-ec", build],
        cwd=runner,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "REAL_GIT": shutil.which("git"),
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(output),
            "ATTEMPTS": str(attempts),
            "RACE": race,
            "EDITOR_DIR": str(editor),
        },
    )
    assert (
        len(attempts.read_text().splitlines())
        == {
            "once": 2,
            "always": 3,
            "denied": 1,
            "unchanged": 1,
            "lost_ack": 1,
        }[race]
    )
    history = git(remote, "show", "main:data/public/v1/run-history.json").splitlines()
    if race in {"denied", "always"}:
        assert result.returncode != 0
        assert not output.exists()
        assert "generated" not in history
        return
    assert result.returncode == 0, result.stderr
    artifact = Path(output.read_text().strip().removeprefix("public_dir="))
    assert (artifact / "v1/report.html").read_text() == (artifact / "index.html").read_text()
    assert (artifact / "v1/latest.json").read_text().strip() == git(
        remote, "show", "main:data/public/index.html"
    )
    assert (artifact / "v1/run-history.json").read_text().splitlines() == history
    if race == "unchanged":
        assert git(remote, "rev-list", "--count", "main") == "1"
    elif race == "lost_ack":
        assert history == ["original", "generated"]
    else:
        assert history == ["original", "concurrent", "generated"]
        assert git(remote, "log", "-2", "--format=%s", "main").splitlines() == [
            "Update live public report [skip ci]",
            "upstream",
        ]
