"""FAB-WOF-02B: host-bound, verifiable Git object source for the WOF JIT
context engine (`fabric_wof_context`) - read-only, bounded, fail-closed,
NON-AUTHORITATIVE.

Answers ONE question: for a context request the pure engine already
validated, which bytes does the HOST-AUTHORIZED repository hold for each
admitted reference AT THE HOST-BOUND COMMIT, and can that origin be proven?
It is a content source plugged into `fabric_wof_context.assemble_context`,
not a second contract, packager or indexer: selection, limits, pins, UTF-8,
character and secret checks, ordering, digests and the external projection
stay in the engine.

Authority model
---------------
* The HOST builds `GitHostBinding`: project id, canonical absolute repository
  root, full commit id (never a ref, short id or revision expression),
  repository allowlist and limits. The model never names a repository, a
  baseline or a path the engine did not admit; a draft can still only
  PROPOSE references through `fabric_wof_context.request_from_draft`.
* `open_git_source` verifies the binding before anything is read: the root
  is lexically safe (absolute, no UNC/device/`\\\\?\\` form, no `.`/`..`),
  canonical on disk (equal to its realpath: no symlink, junction or 8.3
  alias anywhere), it IS the repository top level (or the bare Git dir) - a
  subdirectory or a parent repository is refused -, its object format is
  sha1/sha256 and matches the commit length, it is not a promisor/partial
  clone (lazy fetch would be network), it has no alternates (objects from
  another store), and the commit object exists, is a commit and hashes to
  its own id.
* Requests whose project or baseline differ from the binding are REFUSED by
  `assemble_git_context` before the engine runs.
* Approved external normative sources (FAB-001..004 texts are not in this
  repository) enter ONLY as a host-built `ApprovedNormativeSources` object:
  every document is validated (path, revision, size, sha256 over its bytes)
  when the source is opened. Without it, a NORMATIVE_SOURCE reference is
  explicitly absent (MISSING); nothing is resolved, guessed or read from
  disk or Git for it.

How a repository reference is read
-----------------------------------
Defense in depth before any Git call: the engine's own reference rule
(`_path_key`: WOF-01A path rules + FCP-9B-01 lexical identity) and its
sensitive-origin policy (`_sensitive_origin`) are re-applied, then the host
allowlist (`cf.encloses`) and the bound commit. Refused references never
reach Git, so a versioned `.env` or `secrets/...` blob is never read.

Then only Git OBJECTS are read - never the checkout, the index or a dirty
file: the bound commit's root tree is walked one component at a time
(`cat-file`, raw tree parsing, exact byte name match; no pathspec, no
revision syntax, no request text in any argv - only hex object ids). A tree
(`NOT_A_BLOB`), symlink (`SYMLINK_REFUSED`, also as an intermediate
component), gitlink/submodule (`GITLINK_REFUSED`), blob used as a directory
(`PARENT_NOT_TREE`), unknown mode or a case/trailing-dot alias of the name
in the same tree (`AMBIGUOUS_ENTRY`) is refused. For each object the type
and size are asked first (`cat-file --batch-check`, oid on stdin); an
over-limit blob or tree is refused before its content is read; the content
is read with an output cap equal to the announced size and its Git object id
is recomputed (`<type> <size>\\0<data>` with the repository's hash), so the
commit -> tree -> ... -> blob chain is verified by content, not trusted.

Git hardening (reused, not reimplemented)
-----------------------------------------
Every argv is `runner_git.git_command` (fsmonitor off, hooks path that can
never exist, no signing, no ext-diff/textconv), plus `--no-replace-objects`
and `protocol.*.allow=never` for every transport. No content filter can run:
`cat-file <type>` without `--filters`/`--textconv` never applies one, so
`runner_git.run`'s worktree filter preflight (which would list the checkout)
is deliberately not used. The child environment drops every inherited
`GIT_*` variable (GIT_DIR, GIT_OBJECT_DIRECTORY, GIT_ALTERNATE_OBJECT_
DIRECTORIES, GIT_CONFIG_* ...) and sets GIT_NO_LAZY_FETCH=1,
GIT_NO_REPLACE_OBJECTS=1, GIT_OPTIONAL_LOCKS=0, GIT_TERMINAL_PROMPT=0,
GIT_CONFIG_NOSYSTEM=1 and GIT_ATTR_NOSYSTEM=1. The transport has no shell,
discards stderr (never stored, never returned), caps stdout and enforces a
timeout; `subprocess_transport` is the default and the only bundled one.
Only `rev-parse`, `config` (read) and `cat-file` are ever run: nothing is
fetched, checked out, materialized or written.

Outputs
-------
`SourceRecord` per reference handed over (path/kind/revision only when
admissible, outcome code, origin, object id, size, content sha256 - never
content, stderr or raw refused input). `GitContextResult` wraps the engine
package with the records, the binding digest and an HONEST
`git_origin_verified`: True only when at least one repository entry was
included and every included repository entry has a READ_VERIFIED record at
the bound commit whose sha256 equals the entry's source sha256. An included
entry without such proof turns the result BLOCKED (GIT_ORIGIN_UNVERIFIED).
The engine package keeps its own constant `git_origin_verified=False`: that
flag means "the engine checked no Git object", which stays true.
`production_context_complete`, `authorizes_execution`, `grants_permissions`,
`external_export_authorized` and `durable_state_written` are constant False.
External projection stays closed: `project_git_context_for_external`
requires the engine's explicit policy AND an intact, origin-verified result.

Execution worktree identity (WOF-05C-FIX1)
-----------------------------------------
Reading objects at the bound commit says nothing about what an execution
worktree has checked out. `verify_execution_worktrees` is a read-only
host OBSERVATION over the same hardened reader (`rev-parse` only): the
binding's repository root is re-verified to be its own top level (or bare
Git dir) and its canonical common Git dir is taken as the repository
identity; then each execution worktree must be a lexically safe, canonical
(no link/junction/alias) directory that is exactly the top level of a
NON-BARE worktree with the SAME common Git dir and object format (a clone,
a copy or an unrelated repository that happens to hold the same commit is
WORKTREE_FOREIGN_REPOSITORY; a subdirectory or parent repository is
WORKTREE_ROOT_MISMATCH), that the Git dir registers as its own worktree (a
main worktree's `.git` is the common dir; a linked worktree's admin
`gitdir` names this path's `.git` - a copied or moved worktree directory is
WORKTREE_NOT_REGISTERED) and whose HEAD resolves to the full bound commit
(WORKTREE_HEAD_MISMATCH / WORKTREE_HEAD_UNRESOLVED). Transport faults keep
the GIT_* codes. Findings carry fixed messages only. It is a point-in-time
check before delegation, NOT a lock: nothing prevents a HEAD from moving
afterwards, and branch, dirty-tree and ownership guards remain the native
Runner's.

Public API
----------
GitHostBinding, ApprovedNormativeDocument, ApprovedNormativeSources,
GitTransportResult, SourceRecord, GitContextResult, GitObjectSource,
GitContextHostError, GitSourceRefusal; binding_findings,
normative_sources_findings, subprocess_transport, open_git_source,
assemble_git_context, result_intact, project_git_context_for_external,
verify_execution_worktrees.

Known limits (for WOF-05C)
--------------------------
* `git` is located through PATH, exactly as `runner_git` does; the
  executable itself is trusted.
* The global (`~/.gitconfig`) config is still read by Git; the hardening
  `-c` overrides, the promisor/alternates refusal and the per-object hash
  verification make it unable to change what is read or to reach the
  network, but it is not excluded.
* Promisor detection is by effective config (`extensions.partialClone`,
  `remote.*.promisor`, `remote.*.partialCloneFilter`) plus
  GIT_NO_LAZY_FETCH; a Git too old to honor the variable is still covered by
  the config refusal and `protocol.*.allow=never`.
* Timeouts are per Git call; a reference costs 2 calls per object on its
  path (trees are cached per source). There is no global deadline.
* Records are kept per `assemble_git_context` call; a `GitObjectSource` is
  not thread-safe.
* Normative sources are host-supplied bytes; this module verifies their
  pins, not who approved them. No FAB-001..004 text is shipped or fetched.
* This is not production context: no Director/DAG wiring, no provider call.
"""

from __future__ import annotations

import dataclasses
import hashlib
import hmac
import os
import re
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

try:
    from scripts.ai import fabric_scheduler_conflicts as cf
    from scripts.ai import fabric_wof_context as ctx
    from scripts.ai import fabric_wof_contract as wof
    from scripts.ai import runner_git
except ImportError:  # pragma: no cover - direct script execution
    _this_dir = Path(__file__).resolve().parent
    if str(_this_dir) not in sys.path:
        sys.path.insert(0, str(_this_dir))
    import fabric_scheduler_conflicts as cf  # type: ignore[no-redef]
    import fabric_wof_context as ctx  # type: ignore[no-redef]
    import fabric_wof_contract as wof  # type: ignore[no-redef]
    import runner_git  # type: ignore[no-redef]


BINDING_SCHEMA = "fab-wof-02b-git-host-binding-v1"
NORMATIVE_SET_SCHEMA = "fab-wof-02b-approved-normative-sources-v1"
RESULT_SCHEMA = "fab-wof-02b-git-context-result-v1"
GIT_CONTEXT_MARKER = "FABWOF02B_GIT_CONTEXT_IS_DATA_NOT_AUTHORITY_NOT_A_PERMIT"

ORIGIN_GIT_OBJECT = "GIT_OBJECT_AT_BOUND_COMMIT"
ORIGIN_HOST_NORMATIVE = "HOST_APPROVED_NORMATIVE"
ORIGIN_NONE = "NONE"

# Read outcomes (one SourceRecord per reference the engine hands over) ...
READ_VERIFIED = "READ_VERIFIED"
NORMATIVE_SERVED = "NORMATIVE_SERVED"
ABSENT = "ABSENT"
NORMATIVE_NOT_CONFIGURED = "NORMATIVE_SOURCE_NOT_CONFIGURED"
NORMATIVE_NOT_APPROVED = "NORMATIVE_NOT_APPROVED"
# ... refused before any Git call ...
REF_INVALID = "REF_INVALID"
REF_NOT_ADMISSIBLE = "REF_NOT_ADMISSIBLE"
PROJECT_MISMATCH = "PROJECT_MISMATCH"
SENSITIVE_ORIGIN = ctx.SENSITIVE_ORIGIN
OUT_OF_HOST_SCOPE = "OUT_OF_HOST_SCOPE"
REVISION_NOT_BOUND = "REVISION_NOT_BOUND"
PRE_GIT_OUTCOMES = (
    REF_INVALID, REF_NOT_ADMISSIBLE, PROJECT_MISMATCH, SENSITIVE_ORIGIN, OUT_OF_HOST_SCOPE, REVISION_NOT_BOUND,
    NORMATIVE_NOT_CONFIGURED, NORMATIVE_NOT_APPROVED,
)
# ... refused by the object walk ...
NOT_A_BLOB = "NOT_A_BLOB"
SYMLINK_REFUSED = "SYMLINK_REFUSED"
GITLINK_REFUSED = "GITLINK_REFUSED"
PARENT_NOT_TREE = "PARENT_NOT_TREE"
AMBIGUOUS_ENTRY = "AMBIGUOUS_ENTRY"
UNSUPPORTED_MODE = "UNSUPPORTED_MODE"
BLOB_OVERSIZE = "BLOB_OVERSIZE"
TREE_OVERSIZE = "TREE_OVERSIZE"
COMMIT_OVERSIZE = "COMMIT_OVERSIZE"
OBJECT_MISSING = "OBJECT_MISSING"
OBJECT_TYPE_MISMATCH = "OBJECT_TYPE_MISMATCH"
OBJECT_INTEGRITY_FAILED = "OBJECT_INTEGRITY_FAILED"
# ... or by the transport.
GIT_TIMEOUT = "GIT_TIMEOUT"
GIT_FAILED = "GIT_FAILED"
GIT_OUTPUT_LIMIT = "GIT_OUTPUT_LIMIT"
GIT_OUTPUT_INVALID = "GIT_OUTPUT_INVALID"

# Host verification findings (open_git_source / assemble_git_context).
REPO_ROOT_INVALID = "REPO_ROOT_INVALID"
REPO_ROOT_UNSUPPORTED_FORM = "REPO_ROOT_UNSUPPORTED_FORM"
REPO_ROOT_NOT_ABSOLUTE = "REPO_ROOT_NOT_ABSOLUTE"
REPO_ROOT_NOT_CANONICAL = "REPO_ROOT_NOT_CANONICAL"
REPO_ROOT_NOT_FOUND = "REPO_ROOT_NOT_FOUND"
REPO_INVALID = "REPO_INVALID"
REPO_ROOT_MISMATCH = "REPO_ROOT_MISMATCH"
OBJECT_FORMAT_UNSUPPORTED = "OBJECT_FORMAT_UNSUPPORTED"
COMMIT_FORMAT_MISMATCH = "COMMIT_FORMAT_MISMATCH"
PROMISOR_REPOSITORY = "PROMISOR_REPOSITORY"
ALTERNATES_PRESENT = "ALTERNATES_PRESENT"
COMMIT_NOT_FOUND = "COMMIT_NOT_FOUND"
COMMIT_NOT_A_COMMIT = "COMMIT_NOT_A_COMMIT"
COMMIT_INTEGRITY_FAILED = "COMMIT_INTEGRITY_FAILED"
PROJECT_NOT_BOUND = "PROJECT_NOT_BOUND"
BASELINE_NOT_BOUND = "BASELINE_NOT_BOUND"

# Execution worktree identity findings (verify_execution_worktrees).
WORKTREES_INVALID = "WORKTREES_INVALID"
WORKTREE_ROOT_INVALID = "WORKTREE_ROOT_INVALID"
WORKTREE_ROOT_NOT_FOUND = "WORKTREE_ROOT_NOT_FOUND"
WORKTREE_ROOT_NOT_CANONICAL = "WORKTREE_ROOT_NOT_CANONICAL"
WORKTREE_NOT_A_REPOSITORY = "WORKTREE_NOT_A_REPOSITORY"
WORKTREE_BARE = "WORKTREE_BARE"
WORKTREE_ROOT_MISMATCH = "WORKTREE_ROOT_MISMATCH"
WORKTREE_FOREIGN_REPOSITORY = "WORKTREE_FOREIGN_REPOSITORY"
WORKTREE_NOT_REGISTERED = "WORKTREE_NOT_REGISTERED"
WORKTREE_HEAD_UNRESOLVED = "WORKTREE_HEAD_UNRESOLVED"
WORKTREE_HEAD_MISMATCH = "WORKTREE_HEAD_MISMATCH"

# Result reasons added on top of the engine's package reasons.
ORIGIN_UNVERIFIED = "GIT_ORIGIN_UNVERIFIED"

HARD_MAX_TIMEOUT_SECONDS = 120
DEFAULT_TIMEOUT_SECONDS = 20
HARD_MAX_TREE_BYTES = 4_194_304
DEFAULT_MAX_TREE_BYTES = 1_048_576
MAX_COMMIT_BYTES = 1_048_576
_SMALL_OUTPUT_BYTES = 4096
_CONFIG_OUTPUT_BYTES = 65_536
_MAX_REPO_ROOT_CHARS = 1024
_MAX_CACHED_TREES = 256
_PIPE_CHUNK = 65_536

_NETWORK_PROTOCOLS = ("ext", "file", "git", "http", "https", "ssh")
# Caller global options placed before runner_git's own hardening.
GIT_READ_GLOBAL_OPTIONS = ("--no-replace-objects", "-c", "protocol.allow=never") + tuple(
    token for protocol in _NETWORK_PROTOCOLS for token in ("-c", f"protocol.{protocol}.allow=never")
)
GIT_ENV_OVERRIDES = {
    "GIT_ATTR_NOSYSTEM": "1",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_NO_LAZY_FETCH": "1",
    "GIT_NO_REPLACE_OBJECTS": "1",
    "GIT_OPTIONAL_LOCKS": "0",
    "GIT_TERMINAL_PROMPT": "0",
}
GIT_SUBCOMMANDS = frozenset({"rev-parse", "config", "cat-file"})

_OBJECT_FORMATS = {"sha1": (hashlib.sha1, 20), "sha256": (hashlib.sha256, 32)}
_PROMISOR_CONFIG_RE = r"^(extensions\.partialclone|remote\..*\.(promisor|partialclonefilter))$"
_BATCH_CHECK_FORMAT = "--batch-check=%(objecttype) %(objectsize)"
_BATCH_CHECK_RE = re.compile(rb"(blob|tree|commit|tag) ([0-9]{1,15})\n")
_COMMIT_TREE_RE = re.compile(rb"tree ([0-9a-f]{40}|[0-9a-f]{64})\n")
_MODE_TREE = b"40000"
_MODE_SYMLINK = b"120000"
_MODE_GITLINK = b"160000"
_REGULAR_MODES = frozenset({b"100644", b"100755"})
_MODE_RE = re.compile(rb"[0-7]{5,6}")

_f = ctx._f


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------

class GitContextHostError(ctx.WofContextError):
    """The binding, the repository or the bound commit could not be
    verified: nothing was read. Findings carry fixed messages only."""


class GitSourceRefusal(Exception):
    """Raised by `GitObjectSource.__call__` for a refused reference; carries
    the outcome code only (no path, no Git output)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class _Stop(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ---------------------------------------------------------------------------
# Host contracts (immutable)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GitHostBinding:
    """Host-only binding of one project to one local repository and one full
    commit id. Validated by `binding_findings` / `open_git_source`."""

    project_id: str
    repo_root: str
    commit: str
    allowed_prefixes: tuple
    max_blob_bytes: int = ctx.HARD_MAX_SOURCE_BYTES
    max_tree_bytes: int = DEFAULT_MAX_TREE_BYTES
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS
    schema: str = BINDING_SCHEMA


@dataclass(frozen=True)
class ApprovedNormativeDocument:
    """One host-approved normative text, pinned by sha256 over `data`."""

    path: str
    revision: str
    sha256: str
    data: bytes = field(repr=False)


@dataclass(frozen=True)
class ApprovedNormativeSources:
    """Host-injected set of approved normative documents. There is no
    default instance and no loader: the host builds it."""

    approval_id: str
    documents: tuple
    schema: str = NORMATIVE_SET_SCHEMA


@dataclass(frozen=True)
class GitTransportResult:
    """What a transport returns: exit code and (capped) stdout. There is
    deliberately no stderr field."""

    returncode: int
    stdout: bytes = field(repr=False)
    output_limited: bool = False


@dataclass(frozen=True)
class SourceRecord:
    """Sanitized outcome of one read. `path`/`revision` are None when the
    reference itself was not admissible (the raw value is never kept)."""

    path: Optional[str]
    kind: Optional[str]
    revision: Optional[str]
    outcome: str
    origin: str = ORIGIN_NONE
    object_id: Optional[str] = None
    size: Optional[int] = None
    sha256: Optional[str] = None

    def material(self) -> dict:
        return {
            "path": self.path, "kind": self.kind, "revision": self.revision, "outcome": self.outcome,
            "origin": self.origin, "object_id": self.object_id, "size": self.size, "sha256": self.sha256,
        }


# ---------------------------------------------------------------------------
# Validation (pure)
# ---------------------------------------------------------------------------

def _repo_root_findings(root) -> list:
    label = "repo_root"
    if type(root) is not str or not 0 < len(root) <= _MAX_REPO_ROOT_CHARS or not root.isprintable():
        return [_f(REPO_ROOT_INVALID, label, "repo_root must be a printable path string")]
    if root[:2] in ("\\\\", "//", "\\/", "/\\"):
        return [_f(REPO_ROOT_UNSUPPORTED_FORM, label, "UNC, device and namespace paths are refused")]
    if not os.path.isabs(root):
        return [_f(REPO_ROOT_NOT_ABSOLUTE, label, "repo_root must be absolute")]
    if any(part in (".", "..") for part in re.split(r"[\\/]", root)):
        return [_f(REPO_ROOT_NOT_CANONICAL, label, "repo_root must not contain '.' or '..' segments")]
    return []


def binding_findings(binding) -> tuple:
    """Lexical findings for a binding (empty = well-formed). No I/O."""
    if type(binding) is not GitHostBinding:
        return (_f("BINDING_INVALID_TYPE", None, "binding must be a GitHostBinding"),)
    findings = []
    if binding.schema != BINDING_SCHEMA:
        findings.append(_f("BINDING_INVALID_SCHEMA", "schema", f"schema must be {BINDING_SCHEMA!r}"))
    if not isinstance(binding.project_id, str) or not wof._ID_RE.fullmatch(binding.project_id):
        findings.append(_f("INVALID_ID", "project_id", f"project_id must match {wof._ID_RE.pattern}"))
    if not ctx._is_baseline(binding.commit):
        findings.append(_f("INVALID_COMMIT", "commit", "commit must be a full lowercase commit id (no ref or expression)"))
    findings += _repo_root_findings(binding.repo_root)
    prefixes = binding.allowed_prefixes
    if type(prefixes) is not tuple or not prefixes or len(prefixes) > ctx.HARD_MAX_PREFIXES:
        findings.append(_f(
            "PREFIXES_INVALID", "allowed_prefixes", f"allowed_prefixes must be a tuple of 1..{ctx.HARD_MAX_PREFIXES} paths",
        ))
    else:
        keys = []
        for index, prefix in enumerate(prefixes):
            prefix_findings, key = ctx._path_key(prefix, f"allowed_prefixes[{index}]")
            findings.extend(prefix_findings)
            if key is not None:
                if key in keys:
                    findings.append(_f("PREFIX_DUPLICATE", f"allowed_prefixes[{index}]", "duplicate allowed prefix"))
                keys.append(key)
    limits = (
        ("max_blob_bytes", 1, ctx.HARD_MAX_SOURCE_BYTES),
        ("max_tree_bytes", 1, HARD_MAX_TREE_BYTES),
        ("timeout_seconds", 1, HARD_MAX_TIMEOUT_SECONDS),
    )
    for name, low, high in limits:
        if not ctx._bounded_int(getattr(binding, name), low, high):
            findings.append(_f("INVALID_LIMIT", name, f"{name} must be an int {low}..{high}"))
    return tuple(findings)


def normative_sources_findings(sources) -> tuple:
    """Findings for a host-injected normative set (empty = well-formed and
    every document matches its pin). No I/O."""
    if type(sources) is not ApprovedNormativeSources:
        return (_f("NORMATIVE_SOURCES_INVALID", "normative_sources", "must be an ApprovedNormativeSources"),)
    findings = []
    if sources.schema != NORMATIVE_SET_SCHEMA:
        findings.append(_f("NORMATIVE_SOURCES_INVALID", "normative_sources.schema", "unknown schema"))
    if not isinstance(sources.approval_id, str) or not wof._ID_RE.fullmatch(sources.approval_id):
        findings.append(_f("INVALID_ID", "normative_sources.approval_id", "approval_id must be an id token"))
    documents = sources.documents
    if type(documents) is not tuple or not documents or len(documents) > ctx.HARD_MAX_REFS:
        findings.append(_f(
            "NORMATIVE_SOURCES_INVALID", "normative_sources.documents", f"documents must be a tuple of 1..{ctx.HARD_MAX_REFS}",
        ))
        return tuple(findings)
    seen = set()
    for index, doc in enumerate(documents):
        label = f"normative_sources.documents[{index}]"
        if type(doc) is not ApprovedNormativeDocument:
            findings.append(_f("NORMATIVE_DOCUMENT_INVALID", label, "must be an ApprovedNormativeDocument"))
            continue
        path_findings, key = ctx._path_key(doc.path, f"{label}.path")
        findings.extend(path_findings)
        if key is not None and ctx._sensitive_origin(key):
            findings.append(_f("NORMATIVE_DOCUMENT_SENSITIVE", f"{label}.path", "sensitive origin refused"))
        if not ctx._is_baseline(doc.revision):
            findings.append(_f("NORMATIVE_DOCUMENT_INVALID", f"{label}.revision", "revision must be a full commit id"))
        if type(doc.data) is not bytes or len(doc.data) > ctx.HARD_MAX_SOURCE_BYTES:
            findings.append(_f("NORMATIVE_DOCUMENT_INVALID", f"{label}.data", "data must be bytes within the hard limit"))
        elif not ctx._is_digest(doc.sha256) or not hmac.compare_digest(hashlib.sha256(doc.data).hexdigest(), doc.sha256):
            findings.append(_f("NORMATIVE_DOCUMENT_PIN_MISMATCH", f"{label}.sha256", "data does not match its pin"))
        if key is not None and isinstance(doc.revision, str):
            if (doc.revision, key) in seen:
                findings.append(_f("NORMATIVE_DOCUMENT_DUPLICATE", label, "duplicate (revision, path)"))
            seen.add((doc.revision, key))
    return tuple(findings)


# ---------------------------------------------------------------------------
# Transport (no shell, stderr discarded, stdout capped, timeout enforced)
# ---------------------------------------------------------------------------

def subprocess_transport(argv: tuple, *, env: dict, stdin: bytes, timeout: int,
                         max_output: int) -> GitTransportResult:
    """Runs `argv` without a shell. stderr goes to DEVNULL; stdout is read
    until EOF or until it would exceed `max_output` (then the process is
    killed and `output_limited` is True). Raises subprocess.TimeoutExpired
    after `timeout` seconds (the process is killed first)."""
    proc = subprocess.Popen(
        list(argv), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, shell=False,
    )
    chunks = []
    state = {"size": 0, "limited": False}

    def pump():
        try:
            while True:
                chunk = proc.stdout.read1(_PIPE_CHUNK)
                if not chunk:
                    return
                if state["size"] + len(chunk) > max_output:
                    state["limited"] = True
                    proc.kill()
                    return
                chunks.append(chunk)
                state["size"] += len(chunk)
        except (OSError, ValueError):
            return

    reader = threading.Thread(target=pump, daemon=True)
    reader.start()
    try:
        try:
            if stdin:
                proc.stdin.write(stdin)
            proc.stdin.close()
        except OSError:
            pass
        returncode = proc.wait(timeout=timeout)
        reader.join(timeout)
        if reader.is_alive():
            raise subprocess.TimeoutExpired(list(argv), timeout)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    return GitTransportResult(returncode=returncode, stdout=b"".join(chunks), output_limited=state["limited"])


def _git_env() -> dict:
    env = {name: value for name, value in os.environ.items() if not name.upper().startswith("GIT_")}
    env.update(GIT_ENV_OVERRIDES)
    return env


class _GitReader:
    """Bounded, hardened, read-only Git object access for one repository."""

    def __init__(self, root: str, timeout: int, transport):
        self._root = root
        self._timeout = timeout
        self._transport = transport
        self._env = _git_env()
        self.object_format = None

    def call(self, args: list, *, max_output: int, stdin: bytes = b"") -> GitTransportResult:
        if not args or args[0] not in GIT_SUBCOMMANDS:  # pragma: no cover - internal invariant
            raise _Stop(GIT_FAILED)
        argv = tuple(runner_git.git_command(self._root, [*GIT_READ_GLOBAL_OPTIONS, *args]))
        try:
            result = self._transport(argv, env=dict(self._env), stdin=stdin, timeout=self._timeout,
                                     max_output=max_output)
        except subprocess.TimeoutExpired:
            raise _Stop(GIT_TIMEOUT) from None
        except Exception:  # noqa: BLE001 - any transport failure is GIT_FAILED; its text is never kept
            raise _Stop(GIT_FAILED) from None
        if (type(result) is not GitTransportResult or type(result.returncode) is not int
                or type(result.stdout) is not bytes or type(result.output_limited) is not bool):
            raise _Stop(GIT_OUTPUT_INVALID)
        if result.output_limited or len(result.stdout) > max_output:
            raise _Stop(GIT_OUTPUT_LIMIT)
        return result

    def lines(self, args: list, count: int) -> list:
        result = self.call(args, max_output=_SMALL_OUTPUT_BYTES)
        if result.returncode != 0:
            raise _Stop(REPO_INVALID)
        try:
            text = result.stdout.decode("utf-8", "strict").replace("\r\n", "\n")
        except UnicodeDecodeError:
            raise _Stop(GIT_OUTPUT_INVALID) from None
        if not text.endswith("\n"):
            raise _Stop(GIT_OUTPUT_INVALID)
        lines = text[:-1].split("\n")
        if len(lines) != count or not all(lines):
            raise _Stop(GIT_OUTPUT_INVALID)
        return lines

    def header(self, oid: str) -> tuple:
        result = self.call(["cat-file", _BATCH_CHECK_FORMAT], stdin=(oid + "\n").encode("ascii"),
                           max_output=_SMALL_OUTPUT_BYTES)
        if result.returncode != 0:
            raise _Stop(GIT_FAILED)
        if result.stdout == (oid + " missing\n").encode("ascii"):
            raise _Stop(OBJECT_MISSING)
        match = _BATCH_CHECK_RE.fullmatch(result.stdout)
        if match is None:
            raise _Stop(GIT_OUTPUT_INVALID)
        return match.group(1).decode("ascii"), int(match.group(2))

    def read_object(self, oid: str, expected: str, cap: int, oversize: str) -> bytes:
        """Type and size first; content only if within `cap`; Git object id
        recomputed over the bytes read."""
        kind, size = self.header(oid)
        if kind != expected:
            raise _Stop(OBJECT_TYPE_MISMATCH)
        if size > cap:
            raise _Stop(oversize)
        result = self.call(["cat-file", expected, oid], max_output=size)
        if result.returncode != 0:
            raise _Stop(GIT_FAILED)
        data = result.stdout
        if len(data) != size or not hmac.compare_digest(_object_id(self.object_format, expected, data), oid):
            raise _Stop(OBJECT_INTEGRITY_FAILED)
        return data


def _object_id(object_format: str, kind: str, data: bytes) -> str:
    hasher = _OBJECT_FORMATS[object_format][0]
    return hasher(b"%s %d\x00" % (kind.encode("ascii"), len(data)) + data).hexdigest()


def _alias(name: bytes) -> str:
    """FCP-9B-01 lexical identity of one tree entry name (case, trailing
    dot/space, reserved names); a name that rule cannot key falls back to
    its Unicode case fold without trailing dots/spaces."""
    text = name.decode("utf-8", "surrogateescape")
    reasons, key = cf.target_key(ctx._KEY_ROOT + text)
    if not reasons and key is not None and len(key) == 3:
        return key[2]
    return text.rstrip(" .").casefold()


def _parse_tree(data: bytes, oid_bytes: int) -> tuple:
    """({name: (mode, oid hex)}, {alias: [names]}) from a raw tree object."""
    entries, aliases = {}, {}
    index = 0
    try:
        while index < len(data):
            space = data.index(b" ", index)
            nul = data.index(b"\x00", space)
            mode, name = data[index:space], data[space + 1:nul]
            oid = data[nul + 1:nul + 1 + oid_bytes]
            if (not _MODE_RE.fullmatch(mode) or not name or b"/" in name or len(oid) != oid_bytes
                    or name in entries):
                raise _Stop(OBJECT_INTEGRITY_FAILED)
            entries[name] = (mode, oid.hex())
            aliases.setdefault(_alias(name), []).append(name)
            index = nul + 1 + oid_bytes
    except ValueError:
        raise _Stop(OBJECT_INTEGRITY_FAILED) from None
    return entries, aliases


def _same_path(a: str, b: str) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


# ---------------------------------------------------------------------------
# Opening (host verification)
# ---------------------------------------------------------------------------

def _verify_repository(git: _GitReader, root: str) -> str:
    bare, git_dir, object_format = git.lines(
        ["rev-parse", "--is-bare-repository", "--absolute-git-dir", "--show-object-format"], 3,
    )
    if bare not in ("true", "false"):
        raise _Stop(GIT_OUTPUT_INVALID)
    if object_format not in _OBJECT_FORMATS:
        raise _Stop(OBJECT_FORMAT_UNSUPPORTED)
    top = git_dir if bare == "true" else git.lines(["rev-parse", "--show-toplevel"], 1)[0]
    if not _same_path(top, root):
        raise _Stop(REPO_ROOT_MISMATCH)
    promisor = git.call(["config", "-z", "--get-regexp", _PROMISOR_CONFIG_RE], max_output=_CONFIG_OUTPUT_BYTES)
    if promisor.returncode == 0:
        raise _Stop(PROMISOR_REPOSITORY)
    if promisor.returncode != 1 or promisor.stdout:
        raise _Stop(GIT_FAILED)
    for name in ("objects/info/alternates", "objects/info/http-alternates"):
        located = git.lines(["rev-parse", "--git-path", name], 1)[0]
        if os.path.lexists(located if os.path.isabs(located) else os.path.join(root, located)):
            raise _Stop(ALTERNATES_PRESENT)
    return object_format


_COMMIT_STAGE_CODES = {
    OBJECT_MISSING: COMMIT_NOT_FOUND,
    OBJECT_TYPE_MISMATCH: COMMIT_NOT_A_COMMIT,
    OBJECT_INTEGRITY_FAILED: COMMIT_INTEGRITY_FAILED,
}


def open_git_source(binding, *, normative_sources=None, transport=None) -> "GitObjectSource":
    """Verifies the binding, the repository and the bound commit and returns
    a `GitObjectSource`. Raises `GitContextHostError` (nothing read) when
    any guarantee cannot be established. Lexical refusals start no Git."""
    findings = list(binding_findings(binding))
    if normative_sources is not None:
        findings += normative_sources_findings(normative_sources)
    if transport is not None and not callable(transport):
        findings.append(_f("TRANSPORT_INVALID", "transport", "transport must be callable"))
    if findings:
        raise GitContextHostError(findings)
    root = binding.repo_root
    if not os.path.isdir(root):
        raise GitContextHostError([_f(REPO_ROOT_NOT_FOUND, "repo_root", "repo_root is not an existing directory")])
    if os.path.islink(root) or os.path.normcase(root) != os.path.normcase(os.path.realpath(root)):
        raise GitContextHostError([_f(
            REPO_ROOT_NOT_CANONICAL, "repo_root", "repo_root must equal its realpath (no link, junction or alias)",
        )])
    git = _GitReader(root, binding.timeout_seconds, transport or subprocess_transport)
    stage = "repo_root"
    try:
        git.object_format = _verify_repository(git, root)
        stage = "commit"
        if len(binding.commit) != 2 * _OBJECT_FORMATS[git.object_format][1]:
            raise _Stop(COMMIT_FORMAT_MISMATCH)
        try:
            data = git.read_object(binding.commit, "commit", MAX_COMMIT_BYTES, COMMIT_OVERSIZE)
        except _Stop as stop:
            raise _Stop(_COMMIT_STAGE_CODES.get(stop.code, stop.code)) from None
        match = _COMMIT_TREE_RE.match(data)
        if match is None or len(match.group(1)) != len(binding.commit):
            raise _Stop(COMMIT_INTEGRITY_FAILED)
        root_tree = match.group(1).decode("ascii")
    except _Stop as stop:
        raise GitContextHostError([_f(stop.code, stage, f"host verification failed: {stop.code}")]) from None
    return GitObjectSource(_OPEN_TOKEN, binding, git, root_tree, normative_sources)


_OPEN_TOKEN = object()


# ---------------------------------------------------------------------------
# Execution worktree identity (read-only probe, WOF-05C-FIX1)
# ---------------------------------------------------------------------------

def _canonical_dir(path: str) -> bool:
    return (os.path.isdir(path) and not os.path.islink(path)
            and os.path.normcase(path) == os.path.normcase(os.path.realpath(path)))


def _real(path: str) -> str:
    return os.path.normcase(os.path.realpath(path))


def _repository_identity(git: _GitReader, root: str) -> tuple:
    """(bare, canonical Git dir, canonical common Git dir, object format) of
    the repository whose root is exactly `root` (a subdirectory, a parent
    repository or an alias is REPO_ROOT_MISMATCH)."""
    bare, git_dir, common, object_format = git.lines(
        ["rev-parse", "--is-bare-repository", "--absolute-git-dir", "--git-common-dir", "--show-object-format"], 4,
    )
    if bare not in ("true", "false"):
        raise _Stop(GIT_OUTPUT_INVALID)
    if object_format not in _OBJECT_FORMATS:
        raise _Stop(OBJECT_FORMAT_UNSUPPORTED)
    top = None if bare == "true" else git.lines(["rev-parse", "--show-toplevel"], 1)[0]
    try:
        git_dir = _real(git_dir)
        common = _real(common if os.path.isabs(common) else os.path.join(root, common))
        same_root = common == _real(root) if top is None else _same_path(top, root)
    except (OSError, ValueError):
        raise _Stop(GIT_OUTPUT_INVALID) from None
    if not same_root:
        raise _Stop(REPO_ROOT_MISMATCH)
    return bare == "true", git_dir, common, object_format


def _registered_worktree(worktree: str, git_dir: str, common: str) -> bool:
    """The Git dir names THIS directory as its worktree: the main worktree's
    `.git` is the common dir itself; a linked worktree's admin dir records
    (in `gitdir`) the `.git` file of exactly this path. A copied or moved
    worktree directory still pointing at another worktree's admin dir is
    refused."""
    try:
        expected = _real(os.path.join(worktree, ".git"))
        if git_dir == common:
            return expected == common
        with open(os.path.join(git_dir, "gitdir"), "rb") as handle:
            raw = handle.read(4 * _MAX_REPO_ROOT_CHARS + 2)
        text = raw.decode("utf-8", "strict").rstrip("\r\n")
        if not text or len(raw) > 4 * _MAX_REPO_ROOT_CHARS or "\n" in text or "\x00" in text:
            return False
        return _real(text if os.path.isabs(text) else os.path.join(git_dir, text)) == expected
    except (OSError, ValueError):
        return False


def _worktree_code(worktree, commit: str, common: str, object_format: str, timeout: int,
                   transport) -> Optional[str]:
    """None when `worktree` is the exact, non-bare top level of a worktree
    of the repository whose common Git dir is `common` and its HEAD is
    `commit`; otherwise the refusal code."""
    if _repo_root_findings(worktree):
        return WORKTREE_ROOT_INVALID
    if not os.path.isdir(worktree):
        return WORKTREE_ROOT_NOT_FOUND
    if not _canonical_dir(worktree):
        return WORKTREE_ROOT_NOT_CANONICAL
    git = _GitReader(worktree, timeout, transport)
    try:
        try:
            bare, git_dir, actual_common, actual_format = _repository_identity(git, worktree)
        except _Stop as stop:
            raise _Stop({REPO_INVALID: WORKTREE_NOT_A_REPOSITORY,
                         REPO_ROOT_MISMATCH: WORKTREE_ROOT_MISMATCH}.get(stop.code, stop.code)) from None
        if bare:
            return WORKTREE_BARE
        if actual_common != common or actual_format != object_format:
            return WORKTREE_FOREIGN_REPOSITORY
        if not _registered_worktree(worktree, git_dir, common):
            return WORKTREE_NOT_REGISTERED
        try:
            head = git.lines(["rev-parse", "--verify", "--quiet", "HEAD"], 1)[0]
        except _Stop as stop:
            raise _Stop(WORKTREE_HEAD_UNRESOLVED if stop.code == REPO_INVALID else stop.code) from None
        if not ctx._is_baseline(head) or len(head) != len(commit):
            return GIT_OUTPUT_INVALID
        if not hmac.compare_digest(head, commit):
            return WORKTREE_HEAD_MISMATCH
    except _Stop as stop:
        return stop.code
    return None


def verify_execution_worktrees(binding, worktrees, *, transport=None) -> tuple:
    """Read-only OBSERVATION, for each execution worktree in `worktrees`
    (a tuple of host paths), that it is the exact canonical top level of a
    non-bare worktree of the binding's repository (same common Git dir; a
    clone or an unrelated repository at the same commit is refused) whose
    checked-out HEAD is the full bound commit. Returns findings (empty =
    every worktree verified); never raises for bad input. Fixed messages
    only: no path, Git output or stderr. Uses the hardened `_GitReader`
    (`rev-parse` only; nothing fetched, checked out or written).

    This is a point-in-time check, not a lock: a HEAD can move after it
    returns. Branch, dirty-tree and ownership guards stay native."""
    findings = list(binding_findings(binding))
    if transport is not None and not callable(transport):
        findings.append(_f("TRANSPORT_INVALID", "transport", "transport must be callable"))
    if type(worktrees) is not tuple or not worktrees or len(worktrees) > ctx.HARD_MAX_REFS:
        findings.append(_f(WORKTREES_INVALID, "worktrees", f"worktrees must be a tuple of 1..{ctx.HARD_MAX_REFS}"))
    if findings:
        return tuple(findings)
    root = binding.repo_root
    if not os.path.isdir(root):
        return (_f(REPO_ROOT_NOT_FOUND, "repo_root", "repo_root is not an existing directory"),)
    if not _canonical_dir(root):
        return (_f(REPO_ROOT_NOT_CANONICAL, "repo_root", "repo_root must equal its realpath (no link, junction or alias)"),)
    transport = transport or subprocess_transport
    try:
        _, _, common, object_format = _repository_identity(_GitReader(root, binding.timeout_seconds, transport), root)
    except _Stop as stop:
        return (_f(stop.code, "repo_root", f"host verification failed: {stop.code}"),)
    if len(binding.commit) != 2 * _OBJECT_FORMATS[object_format][1]:
        return (_f(COMMIT_FORMAT_MISMATCH, "commit", f"host verification failed: {COMMIT_FORMAT_MISMATCH}"),)
    out = []
    for index, worktree in enumerate(worktrees):
        code = _worktree_code(worktree, binding.commit, common, object_format, binding.timeout_seconds, transport)
        if code is not None:
            out.append(_f(code, f"worktrees[{index}]", f"execution worktree not verified: {code}"))
    return tuple(out)


def _binding_digest(binding: GitHostBinding, object_format: str, normative) -> str:
    return wof._sha256(wof._canonical({
        "schema": binding.schema, "project_id": binding.project_id, "commit": binding.commit,
        "object_format": object_format,
        "repo_root_sha256": wof._sha256(os.path.normcase(binding.repo_root)),
        "allowed_prefixes": sorted(binding.allowed_prefixes), "max_blob_bytes": binding.max_blob_bytes,
        "max_tree_bytes": binding.max_tree_bytes, "timeout_seconds": binding.timeout_seconds,
        "normative": None if normative is None else {
            "approval_id": normative.approval_id,
            "documents": sorted([d.path, d.revision, d.sha256] for d in normative.documents),
        },
    }))


# ---------------------------------------------------------------------------
# Source
# ---------------------------------------------------------------------------

class GitObjectSource:
    """Content source for `fabric_wof_context.assemble_context` bound to ONE
    verified repository and commit. Built only by `open_git_source`."""

    def __init__(self, token, binding, git, root_tree, normative):
        if token is not _OPEN_TOKEN:
            raise GitContextHostError([_f("SOURCE_NOT_OPENED", None, "use open_git_source")])
        self._binding = binding
        self._git = git
        self._root_tree = root_tree
        self._prefix_keys = tuple(ctx._path_key(p, "allowed_prefixes")[1] for p in binding.allowed_prefixes)
        self._normative = None if normative is None else {(d.revision, d.path): d for d in normative.documents}
        self._trees = {}
        self._binding_digest = _binding_digest(binding, git.object_format, normative)

    @property
    def binding(self) -> GitHostBinding:
        return self._binding

    @property
    def commit(self) -> str:
        return self._binding.commit

    @property
    def object_format(self) -> str:
        return self._git.object_format

    @property
    def root_tree(self) -> str:
        return self._root_tree

    @property
    def binding_digest(self) -> str:
        return self._binding_digest

    def __call__(self, ref) -> ctx.ContentResponse:
        response, record = self.read(ref)
        if response is None:
            raise GitSourceRefusal(record.outcome)
        return response

    def read(self, ref) -> tuple:
        """(ContentResponse or None, SourceRecord). None = refused (the
        record says why); a present=False response = explicitly absent."""
        if (type(ref) is not ctx.AdmittedRef
                or any(type(getattr(ref, name)) is not str for name in ("project_id", "path", "kind", "revision"))
                or not wof._one_of(ref.kind, ctx.KINDS)):
            return None, SourceRecord(None, None, None, REF_INVALID)
        kind = ref.kind
        findings, key = ctx._path_key(ref.path, "path")
        if (findings or not ctx._is_baseline(ref.revision)
                or not ctx._bounded_int(ref.max_source_bytes, 1, ctx.HARD_MAX_SOURCE_BYTES)):
            return None, SourceRecord(None, kind, None, REF_NOT_ADMISSIBLE)
        path, revision = ref.path, ref.revision

        def record(outcome, **extra) -> SourceRecord:
            return SourceRecord(path=path, kind=kind, revision=revision, outcome=outcome, **extra)

        if ref.project_id != self._binding.project_id:
            return None, record(PROJECT_MISMATCH)
        if ctx._sensitive_origin(key):
            return None, record(SENSITIVE_ORIGIN)
        if kind == ctx.KIND_NORMATIVE:
            return self._read_normative(path, kind, revision, record)
        if not any(cf.encloses(prefix, key) for prefix in self._prefix_keys):
            return None, record(OUT_OF_HOST_SCOPE)
        if revision != self._binding.commit:
            return None, record(REVISION_NOT_BOUND)
        try:
            oid = self._resolve(path, key)
            data = self._git.read_object(
                oid, "blob", min(self._binding.max_blob_bytes, ref.max_source_bytes), BLOB_OVERSIZE,
            )
        except _Stop as stop:
            if stop.code == ABSENT:
                return ctx.ContentResponse(path=path, kind=kind, revision=revision, present=False), record(ABSENT)
            return None, record(stop.code)
        response = ctx.ContentResponse(path=path, kind=kind, revision=revision, present=True, data=data)
        return response, record(
            READ_VERIFIED, origin=ORIGIN_GIT_OBJECT, object_id=oid, size=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
        )

    def _read_normative(self, path, kind, revision, record) -> tuple:
        absent = ctx.ContentResponse(path=path, kind=kind, revision=revision, present=False)
        if self._normative is None:
            return absent, record(NORMATIVE_NOT_CONFIGURED)
        doc = self._normative.get((revision, path))
        if doc is None:
            return absent, record(NORMATIVE_NOT_APPROVED)
        digest = hashlib.sha256(doc.data).hexdigest()
        if not hmac.compare_digest(digest, doc.sha256):
            return None, record(OBJECT_INTEGRITY_FAILED)
        response = ctx.ContentResponse(path=path, kind=kind, revision=revision, present=True, data=doc.data)
        return response, record(NORMATIVE_SERVED, origin=ORIGIN_HOST_NORMATIVE, size=len(doc.data), sha256=digest)

    def _tree(self, oid: str) -> tuple:
        cached = self._trees.get(oid)
        if cached is None:
            data = self._git.read_object(oid, "tree", self._binding.max_tree_bytes, TREE_OVERSIZE)
            cached = _parse_tree(data, _OBJECT_FORMATS[self._git.object_format][1])
            if len(self._trees) < _MAX_CACHED_TREES:
                self._trees[oid] = cached
        return cached

    def _resolve(self, path: str, key: tuple) -> str:
        """Blob id of `path` in the bound commit, walking raw trees."""
        parts = path.split("/")
        if len(parts) != len(key):
            raise _Stop(AMBIGUOUS_ENTRY)
        tree = self._root_tree
        for depth, name in enumerate(parts):
            entries, aliases = self._tree(tree)
            raw = name.encode("utf-8")
            if any(other != raw for other in aliases.get(key[depth], ())):
                raise _Stop(AMBIGUOUS_ENTRY)
            entry = entries.get(raw)
            if entry is None:
                raise _Stop(ABSENT)
            mode, oid = entry
            last = depth == len(parts) - 1
            if mode == _MODE_TREE:
                if last:
                    raise _Stop(NOT_A_BLOB)
                tree = oid
                continue
            if mode == _MODE_SYMLINK:
                raise _Stop(SYMLINK_REFUSED)
            if mode == _MODE_GITLINK:
                raise _Stop(GITLINK_REFUSED)
            if mode not in _REGULAR_MODES:
                raise _Stop(UNSUPPORTED_MODE)
            if not last:
                raise _Stop(PARENT_NOT_TREE)
            return oid
        raise _Stop(ABSENT)  # pragma: no cover - parts is never empty


# ---------------------------------------------------------------------------
# Assembly result
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GitContextResult:
    """Engine package + sanitized read records + honest origin attestation."""

    schema: str
    status: str
    reasons: tuple
    findings: tuple
    package: ctx.ContextPackage = field(repr=False)
    records: tuple
    binding_digest: Optional[str]
    commit: Optional[str]
    object_format: Optional[str]
    git_origin_verified: bool
    result_digest: Optional[str]

    @property
    def marker(self) -> str:
        return GIT_CONTEXT_MARKER

    @property
    def ready(self) -> bool:
        return self.status == ctx.PACKAGE_READY

    @property
    def authorizes_execution(self) -> bool:
        return False

    @property
    def grants_permissions(self) -> bool:
        return False

    @property
    def external_export_authorized(self) -> bool:
        return False

    @property
    def durable_state_written(self) -> bool:
        return False

    @property
    def production_context_complete(self) -> bool:
        return False

    def evidence(self) -> dict:
        """Metadata only: no content, no Git output, no raw refused input."""
        return {
            "schema": self.schema, "marker": GIT_CONTEXT_MARKER, "status": self.status,
            "reasons": list(self.reasons), "findings": [{"code": f.code, "field": f.field} for f in self.findings],
            "binding_digest": self.binding_digest, "commit": self.commit, "object_format": self.object_format,
            "git_origin_verified": self.git_origin_verified, "result_digest": self.result_digest,
            "records": [r.material() for r in self.records], "package": self.package.evidence(),
            "authorizes_execution": False, "grants_permissions": False, "external_export_authorized": False,
            "durable_state_written": False, "production_context_complete": False,
        }


def _origin_state(package: ctx.ContextPackage, records: tuple, commit: Optional[str]) -> tuple:
    """(verified, failed): failed when an included entry lacks a matching
    proof; verified when nothing failed and >= 1 repository entry was
    included with a READ_VERIFIED record at the bound commit."""
    proofs = {(r.kind, r.path, r.revision): r for r in records}
    verified_repo = 0
    for entry in package.entries:
        if entry.included_sha256 is None:
            continue
        proof = proofs.get((entry.kind, entry.path, entry.revision))
        if proof is None or proof.sha256 != entry.source_sha256:
            return False, True
        if entry.kind == ctx.KIND_NORMATIVE:
            if (proof.outcome, proof.origin) != (NORMATIVE_SERVED, ORIGIN_HOST_NORMATIVE):
                return False, True
            continue
        if (proof.outcome, proof.origin) != (READ_VERIFIED, ORIGIN_GIT_OBJECT) or entry.revision != commit:
            return False, True
        verified_repo += 1
    return verified_repo > 0, False


def _result_digest(result: GitContextResult) -> str:
    return wof._sha256(wof._canonical({
        "schema": result.schema, "marker": GIT_CONTEXT_MARKER, "status": result.status,
        "reasons": list(result.reasons), "findings": [[f.code, f.field] for f in result.findings],
        "package_digest": result.package.package_digest, "binding_digest": result.binding_digest,
        "commit": result.commit, "object_format": result.object_format,
        "git_origin_verified": result.git_origin_verified, "records": [r.material() for r in result.records],
    }))


def _finish(result: GitContextResult) -> GitContextResult:
    return dataclasses.replace(result, result_digest=_result_digest(result))


def _refused_result(findings, source, package=None) -> GitContextResult:
    opened = type(source) is GitObjectSource
    return _finish(GitContextResult(
        schema=RESULT_SCHEMA, status=ctx.PACKAGE_REFUSED, reasons=(), findings=tuple(findings),
        package=package if package is not None else ctx._refused(findings), records=(),
        binding_digest=source.binding_digest if opened else None, commit=source.commit if opened else None,
        object_format=source.object_format if opened else None, git_origin_verified=False, result_digest=None,
    ))


def assemble_git_context(request, source) -> GitContextResult:
    """Runs the pure engine on `request` with `source` (an opened
    `GitObjectSource`). REFUSED, with no read, when the request's project or
    baseline is not the binding's or the engine refuses the request."""
    if type(source) is not GitObjectSource:
        return _refused_result([_f("SOURCE_INVALID", "source", "source must be an opened GitObjectSource")], None)
    findings = []
    if type(request) is ctx.ContextRequest:
        if request.project_id != source.binding.project_id:
            findings.append(_f(PROJECT_NOT_BOUND, "project_id", "request project is not the host-bound project"))
        if request.baseline_sha != source.commit:
            findings.append(_f(BASELINE_NOT_BOUND, "baseline_sha", "request baseline is not the host-bound commit"))
    if findings:
        return _refused_result(findings, source)
    records = []

    def recording(ref):
        response, record = source.read(ref)
        records.append(record)
        if response is None:
            raise GitSourceRefusal(record.outcome)
        return response

    package = ctx.assemble_context(request, recording)
    if package.status == ctx.PACKAGE_REFUSED:
        return _refused_result(package.findings, source, package)
    records = tuple(records)
    verified, failed = _origin_state(package, records, source.commit)
    status, reasons = package.status, tuple(package.reasons)
    if failed:
        status, reasons = ctx.PACKAGE_BLOCKED, reasons + (ORIGIN_UNVERIFIED,)
    return _finish(GitContextResult(
        schema=RESULT_SCHEMA, status=status, reasons=reasons, findings=(), package=package, records=records,
        binding_digest=source.binding_digest, commit=source.commit, object_format=source.object_format,
        git_origin_verified=verified, result_digest=None,
    ))


def result_intact(result) -> bool:
    """True when `result` still matches its digest, its package verifies and
    its status/origin attestation are what its records prove."""
    if (type(result) is not GitContextResult or type(result.package) is not ctx.ContextPackage
            or type(result.records) is not tuple or any(type(r) is not SourceRecord for r in result.records)
            or type(result.git_origin_verified) is not bool):
        return False
    if result.status == ctx.PACKAGE_REFUSED:
        if result.git_origin_verified or result.package.status != ctx.PACKAGE_REFUSED:
            return False
    else:
        if not ctx.package_intact(result.package):
            return False
        verified, failed = _origin_state(result.package, result.records, result.commit)
        expected = ctx.PACKAGE_BLOCKED if failed else result.package.status
        if result.git_origin_verified is not verified or result.status != expected:
            return False
    return isinstance(result.result_digest, str) and hmac.compare_digest(result.result_digest, _result_digest(result))


def project_git_context_for_external(result, policy=None) -> ctx.ExternalProjection:
    """Closed by default: the engine's explicit `ExternalProjectionPolicy`
    is checked first, then the result must be intact, READY/PARTIAL and
    origin-verified; the projection itself is the engine's. Sends nothing."""
    policy_findings = ctx._projection_policy_findings(policy)
    if policy_findings:
        raise ctx.WofContextAuthorityError(policy_findings)
    if not result_intact(result):
        raise ctx.WofContextError([_f("RESULT_NOT_INTACT", "result", "result digest or attestation does not verify")])
    if result.status not in (ctx.PACKAGE_READY, ctx.PACKAGE_PARTIAL) or not result.git_origin_verified:
        raise ctx.WofContextAuthorityError([_f(
            ORIGIN_UNVERIFIED, "result", "only READY/PARTIAL results with verified Git origin are projected",
        )])
    return ctx.project_for_external_inference(result.package, policy)
