"""Fetch upstream branches and fast-forward approved forks without checking out main."""

import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

MAIN = "refs/heads/main"


def git(path, *args):
    return subprocess.run(
        ["git", *args],
        cwd=path,
        check=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_NO_REPLACE_OBJECTS": "1"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        text=True,
        timeout=180,
    ).stdout.rstrip("\n")


def fetch(path, remote, *refspecs):
    git(
        path,
        "fetch",
        "--quiet",
        "--no-tags",
        "--no-prune",
        "--no-write-fetch-head",
        "--no-recurse-submodules",
        "--refmap=",
        remote,
        *refspecs,
    )


def approved_forks():
    # Local manifests may relocate projects but cannot opt new push targets in.
    config = ET.parse(Path(__file__).with_name("default.xml"))
    origin = config.find("remote[@name='origin']")
    upstream = config.find("remote[@name='upstream']")
    return {
        p.attrib["name"]: (
            origin.attrib["fetch"],
            origin.attrib["pushurl"],
            upstream.attrib["fetch"],
        )
        for p in config.findall("project")
        if "sync-main" in p.get("groups", "").split(",")
    }


def checked_url(path, name, base, remote, *, push=False):
    options = ["--push"] if push else []
    url = git(path, "remote", "get-url", "--all", *options, remote)
    expected = f"{base.rstrip('/')}/{name}"
    if url not in (expected, expected + ".git"):
        raise RuntimeError(f"unexpected {remote} URL or multiple URLs, skipping main")
    return url


def local_main(path):
    info = git(
        path,
        "for-each-ref",
        "--format=%(objectname)%09%(worktreepath)%09%(symref)",
        MAIN,
    )
    if not info:
        return ""
    commit, worktree, symbolic = info.split("\t", 2)
    if worktree or symbolic:
        raise RuntimeError("main is checked out or symbolic, skipping main")
    return commit


def fast_forward_main(path, push_url):
    # Refresh even on a restricted or shallow checkout. A missing main must fail
    # rather than publishing a stale remote-tracking ref.
    fetch(path, "origin", f"{MAIN}:refs/remotes/origin/main")
    target = git(path, "rev-parse", "--verify", "refs/remotes/upstream/main")
    fork = git(path, "rev-parse", "--verify", "refs/remotes/origin/main")
    local = local_main(path)
    for label, tip in (("local main", local), ("origin/main", fork)):
        if tip and tip != target:
            try:
                git(path, "merge-base", "--is-ancestor", tip, target)
            except subprocess.CalledProcessError as exc:
                raise RuntimeError(
                    f"cannot fast-forward {label}, skipping main"
                ) from exc

    # Push the pinned commit to the verified URL. Using a named remote here
    # could let custom origin.fetch mappings update unrelated local branches.
    if fork != target:
        git(
            path,
            "push",
            "--quiet",
            "--no-follow-tags",
            "--no-recurse-submodules",
            push_url,
            f"{target}:{MAIN}",
        )
        git(path, "update-ref", "--no-deref", "refs/remotes/origin/main", target, fork)

    if local != target:
        if local_main(path) != local:
            raise RuntimeError("local main changed during sync, retry repo sync")
        git(
            path,
            "update-ref",
            "--no-deref",
            "-m",
            "repo sync: follow upstream/main",
            MAIN,
            target,
            local,
        )
        if not local:
            git(path, "branch", "--set-upstream-to=origin/main", "main")
    return "up to date" if local == fork == target else f"main -> {target[:10]}"


def sync_project(path, name, approved):
    # An exact source ref makes a missing upstream main a fetch error, even
    # though the wildcard also fetches all other upstream branches.
    required = [MAIN] if approved else []
    fetch(path, "upstream", *required, "+refs/heads/*:refs/remotes/upstream/*")
    if not approved:
        return "upstream fetched"
    origin, push, upstream = approved
    checked_url(path, name, origin, "origin")
    checked_url(path, name, upstream, "upstream")
    push_url = checked_url(path, name, push, "origin", push=True)
    return fast_forward_main(path, push_url)


def sync_mode(argv):
    # Repo runs the same hook after full, targeted and offline syncs.
    if any(arg == "--local-only" or re.match(r"^-[cqvfsdn]*l", arg) for arg in argv):
        return "offline"
    if "sync" not in argv:
        return "fetch"
    args = iter(argv[argv.index("sync") + 1 :])
    for arg in args:
        if arg in ("-j", "--jobs", "--jobs-network", "--jobs-checkout"):
            next(args, None)
        elif (
            not arg.startswith("-")
            or re.match(r"^-[cqvfsd]*[ngm]", arg)
            or arg.startswith(("--network-only", "--groups", "--manifest-name"))
        ):
            return "fetch"
    return "full"


def main(repo_topdir=None, **kwargs):
    root = Path(repo_topdir or ".").resolve()
    manifest = ET.fromstring(
        subprocess.check_output(["repo", "manifest", "-o", "-"], cwd=root)
    )
    upstream = manifest.find("remote[@name='upstream']")
    base = upstream.attrib["fetch"].rstrip("/")
    mode = sync_mode(sys.argv)
    approved = approved_forks() if mode == "full" else {}

    jobs = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for project in manifest.findall("project"):
            groups = project.get("groups", "").split(",")
            if "forks" not in groups:
                continue
            name = project.attrib["name"]
            path = (root / project.get("path", name)).resolve()
            if root not in path.parents or not (path / ".git").exists():
                continue
            try:
                if "upstream" not in git(path, "remote").splitlines():
                    git(path, "remote", "add", "upstream", f"{base}/{name}.git")
                if mode != "offline":
                    policy = approved.get(name) if "sync-main" in groups else None
                    jobs[pool.submit(sync_project, path, name, policy)] = name
            except (OSError, subprocess.SubprocessError) as exc:
                print(f"Warning: {name} upstream setup failed: {exc}", file=sys.stderr)

        for job, name in jobs.items():
            try:
                print(f"{name}: {job.result()}")
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                print(f"Warning: {name}: {exc}", file=sys.stderr)
