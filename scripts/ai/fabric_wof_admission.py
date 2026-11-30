"""FAB-WOF-05A1: isolated, all-or-nothing, cross-process resource reservation
- EXPERIMENTAL, NON-AUTHORITATIVE, NOT WIRED.

Answers ONE question: may this typed request (campaign/node/attempt identity,
explicit resource units, provider slots and project write paths) be recorded
as a reservation in ONE explicitly supplied, dedicated state root without
exceeding the host-declared limits or overlapping another active write
claim? The answer is reservation DATA. It never authorizes execution, never
creates a provider process, never stands in for a Director decision and is
not consulted by any scheduler, Runner or Director (no wiring exists).

Reused mechanisms (projected, not duplicated)
---------------------------------------------
* Cross-process exclusion: `claude_queue.QueueLock`, the OS advisory lock
  (msvcrt.locking / fcntl.flock) that `runner_pipeline.DirLease` delegates
  to. Its lock file is the only thing it writes; process death releases it
  through OS semantics. It is acquired non-blocking and polled up to a
  bounded, caller-supplied timeout; timeout or any lock I/O error fails
  closed. `DirLease` itself is not imported: it pulls in the Runner pipeline
  (providers, supervision) and its `release()` deletes its identity file, so
  it cannot serve as durable evidence anyway.
* Write-path identity: `fabric_scheduler_conflicts.target_key` / `encloses`
  / `overlaps` (lexical, never resolved; traversal, aliases, UNC, devices
  and reserved names fail closed) and its `LINK_*` observation vocabulary.
* Limits: `fabric_scheduler_contract.MAX_PROVIDER_LIMIT` (provider slots),
  `fabric_scheduler_conflicts.MAX_ALLOWED_ROOTS` (projects) and
  `MAX_CLAIMS_PER_WORKER` (write claims).
* Durable writes follow `claude_queue._atomic_write_bytes` (same-directory
  temp file, fsync, os.replace with bounded retry on transient Windows
  sharing denials). It is private, so the pattern is reimplemented here.

State root (explicit, dedicated, isolated)
------------------------------------------
* No default root exists. The caller passes an absolute, existing,
  non-link directory in canonical spelling. `initialize_state` only accepts
  an EMPTY directory (a leftover lock file from an interrupted initialize is
  tolerated) and never creates directories; afterwards the root may contain
  ONLY `wof_admission_state.json` and the `queue.lock` file. Anything else is
  STATE_ROOT_NOT_DEDICATED (fail closed), so a shared runtime/queue root can
  never be adopted. A root lexically inside a declared project root is
  refused (STATE_ROOT_INSIDE_PROJECT); one whose key cannot be derived while
  projects are declared is refused too (separation unprovable).
* The state file binds the host inventory by fingerprint; every later call
  must supply the identical inventory (INVENTORY_MISMATCH otherwise).

Atomicity and failure model
---------------------------
* Every read-modify-write happens under the OS lock and commits with ONE
  os.replace of the whole state file, so all of a request's units, slots and
  paths are recorded together or not at all. WAITING / REFUSED outcomes
  never write.
* A commit that fails before the replace leaves the previous state intact
  (COMMIT_FAILED). A failed directory fsync after the replace (POSIX) is
  COMMIT_UNCERTAIN; retrying with the same owner token is idempotent.
* A process killed inside the critical section leaves either the previous
  state or the new one, plus possibly a `.wof-tmp-*` file. Such a leftover
  makes EVERY operation fail closed (STATE_INTERRUPTED_WRITE) until a host
  operator inspects and removes it: nothing here deletes it, recovers it,
  or infers anything from it.
* The state file carries a SHA-256 digest of its canonical body plus a
  per-record content fingerprint, and is fully re-validated (types, sorting,
  declared ids, capacity sums, active path overlaps) on every load. The
  digest detects corruption and partial edits; it is NOT a security
  boundary against a writer with access to the root.
* Reservations never expire and are never released automatically, also
  not when their owner process died. There is no lease clock, so no expiry
  can ever be read as permission to write.

Identity, idempotency and ownership
-----------------------------------
* Identity = (campaign_id, node_id, attempt). The caller supplies a fresh
  owner token (64 lowercase hex chars, see `new_owner_token`); only its
  SHA-256 is stored. Repeating the same identity with the same content and
  token returns ALREADY_RESERVED without writing; different content is
  IDENTITY_CONTENT_MISMATCH, a different token IDENTITY_OWNER_MISMATCH.
* At most one ACTIVE attempt per (campaign_id, node_id): another attempt is
  NODE_ATTEMPT_ACTIVE. A released identity is never reused
  (IDENTITY_RELEASED); a new attempt number is required.
* `release` requires the matching token (OWNER_NOT_AUTHORIZED otherwise) and
  is idempotent (ALREADY_RELEASED). Released records stay as tombstones up to
  MAX_RECORDS (RECORD_LIMIT_REACHED afterwards; pruning is a later phase).

Write ownership
---------------
* Projects are host-declared `ProjectRoot`s: absolute clean paths, one
  flavor, attested `NO_LINK`, pairwise non-overlapping (no nested projects).
* A `WriteClaim` names a project and a canonical project-relative path:
  "/"-separated, no leading "/", no backslash, no empty or "." component
  ("." alone claims the whole project). ".." is WRITE_PATH_TRAVERSAL; what
  `target_key` cannot prove unambiguous is WRITE_PATH_AMBIGUOUS. Claims of
  one request must not overlap each other (WRITE_CLAIMS_OVERLAP); a claim
  that equals, encloses or lies below an ACTIVE claim is WRITE_PATH_CONFLICT.
  No project path is ever touched on disk.

Out of scope (later phases): fairness/ordering among waiters, consumption
budgets, reconciliation with real Runner leases, tombstone pruning and any
wiring into scheduler/Runner/Director. This module does NOT close the FAB-004
global admission gate.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import re
import secrets
import stat
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

try:
    from scripts.ai import claude_queue as queue
    from scripts.ai import fabric_scheduler_conflicts as cf
    from scripts.ai import fabric_scheduler_contract as sc
except ImportError:  # pragma: no cover - direct script execution
    import claude_queue as queue  # type: ignore[no-redef]
    import fabric_scheduler_conflicts as cf  # type: ignore[no-redef]
    import fabric_scheduler_contract as sc  # type: ignore[no-redef]

STATE_SCHEMA = "wof05a1-admission-reservation-state-v1"
STATE_SCHEMA_VERSION = 1
REQUEST_SCHEMA_VERSION = 1
ADMISSION_MARKER = "WOF05A1_RESERVATION_EXPERIMENTAL_NOT_AUTHORIZED_NOT_WIRED"

STATE_FILENAME = "wof_admission_state.json"
LOCK_FILENAME = queue.LOCK_FILENAME
TMP_PREFIX = ".wof-tmp-"

MAX_RESOURCES = 32
MAX_PROVIDERS = 16
MAX_PROJECTS = cf.MAX_ALLOWED_ROOTS
MAX_WRITES = cf.MAX_CLAIMS_PER_WORKER
MAX_CAPACITY = 1_000_000
MAX_PROVIDER_SLOTS = sc.MAX_PROVIDER_LIMIT
MAX_ATTEMPT = 1_000_000
MAX_RECORDS = 512
MAX_GENERATION = 10**12
MAX_STATE_BYTES = 16 * 1024 * 1024
MAX_ROOT_CHARS = 1024
DEFAULT_LOCK_TIMEOUT_SECONDS = 10.0
MAX_LOCK_TIMEOUT_SECONDS = 60.0
_LOCK_POLL_SECONDS = 0.02

OP_INITIALIZE = "INITIALIZE"
OP_RESERVE = "RESERVE"
OP_RELEASE = "RELEASE"
OP_INSPECT = "INSPECT"
OPERATIONS = (OP_INITIALIZE, OP_RESERVE, OP_RELEASE, OP_INSPECT)

STATUS_ACTIVE = "ACTIVE"
STATUS_RELEASED = "RELEASED"
STATUSES = (STATUS_ACTIVE, STATUS_RELEASED)

# Outcomes.
INITIALIZED = "INITIALIZED"
ALREADY_INITIALIZED = "ALREADY_INITIALIZED"
RESERVED = "RESERVED"
ALREADY_RESERVED = "ALREADY_RESERVED"
WAITING = "WAITING"
RELEASED = "RELEASED"
ALREADY_RELEASED = "ALREADY_RELEASED"
OBSERVED = "OBSERVED"
REFUSED = "REFUSED"
FAILED_CLOSED = "FAILED_CLOSED"
OUTCOMES = (
    INITIALIZED, ALREADY_INITIALIZED, RESERVED, ALREADY_RESERVED, WAITING, RELEASED, ALREADY_RELEASED, OBSERVED,
    REFUSED, FAILED_CLOSED,
)

# Input refusal codes.
INVENTORY_NOT_TYPED = "INVENTORY_NOT_TYPED"
INVENTORY_MALFORMED = "INVENTORY_MALFORMED"
INVENTORY_EMPTY = "INVENTORY_EMPTY"
INVENTORY_TOO_LARGE = "INVENTORY_TOO_LARGE"
RESOURCE_ID_INVALID = "RESOURCE_ID_INVALID"
RESOURCE_CAPACITY_INVALID = "RESOURCE_CAPACITY_INVALID"
RESOURCE_DUPLICATE = "RESOURCE_DUPLICATE"
PROVIDER_ID_INVALID = "PROVIDER_ID_INVALID"
PROVIDER_SLOTS_INVALID = "PROVIDER_SLOTS_INVALID"
PROVIDER_DUPLICATE = "PROVIDER_DUPLICATE"
PROJECT_ID_INVALID = "PROJECT_ID_INVALID"
PROJECT_DUPLICATE = "PROJECT_DUPLICATE"
PROJECT_ROOT_INVALID = "PROJECT_ROOT_INVALID"
PROJECT_ROOT_LINK_UNVERIFIED = "PROJECT_ROOT_LINK_UNVERIFIED"
PROJECT_ROOTS_MIXED_FLAVOR = "PROJECT_ROOTS_MIXED_FLAVOR"
PROJECT_ROOTS_OVERLAP = "PROJECT_ROOTS_OVERLAP"
REQUEST_NOT_TYPED = "REQUEST_NOT_TYPED"
SCHEMA_VERSION_UNSUPPORTED = "SCHEMA_VERSION_UNSUPPORTED"
IDENTITY_NOT_TYPED = "IDENTITY_NOT_TYPED"
CAMPAIGN_ID_INVALID = "CAMPAIGN_ID_INVALID"
NODE_ID_INVALID = "NODE_ID_INVALID"
ATTEMPT_INVALID = "ATTEMPT_INVALID"
DEMANDS_MALFORMED = "DEMANDS_MALFORMED"
DEMANDS_EMPTY = "DEMANDS_EMPTY"
REQUEST_TOO_LARGE = "REQUEST_TOO_LARGE"
RESOURCE_UNDECLARED = "RESOURCE_UNDECLARED"
RESOURCE_AMOUNT_INVALID = "RESOURCE_AMOUNT_INVALID"
RESOURCE_DEMAND_DUPLICATE = "RESOURCE_DEMAND_DUPLICATE"
PROVIDER_UNDECLARED = "PROVIDER_UNDECLARED"
PROVIDER_DEMAND_INVALID = "PROVIDER_DEMAND_INVALID"
PROVIDER_DEMAND_DUPLICATE = "PROVIDER_DEMAND_DUPLICATE"
DEMAND_EXCEEDS_CAPACITY = "DEMAND_EXCEEDS_CAPACITY"
WRITE_PROJECT_UNDECLARED = "WRITE_PROJECT_UNDECLARED"
WRITE_PATH_INVALID = "WRITE_PATH_INVALID"
WRITE_PATH_NOT_CANONICAL = "WRITE_PATH_NOT_CANONICAL"
WRITE_PATH_TRAVERSAL = "WRITE_PATH_TRAVERSAL"
WRITE_PATH_AMBIGUOUS = "WRITE_PATH_AMBIGUOUS"
WRITE_CLAIMS_OVERLAP = "WRITE_CLAIMS_OVERLAP"
OWNER_TOKEN_INVALID = "OWNER_TOKEN_INVALID"
LOCK_TIMEOUT_INVALID = "LOCK_TIMEOUT_INVALID"
STATE_ROOT_INVALID = "STATE_ROOT_INVALID"
STATE_ROOT_INSIDE_PROJECT = "STATE_ROOT_INSIDE_PROJECT"
# Decision refusal codes.
IDENTITY_CONTENT_MISMATCH = "IDENTITY_CONTENT_MISMATCH"
IDENTITY_OWNER_MISMATCH = "IDENTITY_OWNER_MISMATCH"
IDENTITY_RELEASED = "IDENTITY_RELEASED"
NODE_ATTEMPT_ACTIVE = "NODE_ATTEMPT_ACTIVE"
RECORD_LIMIT_REACHED = "RECORD_LIMIT_REACHED"
RESERVATION_UNKNOWN = "RESERVATION_UNKNOWN"
OWNER_NOT_AUTHORIZED = "OWNER_NOT_AUTHORIZED"
# Waiting codes (nothing reserved; may fit later).
RESOURCE_SATURATED = "RESOURCE_SATURATED"
PROVIDER_QUOTA_SATURATED = "PROVIDER_QUOTA_SATURATED"
WRITE_PATH_CONFLICT = "WRITE_PATH_CONFLICT"
# Fail-closed codes.
STATE_MISSING = "STATE_MISSING"
STATE_ROOT_NOT_DEDICATED = "STATE_ROOT_NOT_DEDICATED"
STATE_ROOT_UNREADABLE = "STATE_ROOT_UNREADABLE"
STATE_INTERRUPTED_WRITE = "STATE_INTERRUPTED_WRITE"
STATE_UNREADABLE = "STATE_UNREADABLE"
STATE_CORRUPT = "STATE_CORRUPT"
INVENTORY_MISMATCH = "INVENTORY_MISMATCH"
LOCK_UNAVAILABLE = "LOCK_UNAVAILABLE"
LOCK_UNCERTAIN = "LOCK_UNCERTAIN"
COMMIT_FAILED = "COMMIT_FAILED"
COMMIT_UNCERTAIN = "COMMIT_UNCERTAIN"
REASONS = (
    INVENTORY_NOT_TYPED, INVENTORY_MALFORMED, INVENTORY_EMPTY, INVENTORY_TOO_LARGE, RESOURCE_ID_INVALID,
    RESOURCE_CAPACITY_INVALID, RESOURCE_DUPLICATE, PROVIDER_ID_INVALID, PROVIDER_SLOTS_INVALID, PROVIDER_DUPLICATE,
    PROJECT_ID_INVALID, PROJECT_DUPLICATE, PROJECT_ROOT_INVALID, PROJECT_ROOT_LINK_UNVERIFIED,
    PROJECT_ROOTS_MIXED_FLAVOR, PROJECT_ROOTS_OVERLAP, REQUEST_NOT_TYPED, SCHEMA_VERSION_UNSUPPORTED,
    IDENTITY_NOT_TYPED, CAMPAIGN_ID_INVALID, NODE_ID_INVALID, ATTEMPT_INVALID, DEMANDS_MALFORMED, DEMANDS_EMPTY,
    REQUEST_TOO_LARGE, RESOURCE_UNDECLARED, RESOURCE_AMOUNT_INVALID, RESOURCE_DEMAND_DUPLICATE, PROVIDER_UNDECLARED,
    PROVIDER_DEMAND_INVALID, PROVIDER_DEMAND_DUPLICATE, DEMAND_EXCEEDS_CAPACITY, WRITE_PROJECT_UNDECLARED,
    WRITE_PATH_INVALID, WRITE_PATH_NOT_CANONICAL, WRITE_PATH_TRAVERSAL, WRITE_PATH_AMBIGUOUS, WRITE_CLAIMS_OVERLAP,
    OWNER_TOKEN_INVALID, LOCK_TIMEOUT_INVALID, STATE_ROOT_INVALID, STATE_ROOT_INSIDE_PROJECT,
    IDENTITY_CONTENT_MISMATCH, IDENTITY_OWNER_MISMATCH, IDENTITY_RELEASED, NODE_ATTEMPT_ACTIVE, RECORD_LIMIT_REACHED,
    RESERVATION_UNKNOWN, OWNER_NOT_AUTHORIZED, RESOURCE_SATURATED, PROVIDER_QUOTA_SATURATED, WRITE_PATH_CONFLICT,
    STATE_MISSING, STATE_ROOT_NOT_DEDICATED, STATE_ROOT_UNREADABLE, STATE_INTERRUPTED_WRITE, STATE_UNREADABLE,
    STATE_CORRUPT, INVENTORY_MISMATCH, LOCK_UNAVAILABLE, LOCK_UNCERTAIN, COMMIT_FAILED, COMMIT_UNCERTAIN,
)

_SAFE_ID_RE = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]{0,63}")
_PROVIDER_ID_RE = re.compile(r"[a-z][a-z0-9-]{0,31}")
_TOKEN_RE = re.compile(r"[0-9a-f]{64}")
_HEX64_RE = _TOKEN_RE

_STATE_KEYS = frozenset({"schema", "schema_version", "marker", "inventory_fingerprint", "generation", "records",
                         "digest"})
_RECORD_KEYS = frozenset({"campaign_id", "node_id", "attempt", "status", "content_fingerprint", "owner_digest",
                          "resources", "providers", "writes", "reserved_generation", "released_generation"})

# Same transient-denial policy as claude_queue's atomic writes (FCP-4C-01-FIX1).
_TRANSIENT_REPLACE_WINERRORS = frozenset({5, 32})
_REPLACE_RETRY_DELAYS_SECONDS = (0.005, 0.01, 0.02, 0.04, 0.08, 0.16, 0.25, 0.25, 0.25)


def _ordered(codes) -> tuple:
    return tuple(sorted(set(codes), key=REASONS.index))


def _bounded_int(value, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


def _safe_id(value) -> bool:
    return type(value) is str and _SAFE_ID_RE.fullmatch(value) is not None


def _canonical(payload) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def new_owner_token() -> str:
    """A fresh owner token (256 random bits, lowercase hex). The caller keeps
    it to retry or release; only its digest is ever persisted."""
    return secrets.token_hex(32)


def _owner_digest(token) -> Optional[str]:
    if type(token) is not str or _TOKEN_RE.fullmatch(token) is None:
        return None
    return _sha256("wof05a1-owner:" + token)


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ResourceCapacity:
    """Host-declared positive capacity of one opaque resource, in units."""
    resource_id: str
    capacity: int


@dataclass(frozen=True)
class ProviderQuota:
    """Host-declared positive number of concurrent slots for one provider."""
    provider_id: str
    slots: int


@dataclass(frozen=True)
class ProjectRoot:
    """Host-declared project root; `link_state` must be attested NO_LINK."""
    project_id: str
    root: str
    link_state: str = cf.LINK_UNKNOWN


@dataclass(frozen=True)
class AdmissionInventory:
    """Everything a state root may hand out. Supplied by the host on every
    call and bound to the state root by fingerprint."""
    resources: tuple = ()
    providers: tuple = ()
    projects: tuple = ()


@dataclass(frozen=True)
class ReservationIdentity:
    campaign_id: str
    node_id: str
    attempt: int


@dataclass(frozen=True)
class ResourceDemand:
    resource_id: str
    amount: int


@dataclass(frozen=True)
class ProviderDemand:
    provider_id: str
    slots: int = 1


@dataclass(frozen=True)
class WriteClaim:
    """Exclusive write ownership of `path` (canonical, project-relative)."""
    project_id: str
    path: str


@dataclass(frozen=True)
class AdmissionRequest:
    """Explicit, immutable reservation request. Validated by `reserve`, never
    by the constructor."""
    identity: ReservationIdentity
    resources: tuple = ()
    providers: tuple = ()
    writes: tuple = ()
    schema_version: int = REQUEST_SCHEMA_VERSION


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------

class _ExperimentalOnly:
    """Fixed, read-only zero-authority guarantees (not dataclass fields, so no
    constructor or `dataclasses.replace` can set them)."""

    @property
    def experimental(self) -> bool:
        return True

    @property
    def certified(self) -> bool:
        return False

    @property
    def authorizes_execution(self) -> bool:
        return False

    @property
    def director_authorization(self) -> bool:
        return False

    @property
    def write_authorized(self) -> bool:
        return False

    @property
    def dispatch_allowed(self) -> bool:
        return False

    @property
    def provider_process_allowed(self) -> bool:
        return False

    @staticmethod
    def _guarantees() -> dict:
        return {
            "marker": ADMISSION_MARKER, "experimental": True, "certified": False, "authorizes_execution": False,
            "director_authorization": False, "write_authorized": False, "dispatch_allowed": False,
            "provider_process_allowed": False,
        }


@dataclass(frozen=True)
class AdmissionResult(_ExperimentalOnly):
    """Outcome of one initialize/reserve/release call. Identity fields echo
    only validated values; no token or path text is ever included."""
    operation: str
    outcome: str
    reasons: tuple = ()
    campaign_id: Optional[str] = None
    node_id: Optional[str] = None
    attempt: Optional[int] = None
    generation: Optional[int] = None

    @property
    def reserved(self) -> bool:
        return self.operation == OP_RESERVE and self.outcome in (RESERVED, ALREADY_RESERVED)

    def to_dict(self) -> dict:
        payload = {
            "operation": self.operation, "outcome": self.outcome, "reasons": list(self.reasons),
            "campaign_id": self.campaign_id, "node_id": self.node_id, "attempt": self.attempt,
            "generation": self.generation,
        }
        payload.update(self._guarantees())
        return payload


@dataclass(frozen=True)
class StateView(_ExperimentalOnly):
    """Read-only view of one state root: usage per declared resource/provider
    as (id, used, limit) and the identities of active/released records."""
    outcome: str
    reasons: tuple = ()
    generation: Optional[int] = None
    resources: tuple = ()
    providers: tuple = ()
    active: tuple = ()
    released: tuple = ()

    def to_dict(self) -> dict:
        payload = {
            "operation": OP_INSPECT, "outcome": self.outcome, "reasons": list(self.reasons),
            "generation": self.generation, "resources": [list(r) for r in self.resources],
            "providers": [list(p) for p in self.providers], "active": [list(a) for a in self.active],
            "released": [list(r) for r in self.released],
        }
        payload.update(self._guarantees())
        return payload


# ---------------------------------------------------------------------------
# Validation (pure)
# ---------------------------------------------------------------------------

class _Inventory:
    __slots__ = ("resources", "providers", "projects", "fingerprint")

    def __init__(self, resources: dict, providers: dict, projects: dict):
        self.resources = resources
        self.providers = providers
        self.projects = projects  # project_id -> (root text, key)
        self.fingerprint = _sha256(_canonical({
            "resources": sorted([k, v] for k, v in resources.items()),
            "providers": sorted([k, v] for k, v in providers.items()),
            "projects": sorted([k, list(v[1])] for k, v in projects.items()),
        }))


def _validate_inventory(inventory) -> tuple:
    if type(inventory) is not AdmissionInventory:
        return None, {INVENTORY_NOT_TYPED}
    groups = (inventory.resources, inventory.providers, inventory.projects)
    if any(type(group) is not tuple for group in groups):
        return None, {INVENTORY_MALFORMED}
    reasons = set()
    if (len(inventory.resources) > MAX_RESOURCES or len(inventory.providers) > MAX_PROVIDERS
            or len(inventory.projects) > MAX_PROJECTS):
        return None, {INVENTORY_TOO_LARGE}
    if not any(groups):
        reasons.add(INVENTORY_EMPTY)
    resources, providers, projects = {}, {}, {}
    folded = set()
    for entry in inventory.resources:
        if type(entry) is not ResourceCapacity:
            reasons.add(INVENTORY_MALFORMED)
        elif not _safe_id(entry.resource_id):
            reasons.add(RESOURCE_ID_INVALID)
        else:
            if not _bounded_int(entry.capacity, 1, MAX_CAPACITY):
                reasons.add(RESOURCE_CAPACITY_INVALID)
            if entry.resource_id.lower() in folded:
                reasons.add(RESOURCE_DUPLICATE)
            folded.add(entry.resource_id.lower())
            resources[entry.resource_id] = entry.capacity
    for entry in inventory.providers:
        if type(entry) is not ProviderQuota:
            reasons.add(INVENTORY_MALFORMED)
        elif type(entry.provider_id) is not str or _PROVIDER_ID_RE.fullmatch(entry.provider_id) is None:
            reasons.add(PROVIDER_ID_INVALID)
        else:
            if not _bounded_int(entry.slots, 1, MAX_PROVIDER_SLOTS):
                reasons.add(PROVIDER_SLOTS_INVALID)
            if entry.provider_id in providers:
                reasons.add(PROVIDER_DUPLICATE)
            providers[entry.provider_id] = entry.slots
    folded = set()
    for entry in inventory.projects:
        if type(entry) is not ProjectRoot:
            reasons.add(INVENTORY_MALFORMED)
            continue
        if not _safe_id(entry.project_id):
            reasons.add(PROJECT_ID_INVALID)
            continue
        if entry.project_id.lower() in folded:
            reasons.add(PROJECT_DUPLICATE)
        folded.add(entry.project_id.lower())
        if entry.link_state != cf.LINK_NONE:
            reasons.add(PROJECT_ROOT_LINK_UNVERIFIED)
        path_reasons, key = cf.target_key(entry.root)
        if path_reasons:
            reasons.add(PROJECT_ROOT_INVALID)
            continue
        projects[entry.project_id] = (entry.root, key)
    keys = [value[1] for value in projects.values()]
    if len({key[0] for key in keys}) > 1:
        reasons.add(PROJECT_ROOTS_MIXED_FLAVOR)
    if any(cf.overlaps(a, b) for i, a in enumerate(keys) for b in keys[i + 1:]):
        reasons.add(PROJECT_ROOTS_OVERLAP)
    if reasons:
        return None, reasons
    return _Inventory(resources, providers, projects), set()


def _identity_reasons(identity) -> set:
    if type(identity) is not ReservationIdentity:
        return {IDENTITY_NOT_TYPED}
    reasons = set()
    if not _safe_id(identity.campaign_id):
        reasons.add(CAMPAIGN_ID_INVALID)
    if not _safe_id(identity.node_id):
        reasons.add(NODE_ID_INVALID)
    if not _bounded_int(identity.attempt, 1, MAX_ATTEMPT):
        reasons.add(ATTEMPT_INVALID)
    return reasons


def _write_key(project: tuple, path) -> tuple:
    """(reason, key) for one project-relative claim. The claim is spelled
    canonically ("/"-separated, no empty/"." parts) and then keyed by
    `target_key` on the joined absolute path, so its identity, case folding
    and alias detection are exactly the FCP-9B-01 ones."""
    root_text, root_key = project
    if type(path) is not str or not 0 < len(path) <= cf.MAX_PATH_CHARS:
        return WRITE_PATH_INVALID, None
    if path == ".":
        return None, root_key
    if path.startswith("/") or "\\" in path:
        return WRITE_PATH_NOT_CANONICAL, None
    parts = path.split("/")
    if ".." in parts:
        return WRITE_PATH_TRAVERSAL, None
    if any(part in ("", ".") for part in parts):
        return WRITE_PATH_NOT_CANONICAL, None
    sep = "\\" if root_key[0] == cf.FLAVOR_WINDOWS else "/"
    joined = root_text.rstrip("\\/") + sep + sep.join(parts)
    path_reasons, key = cf.target_key(joined)
    if path_reasons:
        if cf.PATH_TRAVERSAL in path_reasons:
            return WRITE_PATH_TRAVERSAL, None
        if cf.PATH_AMBIGUOUS_ALIAS in path_reasons or cf.PATH_UNSUPPORTED_FORM in path_reasons:
            return WRITE_PATH_AMBIGUOUS, None
        return WRITE_PATH_INVALID, None
    if len(key) != len(root_key) + len(parts) or not cf.encloses(root_key, key):
        return WRITE_PATH_AMBIGUOUS, None
    return None, key


def _content_fingerprint(resources: tuple, providers: tuple, writes: tuple) -> str:
    return _sha256(_canonical({
        "resources": [list(pair) for pair in resources], "providers": [list(pair) for pair in providers],
        "writes": [[project_id, list(key)] for project_id, key in writes],
    }))


def _demand_pairs(entries, kind, id_of, amount_of, declared: dict, limit: int, codes: tuple, reasons: set) -> tuple:
    malformed, undeclared, invalid, duplicate = codes
    pairs = {}
    for entry in entries:
        if type(entry) is not kind:
            reasons.add(DEMANDS_MALFORMED)
            continue
        ident, amount = id_of(entry), amount_of(entry)
        if type(ident) is not str or ident not in declared:
            reasons.add(undeclared)
            continue
        if ident in pairs:
            reasons.add(duplicate)
        if not _bounded_int(amount, 1, limit):
            reasons.add(invalid)
        elif amount > declared[ident]:
            reasons.add(DEMAND_EXCEEDS_CAPACITY)
        pairs[ident] = amount
    return tuple(sorted(pairs.items()))


def _normalize_request(request, inv: _Inventory) -> tuple:
    if type(request) is not AdmissionRequest:
        return None, {REQUEST_NOT_TYPED}
    reasons = set()
    if type(request.schema_version) is not int or request.schema_version != REQUEST_SCHEMA_VERSION:
        reasons.add(SCHEMA_VERSION_UNSUPPORTED)
    reasons |= _identity_reasons(request.identity)
    groups = (request.resources, request.providers, request.writes)
    if any(type(group) is not tuple for group in groups):
        return None, reasons | {DEMANDS_MALFORMED}
    if (len(request.resources) > MAX_RESOURCES or len(request.providers) > MAX_PROVIDERS
            or len(request.writes) > MAX_WRITES):
        return None, reasons | {REQUEST_TOO_LARGE}
    if not any(groups):
        reasons.add(DEMANDS_EMPTY)
    resources = _demand_pairs(
        request.resources, ResourceDemand, lambda d: d.resource_id, lambda d: d.amount, inv.resources,
        MAX_CAPACITY, (DEMANDS_MALFORMED, RESOURCE_UNDECLARED, RESOURCE_AMOUNT_INVALID, RESOURCE_DEMAND_DUPLICATE),
        reasons,
    )
    providers = _demand_pairs(
        request.providers, ProviderDemand, lambda d: d.provider_id, lambda d: d.slots, inv.providers,
        MAX_PROVIDER_SLOTS, (DEMANDS_MALFORMED, PROVIDER_UNDECLARED, PROVIDER_DEMAND_INVALID,
                             PROVIDER_DEMAND_DUPLICATE),
        reasons,
    )
    writes = []
    for claim in request.writes:
        if type(claim) is not WriteClaim:
            reasons.add(DEMANDS_MALFORMED)
            continue
        if type(claim.project_id) is not str or claim.project_id not in inv.projects:
            reasons.add(WRITE_PROJECT_UNDECLARED)
            continue
        reason, key = _write_key(inv.projects[claim.project_id], claim.path)
        if reason:
            reasons.add(reason)
            continue
        writes.append((claim.project_id, key))
    keys = [key for _, key in writes]
    if any(cf.overlaps(a, b) for i, a in enumerate(keys) for b in keys[i + 1:]):
        reasons.add(WRITE_CLAIMS_OVERLAP)
    if reasons:
        return None, reasons
    identity = request.identity
    writes = tuple(sorted(writes))
    return {
        "identity": (identity.campaign_id, identity.node_id, identity.attempt),
        "resources": resources, "providers": providers, "writes": writes,
        "fingerprint": _content_fingerprint(resources, providers, writes),
    }, set()


def _timeout_ok(value) -> bool:
    return (type(value) in (int, float) and math.isfinite(value)
            and 0 < value <= MAX_LOCK_TIMEOUT_SECONDS)


def _resolve_root(state_root, inv: Optional[_Inventory]) -> tuple:
    """(root, reason). The root must already exist as a real directory and be
    spelled canonically (no link/junction, no relative or aliased form)."""
    if isinstance(state_root, Path):
        text = str(state_root)
    elif type(state_root) is str:
        text = state_root
    else:
        return None, STATE_ROOT_INVALID
    if not 0 < len(text) <= MAX_ROOT_CHARS or "\0" in text or not os.path.isabs(text):
        return None, STATE_ROOT_INVALID
    try:
        if os.path.islink(text) or not os.path.isdir(text):
            return None, STATE_ROOT_INVALID
        real = os.path.realpath(text)
    except (OSError, ValueError):
        return None, STATE_ROOT_INVALID
    # Compared with the literal spelling (not normpath, which would collapse
    # "..", "." and doubled separators into an accepted alias).
    if os.path.normcase(real) not in (os.path.normcase(text), os.path.normcase(text.rstrip("\\/"))):
        return None, STATE_ROOT_INVALID
    if inv is not None and inv.projects:
        path_reasons, key = cf.target_key(real)
        if path_reasons:
            return None, STATE_ROOT_INVALID
        if any(cf.overlaps(key, project_key) for _, project_key in inv.projects.values()):
            return None, STATE_ROOT_INSIDE_PROJECT
    return Path(real), None


# ---------------------------------------------------------------------------
# Durable state
# ---------------------------------------------------------------------------

def _entries_reason(root: Path, *, require_state: bool, locked: bool) -> Optional[str]:
    """Dedicated-root check. Temp files are only judged under the lock: an
    unlocked pre-check may legitimately observe another holder's commit in
    progress, so it ignores them (and never stats them)."""
    try:
        names = os.listdir(root)
        if any(name.startswith(TMP_PREFIX) for name in names):
            if locked:
                return STATE_INTERRUPTED_WRITE
            names = [name for name in names if not name.startswith(TMP_PREFIX)]
        if set(names) - {STATE_FILENAME, LOCK_FILENAME}:
            return STATE_ROOT_NOT_DEDICATED
        for name in names:
            if not stat.S_ISREG(os.lstat(root / name).st_mode):
                return STATE_ROOT_NOT_DEDICATED
    except OSError:
        return STATE_ROOT_UNREADABLE
    if require_state and STATE_FILENAME not in names:
        return STATE_MISSING
    return None


def _acquire_lock(root: Path, timeout: float) -> tuple:
    """(held QueueLock, None) or (None, reason). Polls the non-blocking OS
    lock until `timeout`; never waits unboundedly, never steals."""
    lock = queue.QueueLock(root)
    if os.path.normcase(str(lock.queue_root)) != os.path.normcase(str(root)):
        return None, LOCK_UNCERTAIN
    deadline = time.monotonic() + timeout
    while True:
        try:
            lock.acquire(blocking=False)
            return lock, None
        except queue.QueueLockError:
            if time.monotonic() >= deadline:
                return None, LOCK_UNAVAILABLE
            time.sleep(_LOCK_POLL_SECONDS)
        except OSError:
            return None, LOCK_UNCERTAIN


def _reject_duplicate_keys(pairs) -> dict:
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate key")
        out[key] = value
    return out


def _reject_constant(_name):
    raise ValueError("non-finite constant")


def _digest(payload: dict) -> str:
    return _sha256(_canonical({k: v for k, v in payload.items() if k != "digest"}))


def _parse_pairs(raw, declared: dict) -> Optional[tuple]:
    if type(raw) is not list:
        return None
    pairs = []
    for item in raw:
        if type(item) is not list or len(item) != 2 or type(item[0]) is not str or item[0] not in declared:
            return None
        if not _bounded_int(item[1], 1, declared[item[0]]):
            return None
        pairs.append((item[0], item[1]))
    if [p[0] for p in pairs] != sorted({p[0] for p in pairs}):
        return None
    return tuple(pairs)


def _parse_writes(raw, inv: _Inventory) -> Optional[tuple]:
    if type(raw) is not list:
        return None
    writes = []
    for item in raw:
        if type(item) is not list or len(item) != 2 or type(item[0]) is not str or item[0] not in inv.projects:
            return None
        if type(item[1]) is not list or len(item[1]) < 2 or any(type(part) is not str for part in item[1]):
            return None
        key = tuple(item[1])
        if not cf.encloses(inv.projects[item[0]][1], key):
            return None
        writes.append((item[0], key))
    if writes != sorted(set(writes)):
        return None
    keys = [key for _, key in writes]
    if any(cf.overlaps(a, b) for i, a in enumerate(keys) for b in keys[i + 1:]):
        return None
    return tuple(writes)


def _parse_record(raw, inv: _Inventory, generation: int) -> Optional[dict]:
    if type(raw) is not dict or set(raw) != _RECORD_KEYS:
        return None
    if not (_safe_id(raw["campaign_id"]) and _safe_id(raw["node_id"]) and _bounded_int(raw["attempt"], 1, MAX_ATTEMPT)):
        return None
    if raw["status"] not in STATUSES:
        return None
    for field in ("content_fingerprint", "owner_digest"):
        if type(raw[field]) is not str or _HEX64_RE.fullmatch(raw[field]) is None:
            return None
    resources = _parse_pairs(raw["resources"], inv.resources)
    providers = _parse_pairs(raw["providers"], inv.providers)
    writes = _parse_writes(raw["writes"], inv)
    if resources is None or providers is None or writes is None or not (resources or providers or writes):
        return None
    reserved_at = raw["reserved_generation"]
    if not _bounded_int(reserved_at, 1, generation):
        return None
    released_at = raw["released_generation"]
    if raw["status"] == STATUS_ACTIVE and released_at is not None:
        return None
    if raw["status"] == STATUS_RELEASED and not _bounded_int(released_at, reserved_at + 1, generation):
        return None
    if not hmac.compare_digest(raw["content_fingerprint"], _content_fingerprint(resources, providers, writes)):
        return None
    record = dict(raw)
    record.update(resources=resources, providers=providers, writes=writes)
    return record


def _identity_of(record: dict) -> tuple:
    return record["campaign_id"], record["node_id"], record["attempt"]


def _active(records: list) -> list:
    return [record for record in records if record["status"] == STATUS_ACTIVE]


def _usage(records: list) -> tuple:
    resources, providers, keys = {}, {}, []
    for record in _active(records):
        for ident, amount in record["resources"]:
            resources[ident] = resources.get(ident, 0) + amount
        for ident, slots in record["providers"]:
            providers[ident] = providers.get(ident, 0) + slots
        keys.extend(key for _, key in record["writes"])
    return resources, providers, keys


def _state_consistent(records: list, inv: _Inventory) -> bool:
    identities = [_identity_of(record) for record in records]
    if len(set(identities)) != len(identities):
        return False
    nodes = [(record["campaign_id"], record["node_id"]) for record in _active(records)]
    if len(set(nodes)) != len(nodes):
        return False
    resources, providers, keys = _usage(records)
    if any(used > inv.resources[ident] for ident, used in resources.items()):
        return False
    if any(used > inv.providers[ident] for ident, used in providers.items()):
        return False
    return not any(cf.overlaps(a, b) for i, a in enumerate(keys) for b in keys[i + 1:])


def _load_state(root: Path, inv: _Inventory) -> tuple:
    """(state, None) or (None, reason). Any doubt about the bytes on disk is
    STATE_CORRUPT; nothing is repaired or defaulted."""
    try:
        with open(root / STATE_FILENAME, "rb") as fh:
            data = fh.read(MAX_STATE_BYTES + 1)
    except OSError:
        return None, STATE_UNREADABLE
    if len(data) > MAX_STATE_BYTES:
        return None, STATE_CORRUPT
    try:
        payload = json.loads(data.decode("utf-8"), object_pairs_hook=_reject_duplicate_keys,
                             parse_constant=_reject_constant)
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None, STATE_CORRUPT
    if type(payload) is not dict or set(payload) != _STATE_KEYS:
        return None, STATE_CORRUPT
    if (payload["schema"] != STATE_SCHEMA or type(payload["schema_version"]) is not int
            or payload["schema_version"] != STATE_SCHEMA_VERSION or payload["marker"] != ADMISSION_MARKER):
        return None, STATE_CORRUPT
    for field in ("inventory_fingerprint", "digest"):
        if type(payload[field]) is not str or _HEX64_RE.fullmatch(payload[field]) is None:
            return None, STATE_CORRUPT
    generation = payload["generation"]
    if not _bounded_int(generation, 0, MAX_GENERATION):
        return None, STATE_CORRUPT
    if type(payload["records"]) is not list or len(payload["records"]) > MAX_RECORDS:
        return None, STATE_CORRUPT
    try:
        if not hmac.compare_digest(payload["digest"], _digest(payload)):
            return None, STATE_CORRUPT
    except (TypeError, ValueError):
        return None, STATE_CORRUPT
    if not hmac.compare_digest(payload["inventory_fingerprint"], inv.fingerprint):
        return None, INVENTORY_MISMATCH
    records = []
    for raw in payload["records"]:
        record = _parse_record(raw, inv, generation)
        if record is None:
            return None, STATE_CORRUPT
        records.append(record)
    if not _state_consistent(records, inv):
        return None, STATE_CORRUPT
    return {"inventory_fingerprint": payload["inventory_fingerprint"], "generation": generation,
            "records": records}, None


def _state_payload(state: dict) -> dict:
    records = []
    for record in state["records"]:
        raw = dict(record)
        raw["resources"] = [list(pair) for pair in record["resources"]]
        raw["providers"] = [list(pair) for pair in record["providers"]]
        raw["writes"] = [[project_id, list(key)] for project_id, key in record["writes"]]
        records.append(raw)
    payload = {
        "schema": STATE_SCHEMA, "schema_version": STATE_SCHEMA_VERSION, "marker": ADMISSION_MARKER,
        "inventory_fingerprint": state["inventory_fingerprint"], "generation": state["generation"],
        "records": records,
    }
    payload["digest"] = _digest(payload)
    return payload


def _is_transient_replace_error(exc: OSError) -> bool:
    return isinstance(exc, PermissionError) and getattr(exc, "winerror", None) in _TRANSIENT_REPLACE_WINERRORS


def _replace(src: str, dst: str) -> None:
    for delay in _REPLACE_RETRY_DELAYS_SECONDS:
        try:
            os.replace(src, dst)
            return
        except OSError as exc:
            if not _is_transient_replace_error(exc):
                raise
        time.sleep(delay)
    os.replace(src, dst)


def _commit(root: Path, state: dict) -> Optional[str]:
    """Writes the whole state with one atomic replace. Returns None, or
    COMMIT_FAILED (previous state intact) / COMMIT_UNCERTAIN (replaced, but
    the directory entry may not be durable yet)."""
    data = (_canonical(_state_payload(state)) + "\n").encode("ascii")
    try:
        fd, tmp_name = tempfile.mkstemp(dir=str(root), prefix=TMP_PREFIX, suffix=".tmp")
    except OSError:
        return COMMIT_FAILED
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        _replace(tmp_name, str(root / STATE_FILENAME))
    except BaseException as exc:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        if isinstance(exc, OSError):
            return COMMIT_FAILED
        raise
    if os.name != "nt":
        try:
            dir_fd = os.open(str(root), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            return COMMIT_UNCERTAIN
    return None


def _run_locked(root: Path, timeout: float, body) -> tuple:
    lock, reason = _acquire_lock(root, timeout)
    if lock is None:
        return FAILED_CLOSED, {reason}, None, None
    try:
        return body()
    finally:
        lock.release()


# ---------------------------------------------------------------------------
# Decisions
# ---------------------------------------------------------------------------

def _decide_reserve(state: dict, inv: _Inventory, norm: dict, owner: str) -> tuple:
    """(outcome, reasons, new state or None). Pure over the loaded state."""
    records = state["records"]
    identity = norm["identity"]
    existing = next((r for r in records if _identity_of(r) == identity), None)
    if existing is not None:
        if existing["status"] == STATUS_RELEASED:
            return REFUSED, {IDENTITY_RELEASED}, None
        reasons = set()
        if not hmac.compare_digest(existing["content_fingerprint"], norm["fingerprint"]):
            reasons.add(IDENTITY_CONTENT_MISMATCH)
        if not hmac.compare_digest(existing["owner_digest"], owner):
            reasons.add(IDENTITY_OWNER_MISMATCH)
        if reasons:
            return REFUSED, reasons, None
        return ALREADY_RESERVED, set(), None
    if any((r["campaign_id"], r["node_id"]) == identity[:2] for r in _active(records)):
        return REFUSED, {NODE_ATTEMPT_ACTIVE}, None
    if len(records) >= MAX_RECORDS:
        return REFUSED, {RECORD_LIMIT_REACHED}, None
    used_resources, used_providers, active_keys = _usage(records)
    reasons = set()
    for ident, amount in norm["resources"]:
        if used_resources.get(ident, 0) + amount > inv.resources[ident]:
            reasons.add(RESOURCE_SATURATED)
    for ident, slots in norm["providers"]:
        if used_providers.get(ident, 0) + slots > inv.providers[ident]:
            reasons.add(PROVIDER_QUOTA_SATURATED)
    if any(cf.overlaps(key, other) for _, key in norm["writes"] for other in active_keys):
        reasons.add(WRITE_PATH_CONFLICT)
    if reasons:
        return WAITING, reasons, None
    generation = state["generation"] + 1
    record = {
        "campaign_id": identity[0], "node_id": identity[1], "attempt": identity[2], "status": STATUS_ACTIVE,
        "content_fingerprint": norm["fingerprint"], "owner_digest": owner, "resources": norm["resources"],
        "providers": norm["providers"], "writes": norm["writes"], "reserved_generation": generation,
        "released_generation": None,
    }
    return RESERVED, set(), {**state, "generation": generation, "records": records + [record]}


def _decide_release(state: dict, identity: tuple, owner: str) -> tuple:
    records = state["records"]
    index = next((i for i, r in enumerate(records) if _identity_of(r) == identity), None)
    if index is None:
        return REFUSED, {RESERVATION_UNKNOWN}, None
    record = records[index]
    if not hmac.compare_digest(record["owner_digest"], owner):
        return REFUSED, {OWNER_NOT_AUTHORIZED}, None
    if record["status"] == STATUS_RELEASED:
        return ALREADY_RELEASED, set(), None
    generation = state["generation"] + 1
    updated = list(records)
    updated[index] = {**record, "status": STATUS_RELEASED, "released_generation": generation}
    return RELEASED, set(), {**state, "generation": generation, "records": updated}


# ---------------------------------------------------------------------------
# Public operations
# ---------------------------------------------------------------------------

def _identity_echo(identity) -> dict:
    if _identity_reasons(identity):
        return {}
    return {"campaign_id": identity.campaign_id, "node_id": identity.node_id, "attempt": identity.attempt}


def _mutating_body(root: Path, inv: _Inventory, decide) -> Callable[[], tuple]:
    def body() -> tuple:
        entries = _entries_reason(root, require_state=True, locked=True)
        if entries:
            return FAILED_CLOSED, {entries}, None, None
        state, reason = _load_state(root, inv)
        if reason:
            return FAILED_CLOSED, {reason}, None, None
        outcome, reasons, new_state = decide(state)
        if new_state is None:
            return outcome, reasons, state["generation"], state
        commit_reason = _commit(root, new_state)
        if commit_reason:
            return FAILED_CLOSED, {commit_reason}, None, None
        return outcome, reasons, new_state["generation"], new_state
    return body


def initialize_state(state_root, inventory, *,
                     lock_timeout_seconds: float = DEFAULT_LOCK_TIMEOUT_SECONDS) -> AdmissionResult:
    """Binds an EMPTY, existing, dedicated directory to `inventory` (state
    generation 0, no records). Idempotent for the same inventory."""
    inv, reasons = _validate_inventory(inventory)
    if not _timeout_ok(lock_timeout_seconds):
        reasons.add(LOCK_TIMEOUT_INVALID)
    root, root_reason = _resolve_root(state_root, inv)
    if root_reason:
        reasons.add(root_reason)
    if reasons:
        return AdmissionResult(OP_INITIALIZE, REFUSED, _ordered(reasons))
    pre = _entries_reason(root, require_state=False, locked=False)
    if pre:
        return AdmissionResult(OP_INITIALIZE, FAILED_CLOSED, (pre,))

    def body() -> tuple:
        entries = _entries_reason(root, require_state=False, locked=True)
        if entries:
            return FAILED_CLOSED, {entries}, None, None
        if (root / STATE_FILENAME).exists():
            state, reason = _load_state(root, inv)
            if reason:
                return FAILED_CLOSED, {reason}, None, None
            return ALREADY_INITIALIZED, set(), state["generation"], state
        state = {"inventory_fingerprint": inv.fingerprint, "generation": 0, "records": []}
        commit_reason = _commit(root, state)
        if commit_reason:
            return FAILED_CLOSED, {commit_reason}, None, None
        return INITIALIZED, set(), 0, state

    outcome, codes, generation, _ = _run_locked(root, lock_timeout_seconds, body)
    return AdmissionResult(OP_INITIALIZE, outcome, _ordered(codes), generation=generation)


def reserve(state_root, inventory, request, owner_token, *,
            lock_timeout_seconds: float = DEFAULT_LOCK_TIMEOUT_SECONDS) -> AdmissionResult:
    """All-or-nothing reservation of `request` under `owner_token`. RESERVED /
    ALREADY_RESERVED are reservation data only - never an authorization."""
    inv, reasons = _validate_inventory(inventory)
    norm = None
    if inv is not None:
        norm, request_reasons = _normalize_request(request, inv)
        reasons |= request_reasons
    owner = _owner_digest(owner_token)
    if owner is None:
        reasons.add(OWNER_TOKEN_INVALID)
    if not _timeout_ok(lock_timeout_seconds):
        reasons.add(LOCK_TIMEOUT_INVALID)
    root, root_reason = _resolve_root(state_root, inv)
    if root_reason:
        reasons.add(root_reason)
    echo = _identity_echo(getattr(request, "identity", None)) if type(request) is AdmissionRequest else {}
    if reasons:
        return AdmissionResult(OP_RESERVE, REFUSED, _ordered(reasons), **echo)
    pre = _entries_reason(root, require_state=True, locked=False)
    if pre:
        return AdmissionResult(OP_RESERVE, FAILED_CLOSED, (pre,), **echo)
    body = _mutating_body(root, inv, lambda state: _decide_reserve(state, inv, norm, owner))
    outcome, codes, generation, _ = _run_locked(root, lock_timeout_seconds, body)
    return AdmissionResult(OP_RESERVE, outcome, _ordered(codes), generation=generation, **echo)


def release(state_root, inventory, identity, owner_token, *,
            lock_timeout_seconds: float = DEFAULT_LOCK_TIMEOUT_SECONDS) -> AdmissionResult:
    """Releases the reservation of `identity` iff `owner_token` is its
    owner's. Idempotent; never releases anything on anyone else's behalf."""
    inv, reasons = _validate_inventory(inventory)
    reasons |= _identity_reasons(identity)
    owner = _owner_digest(owner_token)
    if owner is None:
        reasons.add(OWNER_TOKEN_INVALID)
    if not _timeout_ok(lock_timeout_seconds):
        reasons.add(LOCK_TIMEOUT_INVALID)
    root, root_reason = _resolve_root(state_root, inv)
    if root_reason:
        reasons.add(root_reason)
    echo = _identity_echo(identity)
    if reasons:
        return AdmissionResult(OP_RELEASE, REFUSED, _ordered(reasons), **echo)
    pre = _entries_reason(root, require_state=True, locked=False)
    if pre:
        return AdmissionResult(OP_RELEASE, FAILED_CLOSED, (pre,), **echo)
    key = (identity.campaign_id, identity.node_id, identity.attempt)
    body = _mutating_body(root, inv, lambda state: _decide_release(state, key, owner))
    outcome, codes, generation, _ = _run_locked(root, lock_timeout_seconds, body)
    return AdmissionResult(OP_RELEASE, outcome, _ordered(codes), generation=generation, **echo)


def inspect_state(state_root, inventory, *,
                  lock_timeout_seconds: float = DEFAULT_LOCK_TIMEOUT_SECONDS) -> StateView:
    """Validated read under the same lock; never writes the state file."""
    inv, reasons = _validate_inventory(inventory)
    if not _timeout_ok(lock_timeout_seconds):
        reasons.add(LOCK_TIMEOUT_INVALID)
    root, root_reason = _resolve_root(state_root, inv)
    if root_reason:
        reasons.add(root_reason)
    if reasons:
        return StateView(REFUSED, _ordered(reasons))
    pre = _entries_reason(root, require_state=True, locked=False)
    if pre:
        return StateView(FAILED_CLOSED, (pre,))

    def body() -> tuple:
        entries = _entries_reason(root, require_state=True, locked=True)
        if entries:
            return FAILED_CLOSED, {entries}, None, None
        state, reason = _load_state(root, inv)
        if reason:
            return FAILED_CLOSED, {reason}, None, None
        return OBSERVED, set(), state["generation"], state

    outcome, codes, generation, state = _run_locked(root, lock_timeout_seconds, body)
    if outcome != OBSERVED:
        return StateView(outcome, _ordered(codes))
    used_resources, used_providers, _ = _usage(state["records"])
    return StateView(
        OBSERVED, (), generation,
        resources=tuple((i, used_resources.get(i, 0), cap) for i, cap in sorted(inv.resources.items())),
        providers=tuple((i, used_providers.get(i, 0), cap) for i, cap in sorted(inv.providers.items())),
        active=tuple(sorted(_identity_of(r) for r in _active(state["records"]))),
        released=tuple(sorted(_identity_of(r) for r in state["records"] if r["status"] == STATUS_RELEASED)),
    )
