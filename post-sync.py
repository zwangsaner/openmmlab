"""Fetch OpenMMLab branches without integrating them into local branches."""

import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def fetch_upstream(path):
    # Constrain updates to upstream/* even with custom remote fetch mappings.
    subprocess.run(
        [
            "git",
            "fetch",
            "--quiet",
            "--no-tags",
            "--no-prune",
            "--no-write-fetch-head",
            "--no-recurse-submodules",
            "--refmap=",
            "upstream",
            "+refs/heads/*:refs/remotes/upstream/*",
        ],
        cwd=path,
        check=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        stdin=subprocess.DEVNULL,
        timeout=180,
    )


def main(repo_topdir=None, **kwargs):
    root = Path(repo_topdir or ".").resolve()
    # Use the active manifest, including local path overrides and group filters.
    manifest = ET.fromstring(
        subprocess.check_output(["repo", "manifest", "-o", "-"], cwd=root)
    )
    upstream = manifest.find("remote[@name='upstream']")
    if upstream is None:
        raise ValueError("The manifest does not define the upstream remote")
    base = upstream.attrib["fetch"].rstrip("/")

    projects = {}
    for project in manifest.findall("project"):
        if "forks" not in project.get("groups", "").split(","):
            continue

        name = project.attrib["name"]
        path = (root / project.get("path", name)).resolve()
        # A partial sync can leave a project absent. Never fall back to the
        # parent Git repository when the workspace also holds the manifest.
        if root not in path.parents or not (path / ".git").exists():
            continue

        try:
            remotes = subprocess.check_output(["git", "remote"], cwd=path, text=True)
            if "upstream" not in remotes.splitlines():
                url = f"{base}/{name}.git"
                subprocess.run(
                    ["git", "remote", "add", "upstream", url], cwd=path, check=True
                )
                print(f"{name}: upstream -> {url}")
            projects[path] = name
        except (OSError, subprocess.CalledProcessError) as exc:
            print(f"Warning: {name} upstream setup failed: {exc}", file=sys.stderr)

    # Repo runs post-sync even for local-only syncs, including e.g. -ql.
    if any(
        arg == "--local-only" or re.match(r"^-[cqvfsdn]*l", arg) for arg in sys.argv
    ):
        return

    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {
            pool.submit(fetch_upstream, path): name for path, name in projects.items()
        }
        fetched = 0
        for job, name in jobs.items():
            try:
                job.result()
                fetched += 1
            except (OSError, subprocess.SubprocessError) as exc:
                print(f"Warning: {name} upstream fetch failed: {exc}", file=sys.stderr)
    if jobs:
        print(f"Fetched upstream branches for {fetched}/{len(jobs)} forks.")
