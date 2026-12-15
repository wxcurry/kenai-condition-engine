"""Package the private planner without data, credentials or a public access switch."""

import argparse
import json
import re
import shutil
from pathlib import Path

from cloudflare_trial import SITE, copy_assets, runtime


def build(folder: Path, namespace: str):
    if not re.fullmatch("[a-f0-9]{32}", namespace):
        raise ValueError("Expected the dedicated planner namespace")
    folder.mkdir(mode=0o700)
    config = runtime(folder, None)
    config.update(name="kenai-scout", workers_dev=True, observability={"enabled": False})
    config["vars"]["PLANNER_ORIGIN"] = "https://kenai-scout.wxcurry.workers.dev"
    config["kv_namespaces"][0]["id"] = namespace
    config["assets"].update(binding="ASSETS", run_worker_first=True)
    copy_assets(folder)
    shutil.copyfile(SITE / "cloudflare/entry.py", folder / "src/api.py")
    shutil.copyfile(SITE / "cloudflare/restricted.py", folder / "src/entry.py")
    (folder / "wrangler.jsonc").write_text(json.dumps(config))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--namespace-file", required=True, type=Path)
    args = parser.parse_args()
    build(args.folder, args.namespace_file.read_text().strip())
