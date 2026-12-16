"""Add the official upstream remote to each checked-out OpenMMLab fork."""

import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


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
            if "upstream" in remotes.splitlines():
                continue
            url = f"{base}/{name}.git"
            subprocess.run(
                ["git", "remote", "add", "upstream", url], cwd=path, check=True
            )
            print(f"{name}: upstream -> {url}")
        except subprocess.CalledProcessError as exc:
            print(f"Warning: {name} upstream setup failed: {exc}", file=sys.stderr)
