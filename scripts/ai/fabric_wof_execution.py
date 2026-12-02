"""FAB-WOF-05B: governed, opt-in execution gateway with atomic admission -
HOST-ONLY, NOT GLOBALLY ACTIVATED, NOT WIRED INTO ANY CLI.

Answers ONE question: may this already-planned, host-authorized Work Order
(single) or DAG be handed to the NATIVE Director exactly once, now, under an
all-or-nothing admission reservation - and, afterwards, what does the native
Director say happened to it? It is an internal WOF component of Fabric: never
a second Runner, scheduler or Director. It never starts a process, never
reads provider output, never reconstructs success, never applies, merges or
promotes anything.

Reused contracts (projected, never duplicated)
----------------------------------------------
* Single Work Order: `fabric_wof_contract.project_authorized_spec` (draft +
  host policy + `HostAuthorization`) re-run from scratch on every call; the
  resulting `DirectorWorkOrderSpec` goes to `FabricDirectorService.submit`
  and `run` unchanged.
* DAG: `fabric_wof_dag_composer.plan_dag` / `project_dag` (re-planned and
  re-projected; a moved plan or projection fingerprint is stale), the native
  `blueprint_node_from_spec` mapping and `FabricDirectorService.
  submit_blueprint` / `run_blueprint`, whose own DAG_ALREADY_EXECUTED guard
  stays in force.
* Admission: `fabric_wof_admission.reserve` / `inspect_state` / `release`
  (all-or-nothing, cross-process, owner-token bound) against the ONE
  explicit root the pilot participants share.
* Budget: `fabric_resource_quota_budget.evaluate_budget` must be READY, and
  its request fingerprint must be the granted one.
* Usage: `fabric_wof_usage.AttemptUsageReceipt` / `project_budget_quantities`
  only (no raw envelope, no adapter change).
* Native truth: `result` / `evidence` / `result_blueprint` / `status`. The
  Director's `pipeline_id` and its projections are the source of truth; the
  gateway only correlates its identity with them.

Authority (fail closed, refused BEFORE any side effect)
------------------------------------------------------
* Disabled unless `GatewayConfig.enabled is True`; no default root exists.
* `ExecutionGrant` is host data binding identity (campaign, node, attempt),
  route, the submission digest (spec / DAG projection, so revision, draft
  digest, paths, acceptance commands and permissions), baseline, admission
  request, inventory and budget fingerprints, with a bounded validity window.
  AI_INFERENCE grants (model authority) and grants by the draft's own
  generator (self-approval) are refused. Previews, PREVIEW_ONLY / stale /
  invalid projections, unknown ownership (a worktree that is not a declared
  project root), write scopes not covered by the reserved write claims,
  providers without a reserved slot, understated DAG demands and
  credential-shaped text (Runner's own `redact` patterns, WOF-02 content
  patterns) or references to secret stores (`.env` family, WOF-02 sensitive
  segments and key-material suffixes, `credentials.json`-style files, in
  relative, absolute or `\\`-separated spelling) are refused. Detection is
  lexical over the projected spec: nothing it names is ever opened, and the
  refusal carries only the code.
* External lanes not integrated with the shared admission root are only host
  DATA (`ExternalOccupancy`: complete, short-lived, declared ids). Their
  units are added conservatively to the admission usage both before and
  after reserving; their write claims must not touch ours. The post-reserve
  check reads every active admission reservation (ours exactly once, every
  other participant's included) plus the snapshot, so of two cooperating
  participants racing on the same snapshot the later one always sees the
  earlier (both may back off: safe, not live). External units are NOT part
  of admission's atomic decision: a lane that grows after its snapshot is
  not excluded, and no second read removes that race. Missing, stale,
  incomplete or undeclared data denies execution. No global exclusion
  against non-cooperating lanes is claimed (`global_exclusion_claimed` is
  constant False), and their roots are never opened.

Durable correlation and the transaction boundary
------------------------------------------------
Native state has no record of "the gateway intends to submit identity X", so
a MINIMAL correlation record lives in a dedicated gateway root (only
`wof_gateway_correlation.json` and `queue.lock`, the same OS lock, atomic
replace and digest discipline as WOF-05A1). It is not an execution ledger:
it stores identity, submission digest, owner digest, phase, the native
`pipeline_id` / worker ids / manifest digest and two timestamps. Runner
history stays the Runner's.

Order of effects in `submit` (admission root A, gateway root G, Director D):
  1. read-only checks (contracts, grant, budget, occupancy, inventory via
     `inspect_state`); any refusal writes nothing;
  2. A: reserve (all-or-nothing; WAITING writes nothing);
  3. G: atomic create-if-absent claim (phase CLAIMED). Losing the claim race
     returns the existing state and NEVER releases A (the winner owns it);
  4. post-claim capacity check including external occupancy, then a final
     revalidation with a fresh clock; failure -> G ABANDONED, then A release;
  5. D: submit / submit_blueprint (prepares only) and verification of the
     persisted manifest against the authorized material; failure -> abandon;
  6. G: CLAIMED -> DISPATCHED with the native pipeline_id, BEFORE run;
  7. D: run / run_blueprint (Runner keeps every final control);
  8. G: DISPATCHED -> RUN_RETURNED. The reservation is RETAINED.
A, G and D are separate roots: there is no cross-root transaction and NO
exactly-once guarantee (`exactly_once_guaranteed` is constant False). What
holds instead: (a) D.run is only ever called after G durably records
DISPATCHED for that identity and digest, and never again for it; (b) a
crash between 3 and 6 leaves CLAIMED -> "uncertain, reconciliation
required" (D.submit may have prepared an orphan, never-run directory); a
crash between 6 and 8, or an exception from run, leaves DISPATCHED /
OUTCOME_UNCERTAIN -> native state decides; (c) a crash between 2 and 3
leaves an ACTIVE reservation without a claim; retrying with the same token
is idempotent (ALREADY_RESERVED). Nothing is ever re-submitted, and nothing
is released by time.

Release (`release`) requires: a correlation record owned by the caller's
token; either an ABANDONED (provably never dispatched) record, or a native
TERMINAL proof (every worker in Runner's TERMINAL_STATES under a terminal
pipeline status, bound to the recorded pipeline/manifest) plus no Runner
process evidence that is not `confirmed_dead`, plus a fresh host
`QuiescenceAttestation` for that pipeline (no live processes, worktree
leases released) observed after dispatch. Admission is released first and
then G is marked RELEASED; both steps are idempotent.

Explicit gaps (typed, not worked around)
----------------------------------------
* No public native API binds a SINGLE run's Runner state to its Director
  manifest (`_prior_completion_contract` is private) nor proves process-tree
  absence / lease freedom for DAG workers read-only: hence the host
  attestation and the recorded manifest digest. A writer with access to the
  Director state root can still forge single-run state.
* `DirectorRunHandle` is not persisted by the Director in a reloadable way,
  so a CLAIMED record after a crash cannot be proven unsubmitted; it stays
  RECONCILIATION_REQUIRED (selective recovery / WO-FIX are out of scope).
* Usage receipts are accepted and projected, not stored (durable export is
  WOF-07). Global activation, CLI wiring and live pilots are not authorized.
"""

from __future__ import annotations

import dataclasses
import hashlib
import hmac
import json
import os
import re
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

try:
    from scripts.ai import claude_queue as queue
    from scripts.ai import fabric_dag_blueprint as bp
    from scripts.ai import fabric_director as director
    from scripts.ai import fabric_resource_quota_budget as bg
    from scripts.ai import fabric_scheduler_conflicts as cf
    from scripts.ai import fabric_wof_admission as adm
    from scripts.ai import fabric_wof_context as ctx
    from scripts.ai import fabric_wof_contract as wof
    from scripts.ai import fabric_wof_dag_composer as dc
    from scripts.ai import fabric_wof_usage as usage
    from scripts.ai import runner_pipeline as pipeline
    from scripts.ai import runner_provider_availability as availability
    from scripts.ai import runner_providers as providers
except ImportError:  # pragma: no cover - direct script execution
    import claude_queue as queue  # type: ignore[no-redef]
    import fabric_dag_blueprint as bp  # type: ignore[no-redef]
    import fabric_director as director  # type: ignore[no-redef]
    import fabric_resource_quota_budget as bg  # type: ignore[no-redef]
    import fabric_scheduler_conflicts as cf  # type: ignore[no-redef]
    import fabric_wof_admission as adm  # type: ignore[no-redef]
    import fabric_wof_context as ctx  # type: ignore[no-redef]
    import fabric_wof_contract as wof  # type: ignore[no-redef]
    import fabric_wof_dag_composer as dc  # type: ignore[no-redef]
    import fabric_wof_usage as usage  # type: ignore[no-redef]
    import runner_pipeline as pipeline  # type: ignore[no-redef]
    import runner_provider_availability as availability  # type: ignore[no-redef]
    import runner_providers as providers  # type: ignore[no-redef]

GATEWAY_MARKER = "WOF05B_GATEWAY_HOST_OPT_IN_NOT_GLOBAL_NOT_A_SECOND_RUNNER"
STATE_SCHEMA = "wof05b-gateway-correlation-state-v1"
STATE_SCHEMA_VERSION = 1
GRANT_SCHEMA = "wof05b-execution-grant-v1"
STATE_FILENAME = "wof_gateway_correlation.json"
LOCK_FILENAME = queue.LOCK_FILENAME
TMP_PREFIX = ".wof-gw-tmp-"

ROUTE_SINGLE = dc.ROUTE_SINGLE_WORK_ORDER
ROUTE_DAG = dc.ROUTE_DAG
ROUTES = (ROUTE_SINGLE, ROUTE_DAG)

GRANT_SOURCES = ("HOST", "HUMAN")
MAX_GRANT_SECONDS = 3600
MAX_OCCUPANCY_SECONDS = 900
MAX_ATTESTATION_AGE_SECONDS = 600
MAX_RECORDS = adm.MAX_RECORDS
MAX_STATE_BYTES = adm.MAX_STATE_BYTES
MAX_LANES = 32

# Durable phases of one correlation record.
PHASE_CLAIMED = "CLAIMED"
PHASE_ABANDONED = "ABANDONED_BEFORE_DISPATCH"
PHASE_DISPATCHED = "DISPATCHED"
PHASE_OUTCOME_UNCERTAIN = "OUTCOME_UNCERTAIN"
PHASE_RUN_RETURNED = "RUN_RETURNED"
PHASE_RELEASED = "RELEASED"
PHASES = (PHASE_CLAIMED, PHASE_ABANDONED, PHASE_DISPATCHED, PHASE_OUTCOME_UNCERTAIN, PHASE_RUN_RETURNED,
          PHASE_RELEASED)
_DISPATCHED_PHASES = (PHASE_DISPATCHED, PHASE_OUTCOME_UNCERTAIN, PHASE_RUN_RETURNED)
_TRANSITIONS = {
    PHASE_CLAIMED: (PHASE_DISPATCHED, PHASE_ABANDONED),
    PHASE_DISPATCHED: (PHASE_OUTCOME_UNCERTAIN, PHASE_RUN_RETURNED, PHASE_RELEASED),
    PHASE_OUTCOME_UNCERTAIN: (PHASE_RUN_RETURNED, PHASE_RELEASED),
    PHASE_RUN_RETURNED: (PHASE_RELEASED,),
    PHASE_ABANDONED: (PHASE_RELEASED,),
    PHASE_RELEASED: (),
}

# Submission states reported to the host.
SUBMISSION_NOT_SENT = "NOT_SENT"
SUBMISSION_SENT_KNOWN = "SENT_KNOWN"
SUBMISSION_UNCERTAIN = "UNCERTAIN"
SUBMISSION_TERMINAL_PROVEN = "TERMINAL_PROVEN"

# Outcomes.
REFUSED = "REFUSED"
WAITING = "WAITING"
FAILED_CLOSED = "FAILED_CLOSED"
ABANDONED_BEFORE_DISPATCH = "ABANDONED_BEFORE_DISPATCH"
RUN_RETURNED = "RUN_RETURNED"
RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"
ALREADY_SUBMITTED = "ALREADY_SUBMITTED"
OBSERVED = "OBSERVED"
RETAINED = "RETAINED"
RELEASED = "RELEASED"
ALREADY_RELEASED = "ALREADY_RELEASED"
INITIALIZED = "INITIALIZED"
ALREADY_INITIALIZED = "ALREADY_INITIALIZED"
ACCEPTED = "ACCEPTED"

# Reasons (native codes are carried verbatim with a "wof:", "composer:",
# "admission:", "budget:" or "director:" prefix).
GATEWAY_DISABLED = "GATEWAY_DISABLED"
CONFIG_NOT_TYPED = "CONFIG_NOT_TYPED"
DIRECTOR_NOT_NATIVE = "DIRECTOR_NOT_NATIVE"
GATEWAY_ROOT_INVALID = "GATEWAY_ROOT_INVALID"
GATEWAY_ROOT_NOT_ISOLATED = "GATEWAY_ROOT_NOT_ISOLATED"
LOCK_TIMEOUT_INVALID = "LOCK_TIMEOUT_INVALID"
OWNER_TOKEN_INVALID = "OWNER_TOKEN_INVALID"
REQUEST_NOT_TYPED = "REQUEST_NOT_TYPED"
IDENTITY_INVALID = "IDENTITY_INVALID"
SUBMISSION_NOT_TYPED = "SUBMISSION_NOT_TYPED"
PREVIEW_NOT_EXECUTABLE = "PREVIEW_NOT_EXECUTABLE"
ROUTE_MISMATCH = "ROUTE_MISMATCH"
WOF_VALIDATION_REFUSED = "WOF_VALIDATION_REFUSED"
WOF_AUTHORITY_REFUSED = "WOF_AUTHORITY_REFUSED"
PROJECTION_STALE = "PROJECTION_STALE"
PROJECTION_INVALID = "PROJECTION_INVALID"
CAPACITY_SATURATED = "CAPACITY_SATURATED"
SELF_APPROVAL_REFUSED = "SELF_APPROVAL_REFUSED"
MODEL_AUTHORITY_REFUSED = "MODEL_AUTHORITY_REFUSED"
GRANT_NOT_TYPED = "GRANT_NOT_TYPED"
GRANT_INVALID = "GRANT_INVALID"
GRANT_NOT_YET_VALID = "GRANT_NOT_YET_VALID"
GRANT_EXPIRED = "GRANT_EXPIRED"
IDENTITY_MISMATCH = "IDENTITY_MISMATCH"
MATERIAL_CHANGED = "MATERIAL_CHANGED"
BASELINE_MISMATCH = "BASELINE_MISMATCH"
ADMISSION_CHANGED = "ADMISSION_CHANGED"
INVENTORY_CHANGED = "INVENTORY_CHANGED"
BUDGET_NOT_TYPED = "BUDGET_NOT_TYPED"
BUDGET_INVALID = "BUDGET_INVALID"
BUDGET_UNKNOWN = "BUDGET_UNKNOWN"
BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
BUDGET_REFUSED = "BUDGET_REFUSED"
BUDGET_CHANGED = "BUDGET_CHANGED"
OCCUPANCY_NOT_TYPED = "OCCUPANCY_NOT_TYPED"
OCCUPANCY_INVALID = "OCCUPANCY_INVALID"
OCCUPANCY_INCOMPLETE = "OCCUPANCY_INCOMPLETE"
OCCUPANCY_STALE = "OCCUPANCY_STALE"
OCCUPANCY_UNDECLARED = "OCCUPANCY_UNDECLARED"
EXTERNAL_WRITE_CONFLICT = "EXTERNAL_WRITE_CONFLICT"
EXTERNAL_CAPACITY_EXHAUSTED = "EXTERNAL_CAPACITY_EXHAUSTED"
OWNERSHIP_UNKNOWN = "OWNERSHIP_UNKNOWN"
WRITE_PATHS_NOT_RESERVED = "WRITE_PATHS_NOT_RESERVED"
PROVIDER_SLOT_NOT_RESERVED = "PROVIDER_SLOT_NOT_RESERVED"
DEMAND_UNDERSTATED = "DEMAND_UNDERSTATED"
SENSITIVE_DATA_REFUSED = "SENSITIVE_DATA_REFUSED"
WORK_ORDER_FILE_CHANGED = "WORK_ORDER_FILE_CHANGED"
# Correlation store.
STATE_MISSING = "STATE_MISSING"
STATE_ROOT_NOT_DEDICATED = "STATE_ROOT_NOT_DEDICATED"
STATE_ROOT_UNREADABLE = "STATE_ROOT_UNREADABLE"
STATE_INTERRUPTED_WRITE = "STATE_INTERRUPTED_WRITE"
STATE_UNREADABLE = "STATE_UNREADABLE"
STATE_CORRUPT = "STATE_CORRUPT"
LOCK_UNAVAILABLE = "LOCK_UNAVAILABLE"
LOCK_UNCERTAIN = "LOCK_UNCERTAIN"
COMMIT_FAILED = "COMMIT_FAILED"
COMMIT_UNCERTAIN = "COMMIT_UNCERTAIN"
RECORD_LIMIT_REACHED = "RECORD_LIMIT_REACHED"
TRANSITION_CONFLICT = "TRANSITION_CONFLICT"
# Deduplication.
IDENTITY_MATERIAL_CHANGE = "IDENTITY_MATERIAL_CHANGE"
OWNER_MISMATCH = "OWNER_MISMATCH"
IDENTITY_ABANDONED = "IDENTITY_ABANDONED"
IDENTITY_RELEASED = "IDENTITY_RELEASED"
SUBMISSION_IN_FLIGHT_OR_INTERRUPTED = "SUBMISSION_IN_FLIGHT_OR_INTERRUPTED"
SUBMISSION_OUTCOME_UNCERTAIN = "SUBMISSION_OUTCOME_UNCERTAIN"
ALREADY_DISPATCHED = "ALREADY_DISPATCHED"
# Director / native.
DIRECTOR_SUBMIT_FAILED = "DIRECTOR_SUBMIT_FAILED"
MANIFEST_INVALID = "MANIFEST_INVALID"
MANIFEST_DRIFT = "MANIFEST_DRIFT"
RUN_RAISED = "RUN_RAISED"
NATIVE_STATE_ABSENT = "NATIVE_STATE_ABSENT"
NATIVE_UNREADABLE = "NATIVE_UNREADABLE"
NATIVE_BINDING_MISMATCH = "NATIVE_BINDING_MISMATCH"
NATIVE_NOT_TERMINAL = "NATIVE_NOT_TERMINAL"
PROCESS_NOT_CONFIRMED_DEAD = "PROCESS_NOT_CONFIRMED_DEAD"
# Release / usage.
RECORD_UNKNOWN = "RECORD_UNKNOWN"
NOT_DISPATCHED = "NOT_DISPATCHED"
QUIESCENCE_REQUIRED = "QUIESCENCE_REQUIRED"
QUIESCENCE_INVALID = "QUIESCENCE_INVALID"
QUIESCENCE_STALE = "QUIESCENCE_STALE"
ADMISSION_RELEASE_FAILED = "ADMISSION_RELEASE_FAILED"
USAGE_NOT_TYPED = "USAGE_NOT_TYPED"
RAW_ENVELOPE_REFUSED = "RAW_ENVELOPE_REFUSED"
USAGE_BINDING_MISMATCH = "USAGE_BINDING_MISMATCH"
USAGE_PROVIDER_MISMATCH = "USAGE_PROVIDER_MISMATCH"
WORKER_UNKNOWN = "WORKER_UNKNOWN"

USAGE_KNOWN = "KNOWN"
USAGE_PARTIAL = "PARTIAL"
USAGE_UNKNOWN = "UNKNOWN"

TERMINAL_PIPELINE_STATUSES = frozenset({
    pipeline.PipelineStatus.SUCCESS.value, pipeline.PipelineStatus.PARTIAL.value,
    pipeline.PipelineStatus.BLOCKED.value, pipeline.PipelineStatus.FAILED.value,
    pipeline.PipelineStatus.CANCELLED.value,
})
TERMINAL_WORKER_STATES = frozenset(s.value for s in pipeline.TERMINAL_STATES)

_TOKEN_RE = re.compile(r"[0-9a-f]{64}")
_HEX_ID_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_SAFE_ID_RE = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]{0,63}")
_LABEL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,127}")
# Exactly the shape `FabricDirectorService._generate_pipeline_id` produces.
_PIPELINE_ID_RE = re.compile(r"fdb-[0-9a-z-]{1,60}")
# Lexical secret-reference detection (never opens what it names). Tokens are
# split on whitespace, quoting, assignment and list punctuation (":" too, so a
# drive letter or URL scheme separates), then into `/` or `\` segments.
_TOKEN_SPLIT_RE = re.compile(r"[\s=,;:'\"`()<>\[\]{}|]+")
_PATH_SEP_RE = re.compile(r"[\\/]+")
# WOF-02 `_SENSITIVE_SUFFIXES` restricted to key material: data-export
# suffixes are sensitive as context ORIGINS, not as words in a Work Order.
# `.key` / `.token` also name attributes (`obj.key`), so they need a path.
_KEY_MATERIAL_SUFFIXES = (".holded-token", ".jks", ".kdbx", ".keystore", ".p12", ".pem", ".pfx", ".ppk")
_PATH_ONLY_SUFFIXES = (".key", ".token")
_SECRET_STEMS = frozenset({"credentials", "secrets"})
_CONFIG_EXTENSIONS = frozenset({"cfg", "conf", "env", "ini", "json", "properties", "toml", "txt", "xml", "yaml", "yml"})
_GLOB_CHARS = frozenset("*?[]{}")

_STATE_KEYS = frozenset({"schema", "schema_version", "marker", "generation", "records", "digest"})
_RECORD_KEYS = frozenset({
    "campaign_id", "node_id", "attempt", "route", "submission_digest", "owner_digest", "phase", "pipeline_id",
    "workers", "manifest_sha256", "claimed_at_utc", "dispatched_at_utc", "admission_released", "generation",
})


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GatewayConfig:
    """Host opt-in. `admission_root` is the root shared by the pilot
    participants (WOF-05A1); `gateway_root` is a dedicated, empty-initialized
    directory for correlation only. Disabled unless `enabled is True`."""
    admission_root: str
    gateway_root: str
    inventory: "adm.AdmissionInventory"
    enabled: bool = False
    lock_timeout_seconds: float = adm.DEFAULT_LOCK_TIMEOUT_SECONDS


@dataclass(frozen=True)
class SingleSubmission:
    draft: "wof.WorkOrderDraft"
    policy: "wof.HostExecutionPolicy"
    authorization: "wof.HostAuthorization"


@dataclass(frozen=True)
class DagSubmission:
    """An already-planned and projected DAG: the host passes the reviewed
    plan and projection fingerprints; both are recomputed and must match."""
    proposal: "dc.DagProposal"
    context: "dc.HostPlanningContext"
    materials: tuple
    plan_fingerprint: str
    projection_fingerprint: str


@dataclass(frozen=True)
class LaneOccupancy:
    """Upper bound of what one non-integrated lane may occupy, in admission
    types (ResourceDemand / ProviderDemand / WriteClaim)."""
    lane_id: str
    resources: tuple = ()
    providers: tuple = ()
    writes: tuple = ()


@dataclass(frozen=True)
class ExternalOccupancy:
    """Trusted host observation of every lane NOT using the shared admission
    root. `complete` is the host's claim that `lanes` lists all of them."""
    observed_at_utc: str
    valid_until_utc: str
    lanes: tuple
    complete: bool


@dataclass(frozen=True)
class ExecutionGrant:
    """Explicit host execution authorization for exactly one submission.
    Data only: no signature is verified or invented here."""
    grant_id: str
    campaign_id: str
    node_id: str
    attempt: int
    route: str
    submission_digest: str
    baseline_sha: str
    admission_fingerprint: str
    inventory_fingerprint: str
    budget_fingerprint: str
    granted_by: str
    source: str
    granted_at_utc: str
    expires_at_utc: str
    schema: str = GRANT_SCHEMA


@dataclass(frozen=True)
class ExecutionRequest:
    submission: object
    admission: "adm.AdmissionRequest"
    budget: "bg.BudgetRequest"
    occupancy: ExternalOccupancy
    grant: ExecutionGrant


@dataclass(frozen=True)
class QuiescenceAttestation:
    """Host verification, after the native terminal state, that no process
    of `pipeline_id` is alive and its worktree leases are released."""
    pipeline_id: str
    attested_by: str
    source: str
    observed_at_utc: str
    no_live_processes: bool
    leases_released: bool


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------

class _GatewayGuarantees:
    """Read-only constants (not dataclass fields, so no constructor or
    `dataclasses.replace` can set them)."""

    @property
    def exactly_once_guaranteed(self) -> bool:
        return False

    @property
    def global_exclusion_claimed(self) -> bool:
        return False

    @property
    def globally_activated(self) -> bool:
        return False

    @property
    def success_reconstructed(self) -> bool:
        return False

    @property
    def promoted(self) -> bool:
        return False

    @property
    def merged(self) -> bool:
        return False

    @property
    def changes_applied(self) -> bool:
        return False


@dataclass(frozen=True)
class GrantBasis(_GatewayGuarantees):
    """What a host grant must bind, recomputed from the submission. Data for
    the host's decision; never itself an authorization."""
    route: Optional[str]
    submission_digest: Optional[str]
    baseline_sha: Optional[str]
    admission_fingerprint: Optional[str]
    inventory_fingerprint: Optional[str]
    budget_fingerprint: Optional[str]
    reasons: tuple = ()


@dataclass(frozen=True)
class NativeObservation:
    """What the native Director projections say about one dispatched
    pipeline. `summary` is the native object, unchanged."""
    route: str
    pipeline_id: str
    present: bool
    terminal: bool
    pipeline_status: Optional[str]
    worker_states: tuple
    reasons: tuple
    summary: object = dataclasses.field(default=None, compare=False)


@dataclass(frozen=True)
class GatewayResult(_GatewayGuarantees):
    operation: str
    outcome: str
    reasons: tuple = ()
    submission_state: Optional[str] = None
    campaign_id: Optional[str] = None
    node_id: Optional[str] = None
    attempt: Optional[int] = None
    route: Optional[str] = None
    phase: Optional[str] = None
    pipeline_id: Optional[str] = None
    worker_ids: tuple = ()
    reservation_retained: bool = False
    native: Optional[NativeObservation] = None

    @property
    def reconciliation_required(self) -> bool:
        return self.submission_state == SUBMISSION_UNCERTAIN


@dataclass(frozen=True)
class GatewayRecordView:
    campaign_id: str
    node_id: str
    attempt: int
    route: str
    phase: str
    pipeline_id: Optional[str]
    worker_ids: tuple
    admission_released: bool


@dataclass(frozen=True)
class UsageIntake(_GatewayGuarantees):
    """A typed receipt checked against the native binding and projected onto
    FCP-10B-02 quantities. Unknown is never zero and never success."""
    outcome: str
    reasons: tuple = ()
    execution_id: Optional[str] = None
    attempt: Optional[int] = None
    status: Optional[str] = None
    quantities: tuple = ()
    gaps: tuple = ()
    receipt_fingerprint: Optional[str] = None

    @property
    def counts_as_zero(self) -> bool:
        return False

    @property
    def implies_success(self) -> bool:
        return False


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _canonical(payload) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sorted(reasons) -> tuple:
    return tuple(sorted(set(reasons)))


def _owner_digest(token) -> Optional[str]:
    if type(token) is not str or _TOKEN_RE.fullmatch(token) is None:
        return None
    return _sha256("wof05b-owner:" + token)


def _parse_utc(text) -> Optional[datetime]:
    if type(text) is not str or not 0 < len(text) <= 40:
        return None
    try:
        value = datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)
    except ValueError:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        return None
    return value


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _safe_id(value) -> bool:
    return type(value) is str and _SAFE_ID_RE.fullmatch(value) is not None


def _identity_tuple(identity) -> Optional[tuple]:
    if (type(identity) is not adm.ReservationIdentity or not _safe_id(identity.campaign_id)
            or not _safe_id(identity.node_id) or type(identity.attempt) is not int
            or not 1 <= identity.attempt <= adm.MAX_ATTEMPT):
        return None
    return identity.campaign_id, identity.node_id, identity.attempt


def admission_fingerprint(request) -> str:
    """sha256 of the canonical typed admission request."""
    if type(request) is not adm.AdmissionRequest:
        raise TypeError("admission_fingerprint accepts only an AdmissionRequest")
    return _sha256(_canonical(dataclasses.asdict(request)))


def inventory_fingerprint(inventory) -> str:
    if type(inventory) is not adm.AdmissionInventory:
        raise TypeError("inventory_fingerprint accepts only an AdmissionInventory")
    return _sha256(_canonical(dataclasses.asdict(inventory)))


def execution_id_for(pipeline_id: str, worker_id: str) -> str:
    """Deterministic FCP-10A-01 execution id of one native worker. Dotted
    into short segments so it is never credential-shaped for `redact`."""
    digest = _sha256(f"{pipeline_id}/{worker_id}")
    return f"wofx.{digest[:24]}.{digest[24:40]}"


def _secret_reference(token: str) -> bool:
    """One token names a secret store: a dotenv file (`.env`, `.env.*`,
    `.envrc`), a WOF-02 sensitive segment (`.ssh`, `.aws`, `id_rsa`, ...;
    the plain words `credentials` / `secrets` only inside a path), a
    `credentials.json`-style config file or key material. Relative,
    absolute and `\\`-separated spellings alike; purely lexical."""
    segments = [s for s in _PATH_SEP_RE.split(token.casefold().rstrip(".")) if s not in ("", ".", "..")]
    if not segments:
        return False
    pathish = _PATH_SEP_RE.search(token) is not None or segments[0].startswith(".")
    for seg in segments:
        if seg == ".env" or seg.startswith(".env.") or seg == ".envrc":
            return True
        if seg in ctx._SENSITIVE_SEGMENTS and (pathish or seg.startswith("id_")):
            return True
        stem, _, ext = seg.partition(".")
        if stem in _SECRET_STEMS and ext in _CONFIG_EXTENSIONS:
            return True
    last = segments[-1]
    if any(last.endswith(s) and last != s for s in _KEY_MATERIAL_SUFFIXES):
        return True
    return pathish and any(last.endswith(s) and last != s for s in _PATH_ONLY_SUFFIXES)


def _sensitive(text) -> bool:
    """Credential-shaped content per the Runner's own `redact` patterns and
    WOF-02's content patterns, line by line, after masking the full-length
    hex identifiers WOF itself renders (digests, baselines); plus any token
    referencing a secret store (`_secret_reference`). Only the verdict is
    returned: callers report a code, never the matched value."""
    if not isinstance(text, str):
        return False
    for line in text.splitlines() or [text]:
        if any(_secret_reference(token) for token in _TOKEN_SPLIT_RE.split(line)):
            return True
        masked = " ".join(
            "0" if _HEX_ID_RE.fullmatch(token.strip("`'\"()[]{}<>,;.")) else token for token in line.split()
        )
        if availability.redact(masked, limit=len(masked) + 1) != masked or ctx._sensitive_content(masked):
            return True
    return False


def _spec_sensitive(spec) -> bool:
    texts = [spec.work_order_text, spec.worktree, spec.model or ""]
    texts += list(spec.authorize_paths) + list(spec.acceptance_commands) + list(spec.required_capabilities)
    texts += [v for v in spec.metadata.values() if isinstance(v, str)]
    return any(_sensitive(t) for t in texts)


def _literal_prefix(rel: str) -> str:
    out = []
    for part in rel.split("/"):
        if set(part) & _GLOB_CHARS:
            break
        out.append(part)
    return "/".join(out)


def _fold(text: str) -> str:
    return text.casefold() if os.name == "nt" else text


def _covered(path: str, claims) -> bool:
    """A scope entry is covered when a reserved claim equals or encloses its
    literal prefix (a glob without one needs the whole project, ".")."""
    prefix = _fold(_literal_prefix(path))
    for claim in claims:
        if claim == ".":
            return True
        if prefix and (prefix == _fold(claim) or prefix.startswith(_fold(claim) + "/")):
            return True
    return False


def _paths_overlap(a: str, b: str) -> bool:
    if a == "." or b == ".":
        return True
    a, b = _fold(a), _fold(b)
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def _project_of(worktree, inventory) -> Optional[str]:
    reasons, key = cf.target_key(worktree) if isinstance(worktree, str) else ({"x"}, None)
    if reasons:
        return None
    for project in inventory.projects:
        if type(project) is not adm.ProjectRoot or project.link_state != cf.LINK_NONE:
            continue
        p_reasons, p_key = cf.target_key(project.root)
        if not p_reasons and p_key == key:
            return project.project_id
    return None


def _resolve_dir(path) -> Optional[Path]:
    """Same spelling rules as WOF-05A1: absolute, existing, non-link and
    canonically spelled, so no alias can name a shared root."""
    text = str(path) if isinstance(path, Path) else path
    if type(text) is not str or not 0 < len(text) <= adm.MAX_ROOT_CHARS or "\0" in text or not os.path.isabs(text):
        return None
    try:
        if os.path.islink(text) or not os.path.isdir(text):
            return None
        real = os.path.realpath(text)
    except (OSError, ValueError):
        return None
    if os.path.normcase(real) not in (os.path.normcase(text), os.path.normcase(text.rstrip("\\/"))):
        return None
    return Path(real)


def _overlaps_path(a: Path, b) -> bool:
    if b is None:
        return False
    ra, ka = cf.target_key(str(a))
    rb, kb = cf.target_key(str(Path(b).resolve()))
    if ra or rb:
        return True
    return cf.overlaps(ka, kb)


# ---------------------------------------------------------------------------
# Correlation store (dedicated root, OS lock, one atomic replace per change)
# ---------------------------------------------------------------------------

def _entries_reason(root: Path, *, require_state: bool, locked: bool) -> Optional[str]:
    try:
        names = os.listdir(root)
        if any(name.startswith(TMP_PREFIX) for name in names):
            if locked:
                return STATE_INTERRUPTED_WRITE
            names = [name for name in names if not name.startswith(TMP_PREFIX)]
        if set(names) - {STATE_FILENAME, LOCK_FILENAME}:
            return STATE_ROOT_NOT_DEDICATED
        for name in names:
            if not os.path.isfile(root / name) or os.path.islink(root / name):
                return STATE_ROOT_NOT_DEDICATED
    except OSError:
        return STATE_ROOT_UNREADABLE
    if require_state and STATE_FILENAME not in names:
        return STATE_MISSING
    return None


def _acquire_lock(root: Path, timeout: float) -> tuple:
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
            time.sleep(0.02)
        except OSError:
            return None, LOCK_UNCERTAIN


def _state_digest(payload: dict) -> str:
    return _sha256(_canonical({k: v for k, v in payload.items() if k != "digest"}))


def _valid_record(raw) -> bool:
    if type(raw) is not dict or set(raw) != _RECORD_KEYS:
        return False
    if not (_safe_id(raw["campaign_id"]) and _safe_id(raw["node_id"]) and type(raw["attempt"]) is int
            and 1 <= raw["attempt"] <= adm.MAX_ATTEMPT):
        return False
    if raw["route"] not in ROUTES or raw["phase"] not in PHASES:
        return False
    for name in ("submission_digest", "owner_digest"):
        if type(raw[name]) is not str or _TOKEN_RE.fullmatch(raw[name]) is None:
            return False
    if type(raw["admission_released"]) is not bool or type(raw["generation"]) is not int:
        return False
    if _parse_utc(raw["claimed_at_utc"]) is None:
        return False
    pid, workers = raw["pipeline_id"], raw["workers"]
    if pid is not None and (type(pid) is not str or _PIPELINE_ID_RE.fullmatch(pid) is None):
        return False
    if type(workers) is not list or any(
            type(w) is not list or len(w) != 2 or not all(type(x) is str for x in w) for w in workers):
        return False
    sha = raw["manifest_sha256"]
    if sha is not None and (type(sha) is not str or _TOKEN_RE.fullmatch(sha) is None):
        return False
    dispatched = raw["dispatched_at_utc"]
    if raw["phase"] in _DISPATCHED_PHASES or (raw["phase"] == PHASE_RELEASED and dispatched is not None):
        if pid is None or not workers or sha is None or _parse_utc(dispatched) is None:
            return False
    elif dispatched is not None:
        return False
    if raw["phase"] == PHASE_CLAIMED and (pid is not None or workers or raw["admission_released"]):
        return False
    if raw["phase"] == PHASE_RELEASED and not raw["admission_released"]:
        return False
    return True


def _load(root: Path) -> tuple:
    try:
        with open(root / STATE_FILENAME, "rb") as fh:
            data = fh.read(MAX_STATE_BYTES + 1)
    except OSError:
        return None, STATE_UNREADABLE
    if len(data) > MAX_STATE_BYTES:
        return None, STATE_CORRUPT
    try:
        payload = json.loads(data.decode("utf-8"), object_pairs_hook=adm._reject_duplicate_keys,
                             parse_constant=adm._reject_constant)
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None, STATE_CORRUPT
    if type(payload) is not dict or set(payload) != _STATE_KEYS:
        return None, STATE_CORRUPT
    if (payload["schema"], payload["schema_version"], payload["marker"]) != (
            STATE_SCHEMA, STATE_SCHEMA_VERSION, GATEWAY_MARKER):
        return None, STATE_CORRUPT
    if type(payload["generation"]) is not int or type(payload["records"]) is not list:
        return None, STATE_CORRUPT
    if type(payload["digest"]) is not str or not hmac.compare_digest(payload["digest"], _state_digest(payload)):
        return None, STATE_CORRUPT
    records = payload["records"]
    if len(records) > MAX_RECORDS or not all(_valid_record(r) for r in records):
        return None, STATE_CORRUPT
    keys = [(r["campaign_id"], r["node_id"], r["attempt"]) for r in records]
    if len(set(keys)) != len(keys):
        return None, STATE_CORRUPT
    return {"generation": payload["generation"], "records": records}, None


def _commit(root: Path, state: dict) -> Optional[str]:
    payload = {"schema": STATE_SCHEMA, "schema_version": STATE_SCHEMA_VERSION, "marker": GATEWAY_MARKER,
               "generation": state["generation"], "records": state["records"]}
    payload["digest"] = _state_digest(payload)
    data = (_canonical(payload) + "\n").encode("ascii")
    try:
        fd, tmp_name = tempfile.mkstemp(dir=str(root), prefix=TMP_PREFIX, suffix=".tmp")
    except OSError:
        return COMMIT_FAILED
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        adm._replace(tmp_name, str(root / STATE_FILENAME))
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


class _Store:
    def __init__(self, root: Path, timeout: float):
        self.root = root
        self.timeout = timeout

    def _locked(self, body) -> tuple:
        pre = _entries_reason(self.root, require_state=True, locked=False)
        if pre:
            return None, pre
        lock, reason = _acquire_lock(self.root, self.timeout)
        if lock is None:
            return None, reason
        try:
            entries = _entries_reason(self.root, require_state=True, locked=True)
            if entries:
                return None, entries
            state, reason = _load(self.root)
            if reason:
                return None, reason
            return body(state)
        finally:
            lock.release()

    @staticmethod
    def _find(state: dict, key: tuple) -> Optional[int]:
        return next((i for i, r in enumerate(state["records"])
                     if (r["campaign_id"], r["node_id"], r["attempt"]) == key), None)

    def get(self, key: tuple) -> tuple:
        """(record or None, reason)."""
        def body(state):
            index = self._find(state, key)
            return (dict(state["records"][index]) if index is not None else None), None
        return self._locked(body)

    def claim(self, record: dict) -> tuple:
        """Atomic create-if-absent. (("CLAIMED"|"EXISTS", record), reason)."""
        key = (record["campaign_id"], record["node_id"], record["attempt"])

        def body(state):
            index = self._find(state, key)
            if index is not None:
                return ("EXISTS", dict(state["records"][index])), None
            if len(state["records"]) >= MAX_RECORDS:
                return None, RECORD_LIMIT_REACHED
            generation = state["generation"] + 1
            new = dict(record, generation=generation)
            reason = _commit(self.root, {"generation": generation, "records": state["records"] + [new]})
            if reason:
                return None, reason
            return ("CLAIMED", new), None
        return self._locked(body)

    def transition(self, key: tuple, owner: str, to_phase: str, **updates) -> tuple:
        """(record, reason). Only `_TRANSITIONS` moves, only by the owner."""
        def body(state):
            index = self._find(state, key)
            if index is None:
                return None, RECORD_UNKNOWN
            current = state["records"][index]
            if not hmac.compare_digest(current["owner_digest"], owner):
                return None, OWNER_MISMATCH
            if to_phase not in _TRANSITIONS[current["phase"]]:
                return None, TRANSITION_CONFLICT
            generation = state["generation"] + 1
            new = dict(current, **updates, phase=to_phase, generation=generation)
            if not _valid_record(new):
                return None, TRANSITION_CONFLICT
            records = list(state["records"])
            records[index] = new
            reason = _commit(self.root, {"generation": generation, "records": records})
            if reason:
                return None, reason
            return new, None
        return self._locked(body)

    def all(self) -> tuple:
        return self._locked(lambda state: (list(state["records"]), None))


def initialize_gateway_root(gateway_root, *, lock_timeout_seconds: float = adm.DEFAULT_LOCK_TIMEOUT_SECONDS):
    """Binds an EMPTY, existing, dedicated directory as a correlation root.
    Idempotent. Returns (outcome, reasons)."""
    root = _resolve_dir(gateway_root)
    if root is None:
        return REFUSED, (GATEWAY_ROOT_INVALID,)
    if not adm._timeout_ok(lock_timeout_seconds):
        return REFUSED, (LOCK_TIMEOUT_INVALID,)
    pre = _entries_reason(root, require_state=False, locked=False)
    if pre:
        return FAILED_CLOSED, (pre,)
    lock, reason = _acquire_lock(root, lock_timeout_seconds)
    if lock is None:
        return FAILED_CLOSED, (reason,)
    try:
        entries = _entries_reason(root, require_state=False, locked=True)
        if entries:
            return FAILED_CLOSED, (entries,)
        if (root / STATE_FILENAME).exists():
            _, reason = _load(root)
            return (FAILED_CLOSED, (reason,)) if reason else (ALREADY_INITIALIZED, ())
        reason = _commit(root, {"generation": 0, "records": []})
        return (FAILED_CLOSED, (reason,)) if reason else (INITIALIZED, ())
    finally:
        lock.release()


def inspect_gateway_root(gateway_root, *, lock_timeout_seconds: float = adm.DEFAULT_LOCK_TIMEOUT_SECONDS):
    """(outcome, reasons, tuple of GatewayRecordView). Never writes."""
    root = _resolve_dir(gateway_root)
    if root is None or not adm._timeout_ok(lock_timeout_seconds):
        return REFUSED, (GATEWAY_ROOT_INVALID,), ()
    records, reason = _Store(root, lock_timeout_seconds).all()
    if reason:
        return FAILED_CLOSED, (reason,), ()
    return OBSERVED, (), tuple(_view(r) for r in records)


def _view(record: dict) -> GatewayRecordView:
    return GatewayRecordView(
        campaign_id=record["campaign_id"], node_id=record["node_id"], attempt=record["attempt"],
        route=record["route"], phase=record["phase"], pipeline_id=record["pipeline_id"],
        worker_ids=tuple(w[0] for w in record["workers"]), admission_released=record["admission_released"],
    )


# ---------------------------------------------------------------------------
# Material: the authorized submission, recomputed through native contracts
# ---------------------------------------------------------------------------

@dataclass
class _Material:
    route: Optional[str] = None
    digest: Optional[str] = None
    baseline: Optional[str] = None
    specs: tuple = ()            # ((node_id, DirectorWorkOrderSpec), ...)
    blueprint: object = None
    projection: object = None
    work_orders: tuple = ()      # ((node_id, path, text), ...) DAG only
    demands: Optional[tuple] = None
    generators: frozenset = frozenset()
    reasons: list = dataclasses.field(default_factory=list)


def _finding_codes(prefix: str, findings) -> list:
    return [f"{prefix}:{getattr(f, 'code', 'UNKNOWN')}" for f in findings]


def _generators(draft) -> set:
    prov = getattr(draft, "provenance", None)
    return {v for v in (getattr(prov, "generator", None), getattr(prov, "generator_model", None)) if v}


def _single_material(sub: SingleSubmission) -> _Material:
    m = _Material(route=ROUTE_SINGLE)
    if type(sub.draft) is not wof.WorkOrderDraft or type(sub.policy) is not wof.HostExecutionPolicy:
        m.reasons.append(SUBMISSION_NOT_TYPED)
        return m
    try:
        spec = wof.project_authorized_spec(sub.draft, sub.policy, sub.authorization)
    except wof.WofAuthorityError as exc:
        m.reasons += [WOF_AUTHORITY_REFUSED] + _finding_codes("wof", exc.findings)
        return m
    except wof.WofError as exc:
        m.reasons += [WOF_VALIDATION_REFUSED] + _finding_codes("wof", exc.findings)
        return m
    generators = _generators(sub.draft)
    if sub.authorization.granted_by in generators:
        m.reasons.append(SELF_APPROVAL_REFUSED)
    m.specs = (("single", spec),)
    m.baseline = sub.draft.baseline_sha
    m.generators = frozenset(generators)
    m.digest = _sha256(_canonical({"route": ROUTE_SINGLE, "spec": dataclasses.asdict(spec)}))
    return m


def _dag_material(sub: DagSubmission, svc) -> _Material:
    m = _Material(route=ROUTE_DAG)
    if type(sub.proposal) is not dc.DagProposal or type(sub.context) is not dc.HostPlanningContext \
            or type(sub.materials) is not tuple:
        m.reasons.append(SUBMISSION_NOT_TYPED)
        return m
    plan = dc.plan_dag(sub.proposal, sub.context)
    if plan.route != ROUTE_DAG:
        m.reasons.append(ROUTE_MISMATCH)
        return m
    if plan.capacity_status == dc.CAPACITY_SATURATED:
        m.reasons.append(CAPACITY_SATURATED)
    projection = dc.project_dag(
        sub.proposal, sub.context, sub.materials, expected_plan_fingerprint=sub.plan_fingerprint,
        self_worktree=svc.self_worktree, registered_providers=svc.registered_providers,
    )
    codes = {f.code for f in projection.reasons}
    if "PLAN_STALE" in codes or projection.fingerprint != sub.projection_fingerprint:
        m.reasons.append(PROJECTION_STALE)
    if projection.status == dc.PROJECTION_PREVIEW_ONLY:
        m.reasons.append(PREVIEW_NOT_EXECUTABLE)
    elif projection.status != dc.PROJECTION_COMPILED:
        m.reasons += [PROJECTION_INVALID] + _finding_codes("composer", projection.reasons)
    if m.reasons:
        return m
    by_node = {mat.node_id: mat for mat in sub.materials}
    specs, nodes, work_orders, generators = [], [], [], set()
    for pnode in plan.nodes:
        mat = by_node[pnode.node_id]
        try:
            spec = wof.project_authorized_spec(mat.draft, mat.policy, mat.authorization)
            nodes.append(dc.blueprint_node_from_spec(pnode.node_id, spec, mat.work_order_path, pnode.depends_on))
        except (wof.WofError, dc.ComposerError) as exc:
            m.reasons += [PROJECTION_INVALID] + _finding_codes("composer", exc.findings)
            return m
        node_generators = _generators(mat.draft)
        if mat.authorization.granted_by in node_generators:
            m.reasons.append(SELF_APPROVAL_REFUSED)
        generators |= node_generators
        specs.append((pnode.node_id, spec))
        work_orders.append((pnode.node_id, mat.work_order_path, spec.work_order_text))
    demands = {}
    for demand in sub.context.demands:
        for item in demand.resources:
            demands[("r", item.resource_id)] = demands.get(("r", item.resource_id), 0) + item.amount
        for item in demand.providers:
            demands[("p", item.provider_id)] = demands.get(("p", item.provider_id), 0) + item.slots
    m.specs, m.work_orders, m.projection = tuple(specs), tuple(work_orders), projection
    m.blueprint = bp.DagBlueprint(pipeline_id=plan.proposal_id, nodes=tuple(nodes))
    m.baseline, m.generators, m.demands = plan.baseline_sha, frozenset(generators), tuple(sorted(demands.items()))
    m.digest = _sha256(_canonical({
        "route": ROUTE_DAG, "plan": plan.fingerprint, "projection": projection.fingerprint,
        "manifest_sha256": projection.blueprint_plan.manifest_sha256,
        "specs": [[nid, dataclasses.asdict(spec)] for nid, spec in specs],
    }))
    return m


def _material(submission, svc) -> _Material:
    if type(submission) is SingleSubmission:
        return _single_material(submission)
    if type(submission) is DagSubmission:
        return _dag_material(submission, svc)
    m = _Material()
    preview = type(submission) is wof.WorkOrderPreview or (
        type(submission) is dc.DagProjection and submission.status == dc.PROJECTION_PREVIEW_ONLY)
    m.reasons.append(PREVIEW_NOT_EXECUTABLE if preview else SUBMISSION_NOT_TYPED)
    return m


def _binding_reasons(m: _Material, request: "adm.AdmissionRequest", inventory) -> list:
    """Ownership, write paths, provider slots, DAG demands and hygiene."""
    reasons = []
    claims = {}
    for claim in request.writes:
        if type(claim) is adm.WriteClaim:
            claims.setdefault(claim.project_id, []).append(claim.path)
    slots = {p.provider_id: p.slots for p in request.providers if type(p) is adm.ProviderDemand}
    units = {r.resource_id: r.amount for r in request.resources if type(r) is adm.ResourceDemand}
    for _, spec in m.specs:
        project = _project_of(spec.worktree, inventory)
        if project is None:
            reasons.append(OWNERSHIP_UNKNOWN)
        elif spec.mode == providers.MODE_WRITE:
            mine = claims.get(project, [])
            if not spec.authorize_paths or not all(_covered(p, mine) for p in spec.authorize_paths):
                reasons.append(WRITE_PATHS_NOT_RESERVED)
        if slots.get(spec.provider, 0) < 1:
            reasons.append(PROVIDER_SLOT_NOT_RESERVED)
        if _spec_sensitive(spec):
            reasons.append(SENSITIVE_DATA_REFUSED)
    for (kind, ident), amount in (m.demands or ()):
        held = units.get(ident, 0) if kind == "r" else slots.get(ident, 0)
        if held < amount:
            reasons.append(DEMAND_UNDERSTATED)
    for _, path, _ in m.work_orders:
        if _sensitive(path):
            reasons.append(SENSITIVE_DATA_REFUSED)
    return reasons


def _budget_check(budget) -> tuple:
    """(fingerprint or None, reasons)."""
    if type(budget) is not bg.BudgetRequest:
        return None, [BUDGET_NOT_TYPED]
    evaluation = bg.evaluate_budget(budget)
    if evaluation.request_reasons:
        return None, [BUDGET_INVALID] + [f"budget:{r}" for r in evaluation.request_reasons]
    verdict = {bg.READY: None, bg.UNKNOWN: BUDGET_UNKNOWN, bg.WAIT: BUDGET_EXHAUSTED, bg.REFUSE: BUDGET_REFUSED}
    code = verdict.get(evaluation.verdict, BUDGET_UNKNOWN)
    reasons = [] if code is None else [code] + [f"budget:{r}" for r in evaluation.reasons]
    return evaluation.request_fingerprint, reasons


def _occupancy_load(occupancy, inventory, now: datetime) -> tuple:
    """(({resource: units}, {provider: slots}, {project: [paths]}) or None, reasons)."""
    if type(occupancy) is not ExternalOccupancy:
        return None, [OCCUPANCY_NOT_TYPED]
    observed, until = _parse_utc(occupancy.observed_at_utc), _parse_utc(occupancy.valid_until_utc)
    if observed is None or until is None or until <= observed or type(occupancy.lanes) is not tuple \
            or len(occupancy.lanes) > MAX_LANES or type(occupancy.complete) is not bool:
        return None, [OCCUPANCY_INVALID]
    reasons = []
    if occupancy.complete is not True:
        reasons.append(OCCUPANCY_INCOMPLETE)
    if until - observed > timedelta(seconds=MAX_OCCUPANCY_SECONDS) or not observed <= now < until:
        reasons.append(OCCUPANCY_STALE)
    declared_r = {r.resource_id for r in inventory.resources}
    declared_p = {p.provider_id for p in inventory.providers}
    declared_w = {p.project_id for p in inventory.projects}
    res, prov, writes = {}, {}, {}
    for lane in occupancy.lanes:
        if type(lane) is not LaneOccupancy or not _safe_id(lane.lane_id) or not all(
                type(g) is tuple for g in (lane.resources, lane.providers, lane.writes)):
            return None, reasons + [OCCUPANCY_INVALID]
        for item in lane.resources:
            if type(item) is not adm.ResourceDemand or item.resource_id not in declared_r \
                    or type(item.amount) is not int or item.amount < 0:
                reasons.append(OCCUPANCY_UNDECLARED)
                continue
            res[item.resource_id] = res.get(item.resource_id, 0) + item.amount
        for item in lane.providers:
            if type(item) is not adm.ProviderDemand or item.provider_id not in declared_p \
                    or type(item.slots) is not int or item.slots < 0:
                reasons.append(OCCUPANCY_UNDECLARED)
                continue
            prov[item.provider_id] = prov.get(item.provider_id, 0) + item.slots
        for item in lane.writes:
            if type(item) is not adm.WriteClaim or item.project_id not in declared_w or type(item.path) is not str:
                reasons.append(OCCUPANCY_UNDECLARED)
                continue
            writes.setdefault(item.project_id, []).append(item.path)
    return (res, prov, writes), reasons


def _capacity_reasons(view: "adm.StateView", external: tuple, request=None) -> list:
    """Admission usage (which, after reserving, includes ours) + external
    lanes (+ the not-yet-reserved request) must fit every declared limit."""
    res, prov, _ = external
    extra_r = {r.resource_id: r.amount for r in (request.resources if request else ())}
    extra_p = {p.provider_id: p.slots for p in (request.providers if request else ())}
    for ident, used, cap in view.resources:
        if used + res.get(ident, 0) + extra_r.get(ident, 0) > cap:
            return [EXTERNAL_CAPACITY_EXHAUSTED]
    for ident, used, cap in view.providers:
        if used + prov.get(ident, 0) + extra_p.get(ident, 0) > cap:
            return [EXTERNAL_CAPACITY_EXHAUSTED]
    return []


def _external_write_reasons(external: tuple, request) -> list:
    _, _, writes = external
    for claim in request.writes:
        if any(_paths_overlap(claim.path, other) for other in writes.get(claim.project_id, ())):
            return [EXTERNAL_WRITE_CONFLICT]
    return []


def _grant_reasons(grant, m: _Material, key: tuple, adm_fp, inv_fp, budget_fp, now: datetime) -> list:
    if type(grant) is not ExecutionGrant:
        return [GRANT_NOT_TYPED]
    reasons = []
    if grant.schema != GRANT_SCHEMA or not _safe_id(grant.grant_id) or type(grant.granted_by) is not str \
            or _LABEL_RE.fullmatch(grant.granted_by) is None:
        reasons.append(GRANT_INVALID)
    if grant.source not in GRANT_SOURCES:
        reasons.append(MODEL_AUTHORITY_REFUSED)
    if grant.granted_by in m.generators:
        reasons.append(SELF_APPROVAL_REFUSED)
    granted, expires = _parse_utc(grant.granted_at_utc), _parse_utc(grant.expires_at_utc)
    if granted is None or expires is None or expires <= granted \
            or expires - granted > timedelta(seconds=MAX_GRANT_SECONDS):
        reasons.append(GRANT_INVALID)
    elif now < granted:
        reasons.append(GRANT_NOT_YET_VALID)
    elif now >= expires:
        reasons.append(GRANT_EXPIRED)
    if (grant.campaign_id, grant.node_id, grant.attempt) != key:
        reasons.append(IDENTITY_MISMATCH)
    if grant.route != m.route or grant.submission_digest != m.digest:
        reasons.append(MATERIAL_CHANGED)
    if grant.baseline_sha != m.baseline:
        reasons.append(BASELINE_MISMATCH)
    if grant.admission_fingerprint != adm_fp:
        reasons.append(ADMISSION_CHANGED)
    if grant.inventory_fingerprint != inv_fp:
        reasons.append(INVENTORY_CHANGED)
    if budget_fp is not None and grant.budget_fingerprint != budget_fp:
        reasons.append(BUDGET_CHANGED)
    return reasons


# ---------------------------------------------------------------------------
# Gateway
# ---------------------------------------------------------------------------

class WofExecutionGateway:
    """Host-side, opt-in gateway over ONE native `FabricDirectorService`."""

    def __init__(self, config: GatewayConfig, director_service, *,
                 clock: Optional[Callable[[], datetime]] = None):
        self.config = config
        self.director = director_service
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    # -- configuration ------------------------------------------------------

    def _now(self) -> datetime:
        return self._clock()

    def _setup(self) -> tuple:
        """(gateway root Path, admission root Path, reasons)."""
        cfg = self.config
        if type(cfg) is not GatewayConfig:
            return None, None, [CONFIG_NOT_TYPED]
        if cfg.enabled is not True:
            return None, None, [GATEWAY_DISABLED]
        if type(self.director) is not director.FabricDirectorService:
            return None, None, [DIRECTOR_NOT_NATIVE]
        if type(cfg.inventory) is not adm.AdmissionInventory:
            return None, None, ["admission:" + adm.INVENTORY_NOT_TYPED]
        if not adm._timeout_ok(cfg.lock_timeout_seconds):
            return None, None, [LOCK_TIMEOUT_INVALID]
        groot, aroot = _resolve_dir(cfg.gateway_root), _resolve_dir(cfg.admission_root)
        if groot is None or aroot is None:
            return None, None, [GATEWAY_ROOT_INVALID]
        others = [aroot, self.director.state_root, self.director.director_root,
                  self.director.pipeline_runner_options.get("lease_root")]
        others += [p.root for p in cfg.inventory.projects if type(p) is adm.ProjectRoot]
        if any(_overlaps_path(groot, other) for other in others):
            return None, None, [GATEWAY_ROOT_NOT_ISOLATED]
        return groot, aroot, []

    def _store(self, groot: Path) -> _Store:
        return _Store(groot, self.config.lock_timeout_seconds)

    # -- read-only evaluation ----------------------------------------------

    def evaluate(self, submission, admission_request, budget) -> GrantBasis:
        """What a host grant must bind. Read-only; never a permit."""
        _, _, reasons = self._setup()
        if reasons:
            return GrantBasis(None, None, None, None, None, None, _sorted(reasons))
        m = _material(submission, self.director)
        reasons = list(m.reasons)
        adm_fp = None
        if type(admission_request) is adm.AdmissionRequest:
            adm_fp = admission_fingerprint(admission_request)
            if m.specs:
                reasons += _binding_reasons(m, admission_request, self.config.inventory)
        else:
            reasons.append(REQUEST_NOT_TYPED)
        budget_fp, budget_reasons = _budget_check(budget)
        return GrantBasis(
            route=m.route, submission_digest=m.digest, baseline_sha=m.baseline, admission_fingerprint=adm_fp,
            inventory_fingerprint=inventory_fingerprint(self.config.inventory), budget_fingerprint=budget_fp,
            reasons=_sorted(reasons + budget_reasons),
        )

    def _preflight(self, request: ExecutionRequest, key: tuple, aroot: Path) -> tuple:
        """(material, external occupancy, view, reasons) - reads only."""
        m = _material(request.submission, self.director)
        reasons = list(m.reasons)
        if m.specs:
            reasons += _binding_reasons(m, request.admission, self.config.inventory)
        budget_fp, budget_reasons = _budget_check(request.budget)
        reasons += budget_reasons
        now = self._now()
        reasons += _grant_reasons(
            request.grant, m, key, admission_fingerprint(request.admission),
            inventory_fingerprint(self.config.inventory), budget_fp, now,
        )
        external, occ_reasons = _occupancy_load(request.occupancy, self.config.inventory, now)
        reasons += occ_reasons
        view = adm.inspect_state(aroot, self.config.inventory, lock_timeout_seconds=self.config.lock_timeout_seconds)
        if view.outcome != adm.OBSERVED:
            reasons += [f"admission:{r}" for r in view.reasons] or [f"admission:{view.outcome}"]
        if external is not None and not reasons:
            reasons += _external_write_reasons(external, request.admission)
        return m, external, view, reasons

    # -- submit -------------------------------------------------------------

    def submit(self, request, owner_token) -> GatewayResult:
        op = "SUBMIT"
        groot, aroot, reasons = self._setup()
        if reasons:
            return GatewayResult(op, REFUSED, _sorted(reasons), SUBMISSION_NOT_SENT)
        owner = _owner_digest(owner_token)
        if owner is None:
            return GatewayResult(op, REFUSED, (OWNER_TOKEN_INVALID,), SUBMISSION_NOT_SENT)
        if type(request) is not ExecutionRequest or type(request.admission) is not adm.AdmissionRequest:
            return GatewayResult(op, REFUSED, (REQUEST_NOT_TYPED,), SUBMISSION_NOT_SENT)
        key = _identity_tuple(request.admission.identity)
        if key is None:
            return GatewayResult(op, REFUSED, (IDENTITY_INVALID,), SUBMISSION_NOT_SENT)
        echo = dict(zip(("campaign_id", "node_id", "attempt"), key))
        store = self._store(groot)

        # An identity the gateway already knows is never submitted again,
        # whatever the current input looks like.
        existing, reason = store.get(key)
        if reason:
            return GatewayResult(op, FAILED_CLOSED, (reason,), SUBMISSION_UNCERTAIN, **echo)
        if existing is not None:
            return self._dedupe(op, existing, request, owner, echo)

        m, external, view, reasons = self._preflight(request, key, aroot)
        if not reasons:
            reasons = _capacity_reasons(view, external, request.admission)
            if reasons:
                return GatewayResult(op, WAITING, _sorted(reasons), SUBMISSION_NOT_SENT, route=m.route, **echo)
        if reasons:
            return GatewayResult(op, REFUSED, _sorted(reasons), SUBMISSION_NOT_SENT, route=m.route, **echo)

        reserved = adm.reserve(aroot, self.config.inventory, request.admission, owner_token,
                               lock_timeout_seconds=self.config.lock_timeout_seconds)
        codes = tuple(f"admission:{r}" for r in reserved.reasons)
        if reserved.outcome == adm.WAITING:
            return GatewayResult(op, WAITING, codes, SUBMISSION_NOT_SENT, route=m.route, **echo)
        if not reserved.reserved:
            outcome = FAILED_CLOSED if reserved.outcome == adm.FAILED_CLOSED else REFUSED
            return GatewayResult(op, outcome, codes, SUBMISSION_NOT_SENT, route=m.route, **echo)

        claim, reason = store.claim({
            "campaign_id": key[0], "node_id": key[1], "attempt": key[2], "route": m.route,
            "submission_digest": m.digest, "owner_digest": owner, "phase": PHASE_CLAIMED, "pipeline_id": None,
            "workers": [], "manifest_sha256": None, "claimed_at_utc": _iso(self._now()),
            "dispatched_at_utc": None, "admission_released": False, "generation": 0,
        })
        if reason:
            # No claim: nothing was dispatched, but a concurrent same-token
            # holder may own this reservation - it is never released here.
            return GatewayResult(op, FAILED_CLOSED, (reason,), SUBMISSION_NOT_SENT, route=m.route,
                                 reservation_retained=True, **echo)
        state, record = claim
        if state == "EXISTS":
            return self._dedupe(op, record, request, owner, echo)

        # We own the claim. Re-check capacity with every participant's
        # reservation (ours included) plus external lanes, then revalidate
        # everything with a fresh clock immediately before submitting.
        view = adm.inspect_state(aroot, self.config.inventory, lock_timeout_seconds=self.config.lock_timeout_seconds)
        if view.outcome != adm.OBSERVED:
            return self._abandon(op, store, key, owner, aroot, owner_token, request.admission.identity,
                                 m.route, [f"admission:{r}" for r in view.reasons], echo, outcome=FAILED_CLOSED)
        reasons = _capacity_reasons(view, external)
        if reasons:
            return self._abandon(op, store, key, owner, aroot, owner_token, request.admission.identity,
                                 m.route, reasons, echo, outcome=WAITING)
        m2, _, _, reasons = self._preflight(request, key, aroot)
        if not reasons and m2.digest != m.digest:
            reasons = [MATERIAL_CHANGED]
        if reasons:
            return self._abandon(op, store, key, owner, aroot, owner_token, request.admission.identity,
                                 m.route, reasons, echo, outcome=REFUSED)

        handle, workers, manifest_sha, reasons = self._director_submit(m)
        if reasons:
            return self._abandon(op, store, key, owner, aroot, owner_token, request.admission.identity,
                                 m.route, reasons, echo, pipeline_id=getattr(handle, "pipeline_id", None))

        record, reason = store.transition(
            key, owner, PHASE_DISPATCHED, pipeline_id=handle.pipeline_id, workers=workers,
            manifest_sha256=manifest_sha, dispatched_at_utc=_iso(self._now()),
        )
        if reason:
            # Not recorded -> never run; the claim stays CLAIMED (uncertain).
            return GatewayResult(op, RECONCILIATION_REQUIRED, (reason,), SUBMISSION_UNCERTAIN, route=m.route,
                                 phase=PHASE_CLAIMED, reservation_retained=True, **echo)
        try:
            if m.route == ROUTE_SINGLE:
                self.director.run(handle)
            else:
                self.director.run_blueprint(handle)
        except Exception as exc:  # noqa: BLE001 - any failure is an uncertain outcome
            code = getattr(exc, "code", None)
            uncertain, _ = store.transition(key, owner, PHASE_OUTCOME_UNCERTAIN)
            extra = [f"director:{code}"] if isinstance(code, str) else []
            return GatewayResult(op, RECONCILIATION_REQUIRED, _sorted([RUN_RAISED] + extra), SUBMISSION_UNCERTAIN,
                                 route=m.route, phase=(uncertain or record)["phase"], pipeline_id=record["pipeline_id"],
                                 worker_ids=tuple(w[0] for w in workers), reservation_retained=True, **echo)
        native = self._native(record)
        returned, reason = store.transition(key, owner, PHASE_RUN_RETURNED)
        return GatewayResult(
            op, RUN_RETURNED, (reason,) if reason else (), self._state_for(record, native), route=m.route,
            phase=(returned or record)["phase"], pipeline_id=record["pipeline_id"],
            worker_ids=tuple(w[0] for w in workers), reservation_retained=True, native=native, **echo,
        )

    def _dedupe(self, op: str, record: dict, request, owner: str, echo: dict) -> GatewayResult:
        common = dict(route=record["route"], phase=record["phase"], pipeline_id=record["pipeline_id"],
                      worker_ids=tuple(w[0] for w in record["workers"]),
                      reservation_retained=not record["admission_released"], **echo)
        if not hmac.compare_digest(record["owner_digest"], owner):
            return GatewayResult(op, REFUSED, (OWNER_MISMATCH,), None, **common)
        m = _material(request.submission, self.director)
        if m.digest is None or not hmac.compare_digest(record["submission_digest"], m.digest):
            return GatewayResult(op, REFUSED, (IDENTITY_MATERIAL_CHANGE,), None, **common)
        phase = record["phase"]
        if phase == PHASE_CLAIMED:
            return GatewayResult(op, RECONCILIATION_REQUIRED, (SUBMISSION_IN_FLIGHT_OR_INTERRUPTED,),
                                 SUBMISSION_UNCERTAIN, **common)
        if phase == PHASE_ABANDONED or record["dispatched_at_utc"] is None:
            # Never dispatched (abandoned, possibly released since): a new
            # attempt number is required, exactly like WOF-05A1.
            return GatewayResult(op, REFUSED, (IDENTITY_ABANDONED,), SUBMISSION_NOT_SENT, **common)
        native = self._native(record)
        state = self._state_for(record, native)
        if phase == PHASE_RELEASED:
            return GatewayResult(op, ALREADY_SUBMITTED, (IDENTITY_RELEASED,), state, native=native, **common)
        if state == SUBMISSION_UNCERTAIN or phase == PHASE_OUTCOME_UNCERTAIN and not native.terminal:
            return GatewayResult(op, RECONCILIATION_REQUIRED, (SUBMISSION_OUTCOME_UNCERTAIN,), state,
                                 native=native, **common)
        return GatewayResult(op, ALREADY_SUBMITTED, (ALREADY_DISPATCHED,), state, native=native, **common)

    def _abandon(self, op, store, key, owner, aroot, owner_token, identity, route, reasons, echo, *,
                 outcome=ABANDONED_BEFORE_DISPATCH, pipeline_id=None) -> GatewayResult:
        """The run was provably never invoked: record ABANDONED first, then
        release the admission reservation (both idempotent later)."""
        updates = {"pipeline_id": pipeline_id} if pipeline_id and _PIPELINE_ID_RE.fullmatch(pipeline_id) else {}
        record, reason = store.transition(key, owner, PHASE_ABANDONED, **updates)
        if reason:
            return GatewayResult(op, RECONCILIATION_REQUIRED, _sorted(list(reasons) + [reason]), SUBMISSION_UNCERTAIN,
                                 route=route, phase=PHASE_CLAIMED, reservation_retained=True, **echo)
        released = adm.release(aroot, self.config.inventory, identity, owner_token,
                               lock_timeout_seconds=self.config.lock_timeout_seconds)
        ok = released.outcome in (adm.RELEASED, adm.ALREADY_RELEASED)
        if ok:
            record, _ = store.transition(key, owner, PHASE_RELEASED, admission_released=True)
            record = record or {"phase": PHASE_ABANDONED}
        extra = [] if ok else [ADMISSION_RELEASE_FAILED] + [f"admission:{r}" for r in released.reasons]
        return GatewayResult(op, outcome, _sorted(list(reasons) + extra), SUBMISSION_NOT_SENT, route=route,
                             phase=record["phase"], pipeline_id=updates.get("pipeline_id"),
                             reservation_retained=not ok, **echo)

    def _director_submit(self, m: _Material) -> tuple:
        """(handle, workers, manifest sha, reasons). Submit only prepares."""
        svc = self.director
        try:
            if m.route == ROUTE_SINGLE:
                handle = svc.submit(m.specs[0][1])
            else:
                handle = svc.submit_blueprint(m.blueprint)
        except director.DirectorError as exc:
            return None, None, None, [DIRECTOR_SUBMIT_FAILED, f"director:{exc.code}"]
        except Exception:  # noqa: BLE001 - nothing ran: submit never executes
            return None, None, None, [DIRECTOR_SUBMIT_FAILED]
        try:
            if m.route == ROUTE_SINGLE:
                return (handle,) + self._verify_single(handle, m.specs[0][1])
            return (handle,) + self._verify_dag(handle, m)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return handle, None, None, [MANIFEST_DRIFT]

    @staticmethod
    def _verify_single(handle, spec) -> tuple:
        if type(handle) is not director.DirectorRunHandle or not handle.validated:
            return None, None, [MANIFEST_INVALID]
        data = json.loads(Path(handle.manifest_path).read_text(encoding="utf-8"))
        workers = data.get("workers") if isinstance(data, dict) else None
        if data.get("pipeline_id") != handle.pipeline_id or not isinstance(workers, list) or len(workers) != 1:
            return None, None, [MANIFEST_DRIFT]
        entry = workers[0]
        expected = {
            "id": handle.worker_id, "provider": spec.provider, "model": spec.model, "mode": spec.mode,
            "required_capabilities": list(spec.required_capabilities), "authorize_path": list(spec.authorize_paths),
            "metadata": dict(spec.metadata), "allow_shell": False, "checkpoint_policy": spec.checkpoint_policy,
            "timeout_seconds": spec.timeout_seconds, "completion_policy": spec.completion_policy,
            "acceptance_commands": list(spec.acceptance_commands),
        }
        if any(entry.get(k) != v for k, v in expected.items()) or "resume_from" in entry:
            return None, None, [MANIFEST_DRIFT]
        if cf.target_key(entry["worktree"]) != cf.target_key(spec.worktree):
            return None, None, [MANIFEST_DRIFT]
        if Path(entry["work_order"]).read_bytes() != spec.work_order_text.encode("utf-8"):
            return None, None, [MANIFEST_DRIFT]
        sha = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"),
                                        ensure_ascii=False).encode("utf-8")).hexdigest()
        return [[handle.worker_id, spec.provider]], sha, []

    @staticmethod
    def _verify_dag(handle, m: _Material) -> tuple:
        if type(handle) is not director.DirectorDagHandle or not bp.verify_plan(handle.plan):
            return None, None, [MANIFEST_INVALID]
        expected = m.projection.blueprint_plan

        def body(plan):
            data = json.loads(plan.manifest_json)
            data.pop("pipeline_id", None)
            return data
        if handle.plan.nodes != expected.nodes or body(handle.plan) != body(expected):
            return None, None, [MANIFEST_DRIFT]
        for _, path, text in m.work_orders:
            if Path(path).read_bytes() != text.encode("utf-8"):
                return None, None, [WORK_ORDER_FILE_CHANGED]
        providers_by_node = {nid: spec.provider for nid, spec in m.specs}
        return [[wid, providers_by_node[wid]] for wid in handle.worker_ids], handle.manifest_sha256, []

    # -- native correlation -------------------------------------------------

    def _native(self, record: dict) -> NativeObservation:
        pid, route = record["pipeline_id"], record["route"]
        worker_ids = tuple(w[0] for w in record["workers"])
        svc = self.director

        def obs(present, terminal, status, states, reasons, summary=None):
            return NativeObservation(route, pid, present, terminal, status, tuple(states), _sorted(reasons), summary)

        if route == ROUTE_DAG:
            try:
                summary = svc.result_blueprint(pid)
            except director.DirectorError as exc:
                absent = exc.code == "PIPELINE_NOT_FOUND"
                code = NATIVE_STATE_ABSENT if absent else NATIVE_BINDING_MISMATCH
                return obs(not absent, False, None, (), [code, f"director:{exc.code}"])
            states = [(w.worker_id, w.worker_state) for w in summary.workers]
            reasons = []
            if summary.manifest_sha256 != record["manifest_sha256"] or tuple(s[0] for s in states) != worker_ids:
                reasons.append(NATIVE_BINDING_MISMATCH)
            terminal = summary.pipeline_status in TERMINAL_PIPELINE_STATUSES and all(
                s in TERMINAL_WORKER_STATES for _, s in states)
            if not terminal:
                reasons.append(NATIVE_NOT_TERMINAL)
            return obs(True, terminal and not reasons, summary.pipeline_status, states, reasons, summary)

        try:
            status = svc.status(pid)
        except pipeline.PipelineError as exc:
            return obs(False, False, None, (), [NATIVE_STATE_ABSENT, f"director:{exc.code}"])
        try:
            summary = svc.result(pid)
            evidence = svc.evidence(pid)
        except director.DirectorError as exc:
            return obs(True, False, None, (), [NATIVE_UNREADABLE, f"director:{exc.code}"])
        except (pipeline.PipelineError, OSError, ValueError, KeyError, TypeError, AttributeError):
            return obs(True, False, None, (), [NATIVE_UNREADABLE])
        reasons = []
        workers = status.get("workers") if isinstance(status, dict) else None
        if status.get("pipeline_id") != pid or not isinstance(workers, list) \
                or tuple(w.get("id") for w in workers if isinstance(w, dict)) != worker_ids:
            reasons.append(NATIVE_BINDING_MISMATCH)
        states = [(summary.worker_id, summary.worker_state)]
        terminal = summary.status in TERMINAL_PIPELINE_STATUSES and summary.worker_state in TERMINAL_WORKER_STATES
        if not terminal:
            reasons.append(NATIVE_NOT_TERMINAL)
        supervision = evidence.process_supervision
        if isinstance(supervision, dict) and supervision.get("confirmed_dead") is not True:
            reasons.append(PROCESS_NOT_CONFIRMED_DEAD)
        return obs(True, terminal and not reasons, summary.status, states, reasons, summary)

    @staticmethod
    def _state_for(record: dict, native: Optional[NativeObservation]) -> str:
        if record["phase"] == PHASE_CLAIMED:
            return SUBMISSION_UNCERTAIN
        if record["pipeline_id"] is None or record["dispatched_at_utc"] is None:
            return SUBMISSION_NOT_SENT
        if native is None or not native.present:
            return SUBMISSION_UNCERTAIN
        if native.terminal:
            return SUBMISSION_TERMINAL_PROVEN
        if NATIVE_BINDING_MISMATCH in native.reasons or NATIVE_UNREADABLE in native.reasons:
            return SUBMISSION_UNCERTAIN
        return SUBMISSION_SENT_KNOWN

    def _record_for(self, op: str, identity, owner_token=None, *, check_owner=True) -> tuple:
        groot, aroot, reasons = self._setup()
        if reasons:
            return None, None, None, GatewayResult(op, REFUSED, _sorted(reasons))
        key = _identity_tuple(identity)
        if key is None:
            return None, None, None, GatewayResult(op, REFUSED, (IDENTITY_INVALID,))
        echo = dict(zip(("campaign_id", "node_id", "attempt"), key))
        owner = None
        if check_owner:
            owner = _owner_digest(owner_token)
            if owner is None:
                return None, None, None, GatewayResult(op, REFUSED, (OWNER_TOKEN_INVALID,), **echo)
        store = self._store(groot)
        record, reason = store.get(key)
        if reason:
            return None, None, None, GatewayResult(op, FAILED_CLOSED, (reason,), **echo)
        if record is None:
            return None, None, None, GatewayResult(op, REFUSED, (RECORD_UNKNOWN,), **echo)
        if check_owner and not hmac.compare_digest(record["owner_digest"], owner):
            return None, None, None, GatewayResult(op, REFUSED, (OWNER_MISMATCH,), **echo)
        return record, (store, aroot, key, owner), echo, None

    def reconcile(self, identity) -> GatewayResult:
        """Read-only: correlates the record with native state. Never submits,
        never runs, never releases, never writes."""
        op = "RECONCILE"
        record, _, echo, refusal = self._record_for(op, identity, check_owner=False)
        if refusal:
            return refusal
        native = self._native(record) if record["pipeline_id"] and record["dispatched_at_utc"] else None
        return GatewayResult(
            op, OBSERVED, native.reasons if native else (), self._state_for(record, native), route=record["route"],
            phase=record["phase"], pipeline_id=record["pipeline_id"], worker_ids=tuple(w[0] for w in record["workers"]),
            reservation_retained=not record["admission_released"], native=native, **echo,
        )

    # -- release ------------------------------------------------------------

    def release(self, identity, owner_token, attestation=None) -> GatewayResult:
        op = "RELEASE"
        record, ctx, echo, refusal = self._record_for(op, identity, owner_token)
        if refusal:
            return refusal
        store, aroot, key, owner = ctx
        common = dict(route=record["route"], pipeline_id=record["pipeline_id"],
                      worker_ids=tuple(w[0] for w in record["workers"]), **echo)
        phase = record["phase"]
        if phase == PHASE_RELEASED:
            return GatewayResult(op, ALREADY_RELEASED, (), None, phase=phase, **common)
        if phase == PHASE_CLAIMED:
            return GatewayResult(op, RETAINED, (SUBMISSION_IN_FLIGHT_OR_INTERRUPTED,), SUBMISSION_UNCERTAIN,
                                 phase=phase, reservation_retained=True, **common)
        native = None
        if phase != PHASE_ABANDONED:
            native = self._native(record)
            state = self._state_for(record, native)
            if not native.terminal:
                return GatewayResult(op, RETAINED, native.reasons or (NATIVE_NOT_TERMINAL,), state, phase=phase,
                                     reservation_retained=True, native=native, **common)
            reasons = self._attestation_reasons(attestation, record)
            if reasons:
                return GatewayResult(op, RETAINED, _sorted(reasons), state, phase=phase, reservation_retained=True,
                                     native=native, **common)
        released = adm.release(aroot, self.config.inventory, identity, owner_token,
                               lock_timeout_seconds=self.config.lock_timeout_seconds)
        if released.outcome not in (adm.RELEASED, adm.ALREADY_RELEASED):
            return GatewayResult(op, RETAINED, _sorted([ADMISSION_RELEASE_FAILED]
                                                       + [f"admission:{r}" for r in released.reasons]),
                                 None, phase=phase, reservation_retained=True, native=native, **common)
        updated, reason = store.transition(key, owner, PHASE_RELEASED, admission_released=True)
        state = SUBMISSION_NOT_SENT if phase == PHASE_ABANDONED else SUBMISSION_TERMINAL_PROVEN
        return GatewayResult(op, RELEASED, (reason,) if reason else (), state,
                             phase=(updated or record)["phase"], native=native, **common)

    def _attestation_reasons(self, attestation, record: dict) -> list:
        if attestation is None:
            return [QUIESCENCE_REQUIRED]
        if type(attestation) is not QuiescenceAttestation or attestation.pipeline_id != record["pipeline_id"] \
                or attestation.source not in GRANT_SOURCES or type(attestation.attested_by) is not str \
                or _LABEL_RE.fullmatch(attestation.attested_by) is None \
                or attestation.no_live_processes is not True or attestation.leases_released is not True:
            return [QUIESCENCE_INVALID]
        observed, dispatched = _parse_utc(attestation.observed_at_utc), _parse_utc(record["dispatched_at_utc"])
        now = self._now()
        if observed is None or observed < dispatched or observed > now \
                or now - observed > timedelta(seconds=MAX_ATTESTATION_AGE_SECONDS):
            return [QUIESCENCE_STALE]
        return []

    # -- usage receipts -----------------------------------------------------

    def accept_usage(self, identity, worker_id: str, receipt, *,
                     token_source: str = usage.TOKEN_SOURCE_PROVIDER_AGGREGATE) -> UsageIntake:
        """Checks a normalized WOF-07A receipt against the native binding of
        a dispatched worker and projects it onto FCP-10B-02 quantities.
        Nothing is stored; unknown stays unknown."""
        record, _, _, refusal = self._record_for("USAGE", identity, check_owner=False)
        if refusal:
            return UsageIntake(REFUSED, refusal.reasons)
        if record["pipeline_id"] is None or record["dispatched_at_utc"] is None:
            return UsageIntake(REFUSED, (NOT_DISPATCHED,))
        workers = dict((w[0], w[1]) for w in record["workers"])
        if worker_id not in workers:
            return UsageIntake(REFUSED, (WORKER_UNKNOWN,))
        if isinstance(receipt, (dict, str, bytes)):
            return UsageIntake(REFUSED, (RAW_ENVELOPE_REFUSED,))
        if type(receipt) is not usage.AttemptUsageReceipt:
            return UsageIntake(REFUSED, (USAGE_NOT_TYPED,))
        expected = execution_id_for(record["pipeline_id"], worker_id)
        if receipt.execution_id != expected:
            return UsageIntake(REFUSED, (USAGE_BINDING_MISMATCH,))
        if receipt.provider_id != workers[worker_id]:
            return UsageIntake(REFUSED, (USAGE_PROVIDER_MISMATCH,))
        projection = usage.project_budget_quantities(receipt, token_source=token_source)
        if receipt.source == usage.SOURCE_NONE or not projection.quantities:
            status = USAGE_UNKNOWN
        elif projection.gaps:
            status = USAGE_PARTIAL
        else:
            status = USAGE_KNOWN
        return UsageIntake(ACCEPTED, (), expected, receipt.attempt, status, projection.quantities, projection.gaps,
                           usage.receipt_fingerprint(receipt))
