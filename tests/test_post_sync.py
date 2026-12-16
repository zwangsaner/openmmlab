"""Exercise the hook with real Git repositories, restricted to local files."""

import os
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

hook = runpy.run_path(str(Path(__file__).resolve().parents[1] / "post-sync.py"))
git = hook["git"]


class MainSyncTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(
            os.environ,
            GIT_ALLOW_PROTOCOL="file",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
        )
        env.start()
        self.addCleanup(env.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.path = root / "checkout"
        self.fork = root / "fork" / "example.git"
        self.official = root / "official" / "example.git"
        self.policy = (
            str(self.fork.parent),
            str(self.fork.parent),
            str(self.official.parent),
        )
        git(root, "init", "-q", "-b", "dev", str(self.path))
        git(self.path, "config", "user.name", "Test")
        git(self.path, "config", "user.email", "test@example.org")
        git(self.path, "commit", "-q", "--allow-empty", "-m", "base")
        self.base = self.rev(self.path, "HEAD")
        git(self.path, "branch", "main")
        for name, remote in (("origin", self.fork), ("upstream", self.official)):
            git(root, "init", "-q", "--bare", "-b", "main", str(remote))
            git(self.path, "remote", "add", name, str(remote))
            git(self.path, "push", "-q", name, "main")
        self.target = self.commit("official")
        git(self.path, "push", "-q", "upstream", f"{self.target}:refs/heads/main")
        git(self.path, "commit", "-q", "--allow-empty", "-m", "personal")
        git(self.path, "push", "-q", "origin", "dev")
        self.dev = self.rev(self.path, "dev")

    def rev(self, repo, ref="main"):
        return git(repo, "rev-parse", "--verify", ref)

    def commit(self, title):
        return git(
            self.path, "commit-tree", "HEAD^{tree}", "-p", self.base, "-m", title
        )

    def sync(self):
        return hook["sync_project"](self.path, "example", self.policy)

    def test_fast_forward_is_repeatable_and_isolated(self):
        (self.path / "file").write_text("index")
        git(self.path, "add", "file")
        (self.path / "file").write_text("unstaged")
        git(self.path, "config", "push.followTags", "true")
        git(self.path, "tag", "-a", "private", self.target, "-m", "local tag")
        self.sync()
        self.assertEqual(self.sync(), "up to date")
        for repo in (self.path, self.fork):
            self.assertEqual(self.rev(repo), self.target)
            self.assertEqual(self.rev(repo, "dev"), self.dev)
        self.assertEqual(git(self.path, "branch", "--show-current"), "dev")
        self.assertEqual(git(self.path, "show", ":file"), "index")
        self.assertEqual((self.path / "file").read_text(), "unstaged")
        self.assertEqual(git(self.fork, "tag"), "")

    def test_first_sync_creates_tracking_branch(self):
        git(self.path, "branch", "-d", "main")
        self.sync()
        self.assertEqual(self.rev(self.path), self.target)
        self.assertEqual(self.rev(self.path, "main@{upstream}"), self.target)

    def test_custom_origin_mapping_cannot_move_dev(self):
        git(
            self.path,
            "config",
            "remote.origin.fetch",
            "+refs/heads/main:refs/heads/dev",
        )
        self.sync()
        self.assertEqual(self.rev(self.path, "dev"), self.dev)
        self.assertEqual(self.rev(self.path, "origin/main"), self.target)
        self.assertEqual(self.rev(self.fork), self.target)

    def test_missing_official_main_does_not_publish_stale_ref(self):
        git(self.official, "update-ref", "-d", "refs/heads/main")
        with self.assertRaises(subprocess.CalledProcessError):
            self.sync()
        self.assertEqual(self.rev(self.fork), self.base)
        self.assertEqual(self.rev(self.path), self.base)

    def test_local_divergence_blocks_push(self):
        local = self.commit("unpublished")
        git(self.path, "update-ref", "refs/heads/main", local)
        with self.assertRaisesRegex(RuntimeError, "local main"):
            self.sync()
        self.assertEqual(self.rev(self.fork), self.base)
        self.assertEqual(self.rev(self.path), local)

    def test_remote_divergence_blocks_local_update(self):
        remote = self.commit("fork-only")
        git(self.path, "push", "-q", "origin", f"{remote}:refs/heads/main")
        with self.assertRaisesRegex(RuntimeError, "origin/main"):
            self.sync()
        self.assertEqual(self.rev(self.fork), remote)
        self.assertEqual(self.rev(self.path), self.base)

    def test_main_checked_out_is_skipped(self):
        git(self.path, "switch", "-q", "main")
        with self.assertRaisesRegex(RuntimeError, "checked out"):
            self.sync()
        self.assertEqual(self.rev(self.path), self.base)
        self.assertEqual(self.rev(self.fork), self.base)

    def test_extra_push_target_is_rejected(self):
        for remote in (self.fork, self.official):
            git(
                self.path, "remote", "set-url", "--add", "--push", "origin", str(remote)
            )
        with self.assertRaisesRegex(RuntimeError, "multiple URLs"):
            self.sync()
        self.assertEqual(self.rev(self.fork), self.base)

    def test_rejected_push_leaves_local_main_intact(self):
        reject = self.fork / "hooks" / "pre-receive"
        reject.write_text("#!/bin/sh\nexit 1\n")
        reject.chmod(0o755)
        with self.assertRaises(subprocess.CalledProcessError):
            self.sync()
        self.assertEqual(self.rev(self.path), self.base)
        self.assertEqual(self.rev(self.fork), self.base)

    def test_fetch_only(self):
        hook["sync_project"](self.path, "example", None)
        self.assertEqual(self.rev(self.path, "upstream/main"), self.target)
        self.assertEqual(self.rev(self.path), self.base)
        self.assertEqual(self.rev(self.fork), self.base)

    def test_sync_modes(self):
        for args, mode in (
            ([], "full"),
            (["--verify", "-j", "4"], "full"),
            (["-l"], "offline"),
            (["-ql"], "offline"),
            (["-n"], "fetch"),
            (["--network-only"], "fetch"),
            (["mmcv"], "fetch"),
            (["-g", "forks"], "fetch"),
        ):
            with self.subTest(args=args):
                self.assertEqual(hook["sync_mode"](["sync", *args]), mode)
