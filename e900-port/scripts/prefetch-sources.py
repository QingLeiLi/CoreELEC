#!/usr/bin/env python3
"""Fill CoreELEC's source cache from the packages in its image build plan."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def packages(plan):
    seen = set()
    for entry in plan:
        for name in [entry["name"], *entry.get("unpacks", [])]:
            package = name.split(":", 1)[0]
            if not re.fullmatch(r"[a-zA-Z0-9_.+-]+", package) or package.startswith((".", "-")):
                raise ValueError(f"Invalid build plan package {name!r}")
            if package not in seen:
                seen.add(package)
                yield package


def prefetch(plan, log_dir, jobs, deadline):
    names = list(packages(plan))
    if not names:
        raise ValueError("Image build plan is empty")
    log_dir.mkdir(parents=True, exist_ok=True)

    def get(name):
        with (log_dir / f"{name}.log").open("w") as log:
            result = subprocess.run(
                ["timeout", "--kill-after=10s", str(deadline), "./scripts/get", name],
                stdout=log, stderr=subprocess.STDOUT, check=False)
        return name, result.returncode

    print(f"Preflight fetching image sources for {len(names)} packages", flush=True)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        failed = [(name, status) for name, status in pool.map(get, names) if status]
    for name, status in failed:
        path = log_dir / f"{name}.log"
        print(f"Source preflight failed: {name} (exit {status})\n"
              + "\n".join(path.read_text(errors="replace").splitlines()[-12:]), file=sys.stderr)
    if failed:
        print("Failed sources: " + ", ".join(name for name, _ in failed), file=sys.stderr)
    return not failed


if __name__ == "__main__":
    plan_path, log_path = map(Path, sys.argv[1:])
    success = prefetch(json.loads(plan_path.read_text()), log_path,
                       jobs=6, deadline=int(os.environ.get("E900_SOURCE_TIMEOUT", "300")))
    sys.exit(0 if success else 1)
