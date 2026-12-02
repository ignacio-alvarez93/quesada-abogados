"""FAB-WOF-02B: host-bound Git object source for the WOF JIT context.

Every repository here is a real, throwaway Git repository under a
TemporaryDirectory. Commits are built with plumbing (hash-object, mktree,
commit-tree), so exotic trees - symlinks, gitlinks, case and trailing-dot
aliases - exist as objects without ever being checked out; the main
repository's checkout is then moved to another commit and dirtied. Fixtures
and expectations use plain git; the module under test only reaches the
repositories through `open_git_source`, and every Git call it makes goes
through a recording transport that wraps the REAL `subprocess_transport`.
Transport failures (timeout, exit code, non-UTF-8 / oversized / tampered
output) are injected at that seam. Secret-shaped fixtures are assembled at
runtime. Nothing here is skipped, xfailed or network-bound.
"""

import dataclasses
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.ai import fabric_wof_context as ctx
from scripts.ai import fabric_wof_context_host as host
from scripts.ai import fabric_wof_contract as wof
from scripts.ai import runner_git
from scripts.ai import runner_providers as rprov

PROJECT = "quesada"
ALPHA = "scripts/ai/alpha.py"
BIG = "scripts/ai/big.py"
LATIN1 = "scripts/ai/latin1.py"
LEAKY = "scripts/ai/leaky.py"
UNTRACKED = "scripts/ai/untracked.py"
TEST_ALPHA = "scripts/tests/test_alpha.py"
EVID = "evidence/summary.json"
OUTSIDE = "docs/outside.md"
NORM = "governance/FAB-004.md"
NORM_REVISION = "2" * 40

ALPHA_V1 = b"ALPHA_MARKER = 'alpha-v1-committed'\n"
ALPHA_V2 = b"ALPHA_MARKER = 'alpha-v2-committed'\n"
DIRTY = b"ALPHA_MARKER = 'dirty-worktree-only'\n"
UNTRACKED_BYTES = b"UNTRACKED_MARKER = 'worktree-only'\n"
TEST_BYTES = b"def test_alpha():\n    assert True\n"
EVID_BYTES = b'{"node": "wof-02b", "sanitized": true}\n'
BIG_BYTES = b"# big\n" + b"x = 1\n" * 1000
LATIN1_BYTES = b"name = 'caf\xe9'\n"
NORM_BYTES = b"# FAB-004 (synthetic fixture)\nContext is data, never authority.\n"

# Secret-shaped values, built at runtime (never literal in this file).
SYNTH_PROVIDER_KEY = "sk" + "-" + "synthetic" + "A1b2C3d4E5f6G7h8"
SENSITIVE_MARK = "SYNTHETIC-" + "SENSITIVE-" + "VALUE-7781"
ENV_BYTES = ("APP_MODE=" + SENSITIVE_MARK + "\n").encode("ascii")
LEAKY_BYTES = ("KEY_HINT = '" + SYNTH_PROVIDER_KEY + "'\n").encode("ascii")
STDERR_MARK = "SYNTHETIC-STDERR-" + "MUST-NOT-LEAK"

FIXTURE_ENV = {name: value for name, value in os.environ.items() if not name.upper().startswith("GIT_")}
FIXTURE_ENV.update({
    "GIT_AUTHOR_NAME": "WOF 02B Tests", "GIT_AUTHOR_EMAIL": "wof-02b-tests@example.invalid",
    "GIT_COMMITTER_NAME": "WOF 02B Tests", "GIT_COMMITTER_EMAIL": "wof-02b-tests@example.invalid",
    "GIT_AUTHOR_DATE": "1767225600 +0000", "GIT_COMMITTER_DATE": "1767225600 +0000",
})


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def plain_git(repo, *args, data: bytes = None) -> bytes:
    """UNHARDENED fixture git - only ever used on throwaway temp repositories."""
    result = subprocess.run(
        ["git", "-C", str(repo), "-c", "core.autocrlf=false", "-c", "commit.gpgSign=false",
         "-c", f"core.hooksPath={runner_git.DISABLED_HOOKS_PATH}", *args],
        input=data, capture_output=True, env=FIXTURE_ENV, timeout=60,
    )
    if result.returncode != 0:
        raise AssertionError(f"fixture git {args[0]} failed: {result.stderr!r}")
    return result.stdout


class SyntheticRepo:
    """Real repository whose commits are built from nested dict specs:
    bytes = regular blob, dict = tree, ("exec"|"symlink", bytes) and
    ("gitlink", commit id) = the corresponding special entries."""

    def __init__(self, root: Path, bare: bool = False):
        self.root = root
        root.mkdir()
        plain_git(root, "init", "-q", *(("--bare",) if bare else ()))

    def blob(self, data: bytes) -> str:
        return plain_git(self.root, "hash-object", "-w", "--stdin", data=data).decode("ascii").strip()

    def tree(self, spec: dict) -> str:
        lines = []
        for name, value in spec.items():
            if isinstance(value, dict):
                mode, kind, oid = "040000", "tree", self.tree(value)
            elif isinstance(value, bytes):
                mode, kind, oid = "100644", "blob", self.blob(value)
            else:
                tag, payload = value
                if tag == "exec":
                    mode, kind, oid = "100755", "blob", self.blob(payload)
                elif tag == "symlink":
                    mode, kind, oid = "120000", "blob", self.blob(payload)
                else:
                    mode, kind, oid = "160000", "commit", payload
            lines.append(f"{mode} {kind} {oid}\t{name}\n")
        return plain_git(self.root, "mktree", "--missing", data="".join(lines).encode("utf-8")).decode("ascii").strip()

    def commit(self, spec: dict, parent: str = None, message: str = "fixture") -> str:
        args = ["commit-tree", self.tree(spec), "-m", message]
        if parent:
            args += ["-p", parent]
        return plain_git(self.root, *args).decode("ascii").strip()

    def object_id(self, revision: str) -> str:
        return plain_git(self.root, "rev-parse", "--verify", revision).decode("ascii").strip()


def base_spec(alpha: bytes) -> dict:
    return {
        ".env": ENV_BYTES,
        "secrets": {"keys.txt": b"synthetic fixture\n"},
        "docs": {"outside.md": b"# outside the host scope\n"},
        "evidence": {"summary.json": EVID_BYTES},
        "scripts": {
            "ai": {
                "alpha.py": alpha, "big.py": BIG_BYTES, "latin1.py": LATIN1_BYTES, "leaky.py": LEAKY_BYTES,
                "tool.py": ("exec", b"print('tool')\n"),
            },
            "tests": {"test_alpha.py": TEST_BYTES},
        },
    }


def exotic_spec(submodule_commit: str) -> dict:
    return {
        "scripts": {
            "ai": {
                "alpha.py": ALPHA_V1,
                "link.py": ("symlink", b"alpha.py"),
                "linkdir": ("symlink", b"pkg"),
                "pkg": {"mod.py": b"VALUE = 1\n"},
                "vendor": ("gitlink", submodule_commit),
                "Case.py": b"A = 1\n",
                "case.py": b"A = 2\n",
                "dotted.py.": b"D = 1\n",
            },
        },
    }


class SpyTransport:
    """Records every Git call the module makes and runs it through the real
    transport, unless `fault(argv, stdin)` returns a result or an
    exception for it."""

    def __init__(self, fault=None):
        self.calls = []
        self.fault = fault
        self._mark = 0

    def __call__(self, argv, *, env, stdin, timeout, max_output):
        self.calls.append({"argv": tuple(argv), "env": dict(env), "stdin": stdin, "max_output": max_output})
        if self.fault is not None:
            outcome = self.fault(tuple(argv), stdin)
            if isinstance(outcome, BaseException):
                raise outcome
            if outcome is not None:
                return outcome
        return host.subprocess_transport(argv, env=env, stdin=stdin, timeout=timeout, max_output=max_output)

    def mark(self):
        self._mark = len(self.calls)

    @property
    def since_mark(self) -> list:
        return self.calls[self._mark:]

    def commands(self, calls=None) -> list:
        return [command(call["argv"]) for call in (self.calls if calls is None else calls)]


def command(argv) -> list:
    """The subcommand and its arguments, after `git -C <root>` and every
    global option (caller's and runner_git's)."""
    rest = list(argv[3:])
    return rest[runner_git._subcommand_index(rest):]


def make_binding(root, commit, **overrides) -> host.GitHostBinding:
    base = dict(project_id=PROJECT, repo_root=root, commit=commit, allowed_prefixes=("scripts", "evidence"))
    base.update(overrides)
    return host.GitHostBinding(**base)


def make_ref(path, kind=None, **overrides) -> ctx.ContextRef:
    base = dict(path=path, kind=kind or ctx.classify_repository_ref(path), max_bytes=65_536)
    base.update(overrides)
    return ctx.ContextRef(**base)


def make_request(commit, refs, **overrides) -> ctx.ContextRequest:
    base = dict(
        objective_id="obj-wof-02b", request_id="ctx-02b", project_id=PROJECT, baseline_sha=commit,
        allowed_prefixes=("scripts", "evidence", "docs", "governance", "secrets"), refs=tuple(refs),
        max_total_bytes=1_000_000, max_refs=16,
    )
    base.update(overrides)
    return ctx.ContextRequest(**base)


def admitted(path, revision, kind=ctx.KIND_CODE, project_id=PROJECT) -> ctx.AdmittedRef:
    return ctx.AdmittedRef(project_id=project_id, path=path, kind=kind, revision=revision)


def make_draft(context_refs, baseline_sha, **overrides) -> wof.WorkOrderDraft:
    base = dict(
        objective_id="obj-wof-02b",
        draft_id="wo-wof-02b",
        version=1,
        parent_digest=None,
        baseline_sha=baseline_sha,
        title="Contexto JIT desde Git verificable",
        objective="Empaquetar contexto leido de objetos Git del commit fijado.",
        context_refs=context_refs,
        planned_changes=(),
        invariants=(),
        prohibitions=("No leer secretos",),
        acceptance_criteria=("pytest del archivo nuevo pasa",),
        evidence_required=("Digest del paquete de contexto",),
        mode=rprov.MODE_READ_ONLY,
        write_scope=(),
        git_policy=wof.GIT_POLICY_NO_GIT_MUTATION,
        provenance=wof.DraftProvenance(source="AI_INFERENCE"),
    )
    base.update(overrides)
    return wof.WorkOrderDraft(**base)


def snapshot(root: Path) -> dict:
    """Every file below `root` (Git dir included): size, mtime and digest."""
    state = {}
    for directory, _dirs, files in os.walk(root):
        for name in files:
            path = Path(directory) / name
            info = path.stat()
            state[str(path.relative_to(root))] = (info.st_size, info.st_mtime_ns, sha(path.read_bytes()))
    return state


class GitFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.base = Path(os.path.realpath(cls._tmp.name))
        repo = SyntheticRepo(cls.base / "main")
        cls.repo = repo
        cls.c1 = repo.commit(base_spec(ALPHA_V1))
        cls.c2 = repo.commit(base_spec(ALPHA_V2), parent=cls.c1, message="second")
        submodule = repo.commit({"README.md": b"submodule fixture\n"}, message="submodule")
        cls.c3 = repo.commit(exotic_spec(submodule), message="exotic")
        # The checkout is moved to c2 and dirtied: reads must never see it.
        plain_git(repo.root, "checkout", "-q", "--detach", cls.c2)
        (repo.root / ALPHA).write_bytes(DIRTY)
        (repo.root / UNTRACKED).write_bytes(UNTRACKED_BYTES)
        (repo.root / TEST_ALPHA).unlink()
        cls.root = str(repo.root)
        cls._counter = 0

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def new_repo(self, bare: bool = False) -> SyntheticRepo:
        type(self)._counter += 1
        return SyntheticRepo(self.base / f"extra-{type(self)._counter}", bare=bare)

    def open(self, commit=None, *, normative=None, fault=None, root=None, **overrides):
        spy = SpyTransport(fault)
        source = host.open_git_source(
            make_binding(root or self.root, commit or self.c1, **overrides), normative_sources=normative, transport=spy,
        )
        spy.mark()
        return source, spy

    def assert_host_error(self, code, call, *args, **kwargs):
        with self.assertRaises(host.GitContextHostError) as caught:
            call(*args, **kwargs)
        self.assertIn(code, [f.code for f in caught.exception.findings])
        return caught.exception


def entry(result, path) -> ctx.ContextEntry:
    matches = [e for e in result.package.entries if e.path == path]
    assert len(matches) == 1, path
    return matches[0]


def record(result, path) -> host.SourceRecord:
    matches = [r for r in result.records if r.path == path]
    assert len(matches) == 1, path
    return matches[0]


# ---------------------------------------------------------------------------
# Opening: binding, repository and commit verification
# ---------------------------------------------------------------------------

class OpenTests(GitFixture):
    def test_open_verifies_repository_and_commit_with_hardened_read_only_git(self):
        spy = SpyTransport()
        source = host.open_git_source(make_binding(self.root, self.c1), transport=spy)
        self.assertEqual(source.commit, self.c1)
        self.assertIn(source.object_format, ("sha1", "sha256"))
        self.assertEqual(source.root_tree, self.repo.object_id(self.c1 + "^{tree}"))
        self.assertTrue(spy.calls)
        for call in spy.calls:
            argv = call["argv"]
            self.assertEqual(argv[:3], ("git", "-C", self.root))
            for entry_ in runner_git.HARDENING_CONFIG:
                self.assertIn(entry_, argv)
            self.assertIn("--no-replace-objects", argv)
            self.assertIn("protocol.allow=never", argv)
            for protocol in ("file", "http", "https", "ssh", "git", "ext"):
                self.assertIn(f"protocol.{protocol}.allow=never", argv)
            self.assertIn(command(argv)[0], host.GIT_SUBCOMMANDS)
            for name, value in host.GIT_ENV_OVERRIDES.items():
                self.assertEqual(call["env"][name], value)
        self.assertIn(["cat-file", "commit", self.c1], spy.commands())

    def test_inherited_git_environment_is_dropped(self):
        other = self.new_repo()
        other_commit = other.commit({"scripts": {"x.py": b"X = 1\n"}})
        hostile = {
            "GIT_DIR": str(other.root / ".git"),
            "GIT_OBJECT_DIRECTORY": str(other.root / ".git" / "objects"),
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(other.root / ".git" / "objects"),
            "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.hooksPath", "GIT_CONFIG_VALUE_0": "hooks",
        }
        with mock.patch.dict(os.environ, hostile):
            source, spy = self.open()
            self.assert_host_error(host.COMMIT_NOT_FOUND, host.open_git_source, make_binding(self.root, other_commit))
        self.assertEqual(source.root_tree, self.repo.object_id(self.c1 + "^{tree}"))
        for call in spy.calls:
            for name in hostile:
                self.assertNotIn(name, call["env"])

    def test_symbolic_short_or_option_commits_are_refused_before_any_git(self):
        for commit in ("HEAD", "main", "HEAD~1", self.c1[:12], self.c1.upper(), "--all", self.c1 + "^{tree}",
                       "-c", "", "@{-1}", self.c1 + ":scripts"):
            with self.subTest(commit=commit):
                spy = SpyTransport()
                self.assert_host_error("INVALID_COMMIT", host.open_git_source, make_binding(self.root, commit),
                                       transport=spy)
                self.assertEqual(spy.calls, [])

    def test_missing_commit_is_refused_without_reading_content(self):
        spy = SpyTransport()
        missing = "0" * len(self.c1)
        self.assert_host_error(host.COMMIT_NOT_FOUND, host.open_git_source, make_binding(self.root, missing),
                               transport=spy)
        self.assertNotIn(["cat-file", "commit", missing], spy.commands())

    def test_commit_of_another_repository_is_refused(self):
        other = self.new_repo()
        other_commit = other.commit({"scripts": {"y.py": b"Y = 2\n"}})
        self.assert_host_error(host.COMMIT_NOT_FOUND, host.open_git_source, make_binding(str(other.root), self.c1))
        self.assert_host_error(host.COMMIT_NOT_FOUND, host.open_git_source, make_binding(self.root, other_commit))

    def test_tree_or_blob_id_is_not_a_commit(self):
        for oid in (self.repo.object_id(self.c1 + "^{tree}"), self.repo.object_id(self.c1 + ":" + ALPHA)):
            with self.subTest(oid=oid):
                self.assert_host_error(host.COMMIT_NOT_A_COMMIT, host.open_git_source, make_binding(self.root, oid))

    def test_root_must_be_the_repository_top_level(self):
        self.assert_host_error(
            host.REPO_ROOT_MISMATCH, host.open_git_source, make_binding(os.path.join(self.root, "scripts"), self.c1),
        )
        plain = self.base / "plain-directory"
        plain.mkdir(exist_ok=True)
        with self.assertRaises(host.GitContextHostError) as caught:
            host.open_git_source(make_binding(str(plain), self.c1))
        self.assertTrue({f.code for f in caught.exception.findings} & {host.REPO_INVALID, host.REPO_ROOT_MISMATCH})

    def test_bare_repository_is_supported(self):
        bare = self.new_repo(bare=True)
        commit = bare.commit({"scripts": {"z.py": b"Z = 3\n"}})
        source = host.open_git_source(make_binding(str(bare.root), commit))
        result = host.assemble_git_context(make_request(commit, (make_ref("scripts/z.py"),)), source)
        self.assertEqual(result.status, ctx.PACKAGE_READY, result.evidence())
        self.assertEqual(entry(result, "scripts/z.py").text, "Z = 3\n")
        self.assertTrue(result.git_origin_verified)

    def test_unsafe_root_forms_are_refused_before_any_git(self):
        sep = os.sep
        cases = {
            "main": host.REPO_ROOT_NOT_ABSOLUTE,
            "\\\\server\\share\\repo": host.REPO_ROOT_UNSUPPORTED_FORM,
            "//server/share/repo": host.REPO_ROOT_UNSUPPORTED_FORM,
            "\\\\?\\C:\\repo": host.REPO_ROOT_UNSUPPORTED_FORM,
            "\\\\.\\PhysicalDrive0": host.REPO_ROOT_UNSUPPORTED_FORM,
            self.root + sep + ".." + sep + "main": host.REPO_ROOT_NOT_CANONICAL,
            self.root + sep + ".": host.REPO_ROOT_NOT_CANONICAL,
            self.root + sep: host.REPO_ROOT_NOT_CANONICAL,
            "": host.REPO_ROOT_INVALID,
            self.root + "\x00": host.REPO_ROOT_INVALID,
            self.root + "-missing": host.REPO_ROOT_NOT_FOUND,
            os.path.join(self.root, *UNTRACKED.split("/")): host.REPO_ROOT_NOT_FOUND,
        }
        for root, code in cases.items():
            with self.subTest(root=root):
                spy = SpyTransport()
                self.assert_host_error(code, host.open_git_source, make_binding(root, self.c1), transport=spy)
                self.assertEqual(spy.calls, [])

    def test_invalid_binding_fields_are_refused_before_any_git(self):
        cases = [
            (dict(project_id="../x"), "INVALID_ID"),
            (dict(allowed_prefixes=("../scripts",)), "PATH_NATIVE_REFUSED"),
            (dict(allowed_prefixes=()), "PREFIXES_INVALID"),
            (dict(allowed_prefixes=["scripts"]), "PREFIXES_INVALID"),
            (dict(allowed_prefixes=("scripts", "scripts")), "PREFIX_DUPLICATE"),
            (dict(max_blob_bytes=0), "INVALID_LIMIT"),
            (dict(max_blob_bytes=ctx.HARD_MAX_SOURCE_BYTES + 1), "INVALID_LIMIT"),
            (dict(max_tree_bytes=host.HARD_MAX_TREE_BYTES + 1), "INVALID_LIMIT"),
            (dict(timeout_seconds=0), "INVALID_LIMIT"),
            (dict(timeout_seconds=1.5), "INVALID_LIMIT"),
            (dict(schema="other"), "BINDING_INVALID_SCHEMA"),
        ]
        for overrides, code in cases:
            with self.subTest(overrides=overrides):
                spy = SpyTransport()
                self.assert_host_error(code, host.open_git_source, make_binding(self.root, self.c1, **overrides),
                                       transport=spy)
                self.assertEqual(spy.calls, [])
        self.assert_host_error("BINDING_INVALID_TYPE", host.open_git_source, {"repo_root": self.root})
        self.assert_host_error("TRANSPORT_INVALID", host.open_git_source, make_binding(self.root, self.c1),
                               transport="git")
        with self.assertRaises(host.GitContextHostError):
            host.GitObjectSource(object(), make_binding(self.root, self.c1), None, self.c1, None)

    def test_promisor_repository_is_refused_before_any_object_read(self):
        promisor = self.new_repo()
        commit = promisor.commit({"scripts": {"p.py": b"P = 1\n"}})
        plain_git(promisor.root, "config", "remote.origin.url", "https://example.invalid/never.git")
        plain_git(promisor.root, "config", "remote.origin.promisor", "true")
        spy = SpyTransport()
        self.assert_host_error(host.PROMISOR_REPOSITORY, host.open_git_source, make_binding(str(promisor.root), commit),
                               transport=spy)
        self.assertNotIn("cat-file", [c[0] for c in spy.commands()])

    def test_alternates_are_refused(self):
        borrower = self.new_repo()
        commit = borrower.commit({"scripts": {"b.py": b"B = 1\n"}})
        info = borrower.root / ".git" / "objects" / "info"
        info.mkdir(parents=True, exist_ok=True)
        (info / "alternates").write_text(str(self.repo.root / ".git" / "objects") + "\n", encoding="utf-8")
        spy = SpyTransport()
        self.assert_host_error(host.ALTERNATES_PRESENT, host.open_git_source, make_binding(str(borrower.root), commit),
                               transport=spy)
        self.assertNotIn("cat-file", [c[0] for c in spy.commands()])

    def test_git_failures_during_open_are_sanitized(self):
        def on(subcommand, outcome):
            return lambda argv, stdin: outcome if command(argv)[0] == subcommand else None

        real_commit = plain_git(self.root, "cat-file", "commit", self.c1)
        tampered = real_commit[:-2] + bytes([real_commit[-2] ^ 0x01]) + real_commit[-1:]
        cases = [
            (on("rev-parse", host.GitTransportResult(0, b"\xff\xfe\n")), host.GIT_OUTPUT_INVALID),
            (on("rev-parse", host.GitTransportResult(0, b"false\n/x\nsha512\n")), host.OBJECT_FORMAT_UNSUPPORTED),
            (on("rev-parse", host.GitTransportResult(128, b"")), host.REPO_INVALID),
            (on("config", host.GitTransportResult(2, b"")), host.GIT_FAILED),
            (on("rev-parse", subprocess.TimeoutExpired(["git"], 1, stderr=STDERR_MARK.encode())), host.GIT_TIMEOUT),
            (on("rev-parse", OSError(STDERR_MARK)), host.GIT_FAILED),
            (on("rev-parse", host.GitTransportResult(0, b"", output_limited=True)), host.GIT_OUTPUT_LIMIT),
            (on("rev-parse", STDERR_MARK), host.GIT_OUTPUT_INVALID),
            (lambda argv, stdin: host.GitTransportResult(0, tampered)
             if command(argv) == ["cat-file", "commit", self.c1] else None, host.COMMIT_INTEGRITY_FAILED),
        ]
        for fault, code in cases:
            with self.subTest(code=code):
                error = self.assert_host_error(code, host.open_git_source, make_binding(self.root, self.c1),
                                               transport=SpyTransport(fault))
                self.assertNotIn(STDERR_MARK, str(error))
                self.assertNotIn(self.root, str(error))


# ---------------------------------------------------------------------------
# Reading objects at the bound commit
# ---------------------------------------------------------------------------

class ReadTests(GitFixture):
    def test_reads_exact_commit_bytes_never_the_checkout(self):
        self.assertEqual((self.repo.root / ALPHA).read_bytes(), DIRTY)
        self.assertFalse((self.repo.root / TEST_ALPHA).exists())
        source, spy = self.open()
        refs = (make_ref(ALPHA), make_ref(TEST_ALPHA), make_ref(EVID, ctx.KIND_EVIDENCE, expected_sha256=sha(EVID_BYTES)))
        result = host.assemble_git_context(make_request(self.c1, refs), source)
        self.assertEqual(result.status, ctx.PACKAGE_READY, result.evidence())
        self.assertTrue(result.git_origin_verified)
        self.assertEqual(entry(result, ALPHA).text, ALPHA_V1.decode())
        self.assertEqual(entry(result, TEST_ALPHA).text, TEST_BYTES.decode())
        self.assertEqual(entry(result, EVID).verification, ctx.VERIFICATION_PINNED)
        alpha = record(result, ALPHA)
        self.assertEqual((alpha.outcome, alpha.origin), (host.READ_VERIFIED, host.ORIGIN_GIT_OBJECT))
        self.assertEqual(alpha.object_id, self.repo.object_id(self.c1 + ":" + ALPHA))
        self.assertEqual((alpha.sha256, alpha.size), (sha(ALPHA_V1), len(ALPHA_V1)))
        self.assertEqual(len(result.records), 3)
        for e in result.package.entries:
            self.assertNotIn("dirty-worktree-only", e.text)
        for call in spy.since_mark:
            self.assertIn(command(call["argv"])[0], ("cat-file",))
            for path in (ALPHA, TEST_ALPHA, EVID, "alpha.py"):
                self.assertFalse(any(path in token for token in call["argv"]))

    def test_working_tree_only_file_is_absent(self):
        source, _spy = self.open()
        result = host.assemble_git_context(make_request(self.c1, (make_ref(UNTRACKED),)), source)
        self.assertEqual((entry(result, UNTRACKED).status, entry(result, UNTRACKED).reasons),
                         (ctx.ENTRY_MISSING, (ctx.ABSENT,)))
        self.assertEqual(record(result, UNTRACKED).outcome, host.ABSENT)
        self.assertEqual(result.status, ctx.PACKAGE_BLOCKED)
        self.assertFalse(result.git_origin_verified)

    def test_absent_blob_is_missing(self):
        source, _spy = self.open()
        result = host.assemble_git_context(make_request(self.c1, (make_ref("scripts/ai/nope.py"),)), source)
        self.assertEqual(entry(result, "scripts/ai/nope.py").status, ctx.ENTRY_MISSING)
        self.assertEqual(record(result, "scripts/ai/nope.py").outcome, host.ABSENT)

    def test_bound_commit_change_changes_content_and_digests(self):
        first, _ = self.open(self.c1)
        second, _ = self.open(self.c2)
        r1 = host.assemble_git_context(make_request(self.c1, (make_ref(ALPHA), make_ref(TEST_ALPHA))), first)
        r2 = host.assemble_git_context(make_request(self.c2, (make_ref(ALPHA), make_ref(TEST_ALPHA))), second)
        self.assertEqual(entry(r2, ALPHA).text, ALPHA_V2.decode())
        changes = ctx.compare_packages(r1.package, r2.package)
        self.assertIn(ctx.MaterialChange(ctx.CHANGE_BASELINE), changes)
        self.assertIn(ctx.MaterialChange(ctx.CHANGE_CONTENT, ctx.KIND_CODE, ALPHA), changes)
        self.assertNotIn(ctx.MaterialChange(ctx.CHANGE_CONTENT, ctx.KIND_TEST, TEST_ALPHA), changes)
        self.assertNotEqual(r1.package.package_digest, r2.package.package_digest)
        self.assertNotEqual(r1.result_digest, r2.result_digest)
        self.assertNotEqual(first.binding_digest, second.binding_digest)
        self.assertNotEqual(record(r1, ALPHA).object_id, record(r2, ALPHA).object_id)

    def test_host_pin_is_checked_by_the_engine(self):
        source, _ = self.open()
        wrong = host.assemble_git_context(make_request(self.c1, (make_ref(ALPHA, expected_sha256=sha(ALPHA_V2)),)), source)
        self.assertEqual((entry(wrong, ALPHA).status, entry(wrong, ALPHA).reasons),
                         (ctx.ENTRY_BLOCKED, (ctx.DIGEST_MISMATCH,)))
        self.assertEqual(wrong.status, ctx.PACKAGE_BLOCKED)
        self.assertFalse(wrong.git_origin_verified)
        right = host.assemble_git_context(make_request(self.c1, (make_ref(ALPHA, expected_sha256=sha(ALPHA_V1)),)), source)
        self.assertEqual(entry(right, ALPHA).verification, ctx.VERIFICATION_PINNED)
        self.assertEqual(right.status, ctx.PACKAGE_READY)

    def test_request_not_bound_to_the_host_binding_is_refused_without_reads(self):
        source, spy = self.open()
        cases = [
            (make_request(self.c2, (make_ref(ALPHA),)), host.BASELINE_NOT_BOUND),
            (make_request(self.c1, (make_ref(ALPHA),), project_id="other-project"), host.PROJECT_NOT_BOUND),
        ]
        for request, code in cases:
            with self.subTest(code=code):
                result = host.assemble_git_context(request, source)
                self.assertEqual(result.status, ctx.PACKAGE_REFUSED)
                self.assertIn(code, [f.code for f in result.findings])
                self.assertEqual(result.records, ())
                self.assertFalse(result.git_origin_verified)
                self.assertTrue(host.result_intact(result))
        self.assertEqual(spy.since_mark, [])
        self.assertEqual(host.assemble_git_context(make_request(self.c1, (make_ref(ALPHA),)), "source").status,
                         ctx.PACKAGE_REFUSED)
        self.assertEqual(host.assemble_git_context("request", source).status, ctx.PACKAGE_REFUSED)

    def test_trees_symlinks_gitlinks_and_aliases_are_refused_without_reading_content(self):
        cases = {
            "scripts/ai/pkg": host.NOT_A_BLOB,
            "scripts/ai/link.py": host.SYMLINK_REFUSED,
            "scripts/ai/linkdir/mod.py": host.SYMLINK_REFUSED,
            "scripts/ai/vendor": host.GITLINK_REFUSED,
            "scripts/ai/vendor/README.md": host.GITLINK_REFUSED,
            "scripts/ai/alpha.py/x.py": host.PARENT_NOT_TREE,
            "scripts/ai/case.py": host.AMBIGUOUS_ENTRY,
            "scripts/ai/Case.py": host.AMBIGUOUS_ENTRY,
            "scripts/ai/dotted.py": host.AMBIGUOUS_ENTRY,
        }
        for path, code in cases.items():
            with self.subTest(path=path):
                source, spy = self.open(self.c3)
                result = host.assemble_git_context(make_request(self.c3, (make_ref(path),)), source)
                e = entry(result, path)
                self.assertEqual((e.status, e.reasons), (ctx.ENTRY_UNKNOWN, (ctx.SOURCE_ERROR,)))
                self.assertIsNone(e.text)
                self.assertEqual(record(result, path).outcome, code)
                self.assertIsNone(record(result, path).object_id)
                self.assertEqual(result.status, ctx.PACKAGE_BLOCKED)
                self.assertNotIn(["cat-file", "blob"], [c[:2] for c in spy.commands(spy.since_mark)])
        source, _ = self.open(self.c3)
        control = host.assemble_git_context(make_request(self.c3, (make_ref("scripts/ai/pkg/mod.py"),)), source)
        self.assertEqual(control.status, ctx.PACKAGE_READY)
        self.assertTrue(control.git_origin_verified)

    def test_option_like_names_never_reach_git_argv(self):
        source, spy = self.open()
        for path in ("scripts/-n.py", "scripts/--output=x.py", "scripts/--upload-pack=evil"):
            with self.subTest(path=path):
                result = host.assemble_git_context(make_request(self.c1, (make_ref(path),)), source)
                if result.status != ctx.PACKAGE_REFUSED:
                    self.assertEqual(entry(result, path).status, ctx.ENTRY_MISSING)
                    self.assertEqual(record(result, path).outcome, host.ABSENT)
                for call in spy.since_mark:
                    self.assertFalse(any(path.split("/")[-1] in token for token in call["argv"]))

    def test_sensitive_versioned_blobs_are_never_fetched(self):
        source, spy = self.open(allowed_prefixes=("scripts", "secrets"))
        refs = (make_ref("secrets/keys.txt"), make_ref("scripts/ai/id_rsa"), make_ref("scripts/ai/app.pem"))
        result = host.assemble_git_context(make_request(self.c1, refs), source)
        for ref in refs:
            e = entry(result, ref.path)
            self.assertFalse(e.selected)
            self.assertIn(ctx.SENSITIVE_ORIGIN, e.reasons)
        self.assertEqual(result.records, ())
        # Even handed over directly (bypassing the engine), nothing is read.
        for path in (".env", "secrets/keys.txt", "scripts/ai/id_rsa", "scripts/_evidence/run.json"):
            with self.subTest(path=path):
                response, rec = source.read(admitted(path, self.c1))
                self.assertIsNone(response)
                self.assertEqual(rec.outcome, host.SENSITIVE_ORIGIN)
                with self.assertRaises(host.GitSourceRefusal) as caught:
                    source(admitted(path, self.c1))
                self.assertEqual(str(caught.exception), host.SENSITIVE_ORIGIN)
        self.assertEqual(spy.since_mark, [])
        self.assertNotIn(SENSITIVE_MARK, json.dumps(result.evidence()))

    def test_reference_outside_host_scope_is_refused_before_git(self):
        source, spy = self.open()
        result = host.assemble_git_context(make_request(self.c1, (make_ref(OUTSIDE),)), source)
        e = entry(result, OUTSIDE)
        self.assertEqual((e.status, e.reasons), (ctx.ENTRY_UNKNOWN, (ctx.SOURCE_ERROR,)))
        self.assertEqual(record(result, OUTSIDE).outcome, host.OUT_OF_HOST_SCOPE)
        self.assertEqual(result.status, ctx.PACKAGE_BLOCKED)
        self.assertEqual(spy.since_mark, [])

    def test_inadmissible_references_are_refused_before_git(self):
        bad_paths = (
            "../x.py", "scripts/../x.py", "/etc/hosts", "C:\\Windows\\win.ini", "C:x.py", "\\\\server\\share\\x.py",
            "//server/share/x.py", "\\\\?\\C:\\x.py", "\\\\.\\PhysicalDrive0", "scripts\\ai\\alpha.py",
            ".git/config", "scripts/alpha.py:stream", "~/alpha.py", "scripts/*.py", "CON", "scripts/nul.txt",
            "scripts/COM1", "scripts/alpha.py.", "scripts/PROGRA~1/alpha.py", "scripts/\u00f1.py", "",
        )
        source, spy = self.open()
        for path in bad_paths:
            with self.subTest(path=path):
                result = host.assemble_git_context(make_request(self.c1, (make_ref(path, ctx.KIND_CODE),)), source)
                self.assertEqual(result.status, ctx.PACKAGE_REFUSED)
                response, rec = source.read(admitted(path, self.c1))
                self.assertIsNone(response)
                self.assertEqual((rec.outcome, rec.path, rec.revision), (host.REF_NOT_ADMISSIBLE, None, None))
        cases = [
            ("not a ref", host.REF_INVALID),
            (admitted(ALPHA, "HEAD"), host.REF_NOT_ADMISSIBLE),
            (admitted(ALPHA, self.c1, kind="SECRET_STORE"), host.REF_INVALID),
            (admitted(ALPHA, self.c2), host.REVISION_NOT_BOUND),
            (admitted(ALPHA, self.c1, project_id="other-project"), host.PROJECT_MISMATCH),
            (ctx.AdmittedRef(PROJECT, ALPHA, ctx.KIND_CODE, self.c1, max_source_bytes=0), host.REF_NOT_ADMISSIBLE),
        ]
        for ref, code in cases:
            with self.subTest(code=code):
                response, rec = source.read(ref)
                self.assertIsNone(response)
                self.assertEqual(rec.outcome, code)
        self.assertEqual(spy.since_mark, [])

    def test_oversize_blob_and_tree_are_refused_before_their_content_is_read(self):
        source, spy = self.open(max_blob_bytes=1024)
        big_oid = self.repo.object_id(self.c1 + ":" + BIG)
        result = host.assemble_git_context(make_request(self.c1, (make_ref(BIG), make_ref(ALPHA))), source)
        self.assertEqual(record(result, BIG).outcome, host.BLOB_OVERSIZE)
        self.assertEqual(entry(result, BIG).status, ctx.ENTRY_UNKNOWN)
        self.assertEqual(entry(result, ALPHA).status, ctx.ENTRY_COMPLETE)
        commands = spy.commands(spy.since_mark)
        self.assertNotIn(["cat-file", "blob", big_oid], commands)
        self.assertIn(["cat-file", "blob", self.repo.object_id(self.c1 + ":" + ALPHA)], commands)
        source, spy = self.open(max_tree_bytes=16)
        result = host.assemble_git_context(make_request(self.c1, (make_ref(ALPHA),)), source)
        self.assertEqual(record(result, ALPHA).outcome, host.TREE_OVERSIZE)
        self.assertNotIn("tree", [c[1] for c in spy.commands(spy.since_mark)])

    def test_non_utf8_blob_is_blocked_by_the_engine(self):
        source, _ = self.open()
        result = host.assemble_git_context(make_request(self.c1, (make_ref(LATIN1),)), source)
        self.assertEqual((entry(result, LATIN1).status, entry(result, LATIN1).reasons),
                         (ctx.ENTRY_BLOCKED, (ctx.INVALID_UTF8,)))
        self.assertEqual(record(result, LATIN1).outcome, host.READ_VERIFIED)
        self.assertFalse(result.git_origin_verified)

    def test_executable_regular_blob_is_read(self):
        source, _ = self.open()
        result = host.assemble_git_context(make_request(self.c1, (make_ref("scripts/ai/tool.py"),)), source)
        self.assertEqual(result.status, ctx.PACKAGE_READY)

    def test_transport_faults_are_sanitized_and_block(self):
        tampered_alpha = ALPHA_V1[:-2] + b"X" + ALPHA_V1[-1:]

        def blob_read(outcome):
            return lambda argv, stdin: outcome if command(argv)[:2] == ["cat-file", "blob"] else None

        def header(outcome):
            return lambda argv, stdin: outcome if command(argv)[:2] == ["cat-file", host._BATCH_CHECK_FORMAT] else None

        cases = [
            (blob_read(subprocess.TimeoutExpired(["git"], 1, output=STDERR_MARK.encode(), stderr=STDERR_MARK.encode())),
             host.GIT_TIMEOUT),
            (blob_read(host.GitTransportResult(128, b"")), host.GIT_FAILED),
            (blob_read(OSError(STDERR_MARK)), host.GIT_FAILED),
            (blob_read(host.GitTransportResult(0, b"", output_limited=True)), host.GIT_OUTPUT_LIMIT),
            (blob_read(host.GitTransportResult(0, tampered_alpha)), host.OBJECT_INTEGRITY_FAILED),
            (blob_read(host.GitTransportResult(0, ALPHA_V1 + b"extra")), host.GIT_OUTPUT_LIMIT),
            (blob_read(STDERR_MARK), host.GIT_OUTPUT_INVALID),
            (header(host.GitTransportResult(0, b"\xff\xfe garbage\n")), host.GIT_OUTPUT_INVALID),
            (header(host.GitTransportResult(0, b"blob 1 2\n")), host.GIT_OUTPUT_INVALID),
        ]
        for fault, code in cases:
            with self.subTest(code=code):
                source, spy = self.open()
                spy.fault = fault
                result = host.assemble_git_context(make_request(self.c1, (make_ref(ALPHA),)), source)
                e = entry(result, ALPHA)
                self.assertEqual((e.status, e.reasons), (ctx.ENTRY_UNKNOWN, (ctx.SOURCE_ERROR,)))
                self.assertEqual(record(result, ALPHA).outcome, code)
                self.assertEqual(result.status, ctx.PACKAGE_BLOCKED)
                self.assertFalse(result.git_origin_verified)
                dumped = repr(result) + json.dumps(result.evidence())
                self.assertNotIn(STDERR_MARK, dumped)
                self.assertNotIn("alpha-v1-committed", dumped)

    def test_reads_write_nothing_to_the_repository(self):
        before = snapshot(self.repo.root)
        for commit, paths in ((self.c1, (ALPHA, TEST_ALPHA, LATIN1, UNTRACKED)), (self.c3, ("scripts/ai/pkg/mod.py",))):
            source, _ = self.open(commit)
            host.assemble_git_context(make_request(commit, tuple(make_ref(p) for p in paths)), source)
        for path in ("scripts/ai/link.py", "scripts/ai/vendor"):
            source, _ = self.open(self.c3)
            host.assemble_git_context(make_request(self.c3, (make_ref(path),)), source)
        self.assertEqual(snapshot(self.repo.root), before)


# ---------------------------------------------------------------------------
# Execution worktree identity (WOF-05C-FIX1)
# ---------------------------------------------------------------------------

WT_SPEC = {"src": {"a.py": b"A = 1\n"}}
WT_SPEC_2 = {"src": {"a.py": b"A = 2\n"}}


class ExecutionWorktreeTests(GitFixture):
    def family(self, *, bare=False) -> tuple:
        """(repository, c1, c2, linked worktree at c1). The main checkout of
        a non-bare repository stays unborn (commits are plumbing only)."""
        repo = self.new_repo(bare=bare)
        c1 = repo.commit(WT_SPEC)
        c2 = repo.commit(WT_SPEC_2, parent=c1, message="second")
        worktree = self.base / f"wt-{type(self)._counter}"
        plain_git(repo.root, "worktree", "add", "-q", "--detach", str(worktree), c1)
        return repo, c1, c2, str(worktree)

    def verify(self, binding, worktrees, fault=None) -> tuple:
        spy = SpyTransport(fault)
        return host.verify_execution_worktrees(binding, worktrees, transport=spy), spy

    @staticmethod
    def codes(findings) -> list:
        return [f.code for f in findings]

    def test_worktrees_of_the_bound_repository_at_the_bound_commit_verify_read_only(self):
        repo, c1, _, worktree = self.family()
        plain_git(repo.root, "checkout", "-q", "--detach", c1)
        root = str(repo.root)
        before = (snapshot(repo.root), snapshot(Path(worktree)))
        findings, spy = self.verify(make_binding(root, c1), (root, worktree))
        self.assertEqual(findings, ())
        self.assertEqual((snapshot(repo.root), snapshot(Path(worktree))), before)
        self.assertTrue(spy.calls)
        for call in spy.calls:
            argv = call["argv"]
            self.assertIn(argv[:3], (("git", "-C", root), ("git", "-C", worktree)))
            for entry_ in runner_git.HARDENING_CONFIG:
                self.assertIn(entry_, argv)
            self.assertIn("protocol.allow=never", argv)
            self.assertEqual(command(argv)[0], "rev-parse")
            for name, value in host.GIT_ENV_OVERRIDES.items():
                self.assertEqual(call["env"][name], value)
        # An inherited GIT_DIR / GIT_WORK_TREE cannot redirect the probe.
        other = self.new_repo()
        hostile = {"GIT_DIR": str(other.root / ".git"), "GIT_WORK_TREE": str(other.root)}
        with mock.patch.dict(os.environ, hostile):
            findings, spy = self.verify(make_binding(root, c1), (worktree,))
        self.assertEqual(findings, ())
        self.assertTrue(all(not name.upper().startswith("GIT_") or name in host.GIT_ENV_OVERRIDES
                            for call in spy.calls for name in call["env"]))
        # Linked worktree of a bare repository: same family, verified; the
        # bare Git dir itself is never an execution worktree.
        bare, b1, _, bare_worktree = self.family(bare=True)
        findings, _ = self.verify(make_binding(str(bare.root), b1), (bare_worktree, str(bare.root)))
        self.assertEqual([(f.code, f.field) for f in findings], [(host.WORKTREE_BARE, "worktrees[1]")])

    def test_moved_or_unborn_head_is_refused_while_the_original_binding_stays_valid(self):
        repo, c1, c2, worktree = self.family()
        binding = make_binding(str(repo.root), c1)
        plain_git(Path(worktree), "checkout", "-q", "--detach", c2)
        host.open_git_source(binding)  # the bytes at c1 still verify
        findings, _ = self.verify(binding, (worktree,))
        self.assertEqual(self.codes(findings), [host.WORKTREE_HEAD_MISMATCH])
        # The main checkout was never born.
        findings, _ = self.verify(binding, (str(repo.root),))
        self.assertEqual(self.codes(findings), [host.WORKTREE_HEAD_UNRESOLVED])
        plain_git(Path(worktree), "checkout", "-q", "--detach", c1)
        self.assertEqual(self.verify(binding, (worktree,))[0], ())

    def test_unrelated_copied_nested_and_aliased_roots_are_refused_even_at_the_same_commit(self):
        repo, c1, _, worktree = self.family()
        binding = make_binding(str(repo.root), c1)
        # Same tree, message, author and dates: the SAME commit id in an
        # unrelated repository, checked out at it.
        other = self.new_repo()
        self.assertEqual(other.commit(WT_SPEC), c1)
        plain_git(other.root, "checkout", "-q", "--detach", c1)
        copy = self.base / f"copy-{type(self)._counter}"
        shutil.copytree(worktree, copy)
        plain_dir = self.base / f"plain-{type(self)._counter}"
        plain_dir.mkdir()
        cases = (
            (str(other.root), (host.WORKTREE_FOREIGN_REPOSITORY,)),
            # A copied linked worktree keeps a `.git` file pointing at the
            # original's admin dir (same common dir, same HEAD): refused.
            (str(copy), (host.WORKTREE_NOT_REGISTERED,)),
            (str(Path(worktree) / "src"), (host.WORKTREE_ROOT_MISMATCH,)),
            (str(plain_dir), (host.WORKTREE_NOT_A_REPOSITORY, host.WORKTREE_ROOT_MISMATCH)),
            (str(self.base / "missing"), (host.WORKTREE_ROOT_NOT_FOUND,)),
            (worktree + os.sep, (host.WORKTREE_ROOT_NOT_CANONICAL,)),
            (os.path.join(worktree, "src", ".."), (host.WORKTREE_ROOT_INVALID,)),
            ("relative/worktree", (host.WORKTREE_ROOT_INVALID,)),
            (None, (host.WORKTREE_ROOT_INVALID,)),
        )
        for candidate, expected in cases:
            with self.subTest(candidate=candidate):
                findings, _ = self.verify(binding, (candidate,))
                self.assertEqual(len(findings), 1)
                self.assertIn(findings[0].code, expected)
                self.assertNotIn(str(self.base), repr(findings))
        self.assertEqual(self.verify(binding, (worktree,))[0], ())

    def test_transport_faults_are_typed_sanitized_and_start_nothing_for_bad_input(self):
        repo, c1, c2, worktree = self.family()
        binding = make_binding(str(repo.root), c1)

        def on(token, outcome):
            return lambda argv, stdin: outcome if token in argv else None

        cases = (
            (on("--verify", subprocess.TimeoutExpired("git", 1)), host.GIT_TIMEOUT, "worktrees[0]"),
            (on("--verify", host.GitTransportResult(1, b"")), host.WORKTREE_HEAD_UNRESOLVED, "worktrees[0]"),
            (on("--verify", host.GitTransportResult(0, b"not-a-commit\n")), host.GIT_OUTPUT_INVALID, "worktrees[0]"),
            (on("--verify", host.GitTransportResult(0, (c2 + "\n").encode("ascii"))), host.WORKTREE_HEAD_MISMATCH,
             "worktrees[0]"),
            (on("--git-common-dir", RuntimeError(STDERR_MARK)), host.GIT_FAILED, "repo_root"),
            (on("--show-toplevel", host.GitTransportResult(0, b"", output_limited=True)), host.GIT_OUTPUT_LIMIT,
             "repo_root"),
        )
        for fault, code, field_name in cases:
            with self.subTest(code=code):
                findings, _ = self.verify(binding, (worktree,), fault)
                self.assertEqual([(f.code, f.field) for f in findings], [(code, field_name)])
                self.assertNotIn(STDERR_MARK, repr(findings))
        for bad_binding, worktrees, code in (
            (binding, [worktree], host.WORKTREES_INVALID),
            (binding, (), host.WORKTREES_INVALID),
            (dataclasses.replace(binding, commit="HEAD"), (worktree,), "INVALID_COMMIT"),
            ("binding", (worktree,), "BINDING_INVALID_TYPE"),
        ):
            with self.subTest(code=code):
                findings, spy = self.verify(bad_binding, worktrees)
                self.assertIn(code, self.codes(findings))
                self.assertEqual(spy.calls, [])
        self.assertIn("TRANSPORT_INVALID",
                      self.codes(host.verify_execution_worktrees(binding, (worktree,), transport="git")))


class SubprocessTransportTests(unittest.TestCase):
    def test_output_is_capped_and_stderr_is_never_captured(self):
        env = dict(FIXTURE_ENV)
        limited = host.subprocess_transport(("git", "--version"), env=env, stdin=b"", timeout=60, max_output=3)
        self.assertTrue(limited.output_limited)
        self.assertLessEqual(len(limited.stdout), 3)
        full = host.subprocess_transport(("git", "--version"), env=env, stdin=b"", timeout=60, max_output=4096)
        self.assertFalse(full.output_limited)
        self.assertTrue(full.stdout.startswith(b"git version"))
        self.assertEqual(full.returncode, 0)
        noisy = host.subprocess_transport(
            (sys.executable, "-c", "import sys; sys.stderr.write('E' * 4096); sys.stdout.write(sys.stdin.read())"),
            env=env, stdin=b"echo", timeout=60, max_output=64,
        )
        self.assertEqual(noisy.stdout, b"echo")
        self.assertNotIn("stderr", {f.name for f in dataclasses.fields(host.GitTransportResult)})

    def test_timeout_kills_the_process(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            host.subprocess_transport(
                (sys.executable, "-c", "import time; time.sleep(60)"), env=dict(FIXTURE_ENV), stdin=b"", timeout=1,
                max_output=64,
            )


# ---------------------------------------------------------------------------
# Normative sources: host-injected only
# ---------------------------------------------------------------------------

def normative_set(*documents, approval_id="fab-approval-1") -> host.ApprovedNormativeSources:
    return host.ApprovedNormativeSources(approval_id=approval_id, documents=tuple(documents))


def norm_doc(path=NORM, revision=NORM_REVISION, data=NORM_BYTES, pin=None) -> host.ApprovedNormativeDocument:
    return host.ApprovedNormativeDocument(path=path, revision=revision, sha256=pin or sha(data), data=data)


def norm_ref(revision=NORM_REVISION, **overrides) -> ctx.ContextRef:
    base = dict(expected_sha256=sha(NORM_BYTES), revision=revision)
    base.update(overrides)
    return make_ref(NORM, ctx.KIND_NORMATIVE, **base)


class NormativeSourceTests(GitFixture):
    def test_without_injected_sources_normative_is_explicitly_absent(self):
        source, spy = self.open()
        result = host.assemble_git_context(make_request(self.c1, (norm_ref(),)), source)
        self.assertEqual((entry(result, NORM).status, entry(result, NORM).reasons), (ctx.ENTRY_MISSING, (ctx.ABSENT,)))
        self.assertEqual(record(result, NORM).outcome, host.NORMATIVE_NOT_CONFIGURED)
        self.assertEqual(result.status, ctx.PACKAGE_BLOCKED)
        self.assertEqual(spy.since_mark, [])

    def test_injected_approved_sources_are_served_and_pinned(self):
        source, spy = self.open(normative=normative_set(norm_doc()))
        result = host.assemble_git_context(make_request(self.c1, (norm_ref(), make_ref(ALPHA))), source)
        self.assertEqual(result.status, ctx.PACKAGE_READY, result.evidence())
        self.assertEqual(entry(result, NORM).verification, ctx.VERIFICATION_PINNED)
        self.assertEqual((record(result, NORM).outcome, record(result, NORM).origin),
                         (host.NORMATIVE_SERVED, host.ORIGIN_HOST_NORMATIVE))
        self.assertTrue(result.git_origin_verified)
        self.assertTrue(all("FAB-004" not in token for call in spy.since_mark for token in call["argv"]))
        other = host.assemble_git_context(make_request(self.c1, (norm_ref(revision="3" * 40),)), source)
        self.assertEqual(entry(other, NORM).status, ctx.ENTRY_MISSING)
        self.assertEqual(record(other, NORM).outcome, host.NORMATIVE_NOT_APPROVED)
        only_normative = host.assemble_git_context(make_request(self.c1, (norm_ref(),)), source)
        self.assertEqual(only_normative.status, ctx.PACKAGE_READY)
        self.assertFalse(only_normative.git_origin_verified)

    def test_invalid_injected_sources_are_refused_before_any_git(self):
        cases = [
            ({"governance/FAB-004.md": NORM_BYTES}, "NORMATIVE_SOURCES_INVALID"),
            (normative_set(norm_doc(pin=sha(b"other"))), "NORMATIVE_DOCUMENT_PIN_MISMATCH"),
            (normative_set(norm_doc(revision="HEAD")), "NORMATIVE_DOCUMENT_INVALID"),
            (normative_set(norm_doc(path="secrets/fab.md")), "NORMATIVE_DOCUMENT_SENSITIVE"),
            (normative_set(norm_doc(), norm_doc()), "NORMATIVE_DOCUMENT_DUPLICATE"),
            (normative_set(), "NORMATIVE_SOURCES_INVALID"),
            (normative_set(norm_doc(), approval_id="../x"), "INVALID_ID"),
        ]
        for normative, code in cases:
            with self.subTest(code=code):
                spy = SpyTransport()
                self.assert_host_error(code, host.open_git_source, make_binding(self.root, self.c1),
                                       normative_sources=normative, transport=spy)
                self.assertEqual(spy.calls, [])


# ---------------------------------------------------------------------------
# Evidence, attestation and external projection
# ---------------------------------------------------------------------------

class EvidenceAndProjectionTests(GitFixture):
    def ready_result(self):
        source, _ = self.open()
        return host.assemble_git_context(make_request(self.c1, (make_ref(ALPHA), make_ref(TEST_ALPHA))), source)

    def test_evidence_is_metadata_only_and_flags_are_fixed(self):
        source, _ = self.open()
        result = host.assemble_git_context(
            make_request(self.c1, (make_ref(ALPHA), make_ref(LEAKY), make_ref(LATIN1, required=False))), source,
        )
        self.assertEqual(entry(result, LEAKY).reasons, (ctx.SENSITIVE_CONTENT,))
        dumped = json.dumps(result.evidence())
        for forbidden in ("alpha-v1-committed", SYNTH_PROVIDER_KEY, "name = ", self.root, self.base.name):
            self.assertNotIn(forbidden, dumped)
        self.assertNotIn(SYNTH_PROVIDER_KEY, repr(result))
        evidence = result.evidence()
        for flag in ("authorizes_execution", "grants_permissions", "external_export_authorized",
                     "durable_state_written", "production_context_complete"):
            self.assertIs(evidence[flag], False)
            self.assertIs(getattr(result, flag), False)
        self.assertEqual(evidence["marker"], host.GIT_CONTEXT_MARKER)
        self.assertEqual(evidence["package"]["package_digest"], result.package.package_digest)
        with self.assertRaises(TypeError):
            dataclasses.replace(result, authorizes_execution=True)

    def test_result_attestation_cannot_be_forged(self):
        result = self.ready_result()
        self.assertTrue(result.git_origin_verified)
        self.assertTrue(host.result_intact(result))
        forged_records = tuple(dataclasses.replace(r, sha256=sha(b"other")) for r in result.records)
        for forged in (
            dataclasses.replace(result, git_origin_verified=False),
            dataclasses.replace(result, status=ctx.PACKAGE_PARTIAL),
            dataclasses.replace(result, records=forged_records),
            dataclasses.replace(result, records=()),
            dataclasses.replace(result, result_digest="0" * 64),
        ):
            self.assertFalse(host.result_intact(forged))
        unverified = host.assemble_git_context(make_request(self.c1, (make_ref(LATIN1),)), self.open()[0])
        self.assertFalse(dataclasses.replace(unverified, git_origin_verified=True) == unverified)
        self.assertFalse(host.result_intact(dataclasses.replace(unverified, git_origin_verified=True)))

    def test_external_projection_is_closed_by_default(self):
        result = self.ready_result()
        with self.assertRaises(wof.WofAuthorityError):
            host.project_git_context_for_external(result)
        with self.assertRaises(wof.WofAuthorityError):
            ctx.project_for_external_inference(result.package)
        policy = ctx.ExternalProjectionPolicy(
            allow_external=True, destination="external-test", package_digest=result.package.package_digest,
            allowed_kinds=(ctx.KIND_CODE,), max_total_bytes=100_000,
        )
        projection = host.project_git_context_for_external(result, policy)
        self.assertEqual([path for _kind, path, _digest in projection.included], [ALPHA])
        self.assertIs(projection.external_export_authorized, False)
        with self.assertRaises(wof.WofValidationError):
            host.project_git_context_for_external(dataclasses.replace(result, git_origin_verified=False), policy)
        normative_only_source, _ = self.open(normative=normative_set(norm_doc()))
        normative_only = host.assemble_git_context(make_request(self.c1, (norm_ref(),)), normative_only_source)
        normative_policy = dataclasses.replace(
            policy, package_digest=normative_only.package.package_digest, allowed_kinds=(ctx.KIND_NORMATIVE,),
        )
        with self.assertRaises(wof.WofAuthorityError):
            host.project_git_context_for_external(normative_only, normative_policy)


# ---------------------------------------------------------------------------
# Integration with real WOF-01A drafts
# ---------------------------------------------------------------------------

class WofDraftIntegrationTests(GitFixture):
    def test_real_draft_refs_are_read_from_the_bound_commit(self):
        draft = make_draft((ALPHA, TEST_ALPHA), self.c1)
        self.assertEqual(wof.validate_draft(draft).status, wof.STATUS_VALID)
        request = ctx.request_from_draft(
            draft, request_id="ctx-02b-draft", project_id=PROJECT, allowed_prefixes=("scripts",),
            max_ref_bytes=65_536, max_total_bytes=1_000_000,
        )
        source, _ = self.open()
        result = host.assemble_git_context(request, source)
        self.assertEqual(result.status, ctx.PACKAGE_READY, result.evidence())
        self.assertTrue(result.git_origin_verified)
        self.assertEqual(result.package.draft_digest, wof.draft_digest(draft))
        self.assertEqual({e.path: e.kind for e in result.package.entries},
                         {ALPHA: ctx.KIND_CODE, TEST_ALPHA: ctx.KIND_TEST})
        self.assertEqual(entry(result, ALPHA).text, ALPHA_V1.decode())
        self.assertTrue(ctx.verify_reproducible(result.package, request, source))

    def test_draft_proposed_sensitive_or_out_of_scope_refs_are_not_read(self):
        draft = make_draft((".env", OUTSIDE, ALPHA), self.c1)
        self.assertEqual(wof.validate_draft(draft).status, wof.STATUS_VALID)
        request = ctx.request_from_draft(
            draft, request_id="ctx-02b-draft", project_id=PROJECT, allowed_prefixes=("scripts",),
            max_ref_bytes=65_536, max_total_bytes=1_000_000, draft_refs_required=False,
        )
        source, _ = self.open()
        result = host.assemble_git_context(request, source)
        self.assertEqual([r.path for r in result.records], [ALPHA])
        self.assertFalse(entry(result, ".env").selected)
        self.assertFalse(entry(result, OUTSIDE).selected)
        self.assertEqual(entry(result, ALPHA).status, ctx.ENTRY_COMPLETE)
        self.assertNotIn(SENSITIVE_MARK, json.dumps(result.evidence()))

    def test_draft_on_another_baseline_is_refused(self):
        draft = make_draft((ALPHA,), self.c2)
        request = ctx.request_from_draft(
            draft, request_id="ctx-02b-draft", project_id=PROJECT, allowed_prefixes=("scripts",),
            max_ref_bytes=65_536, max_total_bytes=1_000_000,
        )
        source, spy = self.open()
        result = host.assemble_git_context(request, source)
        self.assertEqual(result.status, ctx.PACKAGE_REFUSED)
        self.assertIn(host.BASELINE_NOT_BOUND, [f.code for f in result.findings])
        self.assertEqual(spy.since_mark, [])


if __name__ == "__main__":
    unittest.main()
