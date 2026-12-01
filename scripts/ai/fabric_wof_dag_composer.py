"""FAB-WOF-04A: DAG Composer - typed DAG planning over WOF drafts and governed
projection onto the NATIVE DAG blueprint.

Answers TWO separate questions and never a third:
1. `plan_dag`: is this immutable DAG PROPOSAL (Work Order draft references
   plus explicit `depends_on` edges) structurally sound, and - given
   host-attested worktrees, ownership, transfers and capacity data - is it
   safe to execute as a DAG and what does the capacity data say about it?
2. `project_dag`: given host-materialized drafts, host policies, host
   authorizations and Work Order files, which native
   `fabric_dag_blueprint.BlueprintCompilation` (or, for one node, which
   native `DirectorWorkOrderSpec`) does the plan project to?
It never answers "may this run now?": nothing is submitted to the Director,
executed, reserved, persisted or scheduled.

Why this is a composer, not a second DAG engine or scheduler
-----------------------------------------------------------
* The native contracts stay the authority. Drafts, identities, policies and
  authorizations are `fabric_wof_contract`'s (`draft_identity`,
  `validate_draft`, `preview_work_order`, `project_authorized_spec`). The
  multi-node projection is `fabric_dag_blueprint.compile_blueprint`, which
  calls `runner_pipeline.parse_manifest` exactly once; its `BlueprintError`
  / `ManifestError` codes are reported unchanged. Its bounds
  (`MIN_BLUEPRINT_NODES`..`MAX_BLUEPRINT_NODES`) are the composer's bounds.
* The composer's own graph checks (duplicates, unknown/self dependencies,
  cycles, size) only judge the PROPOSAL before any file exists; the native
  parser re-validates the real manifest at projection. Ancestry is computed
  only to tell ordered pairs from independent ones for conflict analysis;
  `independent_pairs` is an analysis fact, NOT a scheduling decision: the
  Runner alone decides concurrency, priority and ordering.
* Conflicts are `fabric_scheduler_conflicts.analyze_conflicts` (FCP-9B-01,
  consultative, lexical, no locks). Capacity uses the WOF-05A1 admission
  DATA types (`AdmissionInventory`, `ResourceDemand`, `ProviderDemand`,
  `StateView`) read-only: no state root is touched and no reservation is
  ever acquired here. Admission stays atomic and separate (WOF-05).

Authority model (fail-closed)
-----------------------------
* A proposal (typically AI inference) is DATA: node id, objective, explicit
  dependencies, a `wof_contract.DraftIdentity` reference and the REQUESTED
  mode/write scope/read refs (used conservatively for conflict analysis and
  checked against the materialized draft later). It cannot carry worktrees,
  providers, dependency policies, acceptance, permissions, shell, priority,
  retries or approval. `proposal_from_mapping` refuses such keys as
  AUTHORITY_FIELD_REFUSED and the native V1 unsupported fields
  (`fallback_providers`, `metadata`, `resume_from`, `dependencies`) as
  UNSUPPORTED_V1_FIELD - never translated.
* Worktrees, projects, head commits, ownership, artifact transfers, allowed
  roots and capacity come only from `HostPlanningContext`; policies and
  authorizations only from host `NodeMaterial`. Nothing here fabricates a
  path, identity, authorization, command or resource.
* Results are separated: `plan_status` (recommendation), `safety_status`
  (conflicts, isolation, baseline, ownership, artifact availability) and
  `capacity_status` (consultative only; `capacity_admitted` is constant
  False). Authorization readiness is judged only at projection: any node
  without a current host authorization yields PREVIEW_ONLY (WOF previews,
  no native spec, no compilation).
* `depends_on` orders execution; it does NOT integrate Git changes. A node
  that needs upstream code must say so (`requires_upstream_artifacts`) and
  the host must declare an `ArtifactTransfer` per direct dependency:
  SAME_WORKTREE_RUNNER_CHECKPOINT (same worktree, upstream write mode with a
  host ON_SUCCESS checkpoint) is natively honoured by sequential execution
  in one worktree; HOST_INTEGRATION_BEFORE_DISPATCH has no native step
  between DAG nodes, so the executable plan is blocked
  (EXECUTABLE_REQUIRES_HOST_INTEGRATION) while the recommendation stands.
* The native dependency policy is never set: every node keeps the Runner's
  default "success"; a proposal cannot relax it, the acceptance, the scope
  or the permissions.

Native V1 limits honoured, not bypassed
---------------------------------------
* 2..64 nodes for a DAG; one node is routed to the single Work Order path
  (`ROUTE_SINGLE_WORK_ORDER`, projected by `project_authorized_spec`), not
  forced into a one-node DAG; more than 64 is refused.
* `DirectorWorkOrderSpec.metadata` is not representable in a V1 blueprint.
  Only the WOF lineage keys are accepted (they are also rendered into the
  Work Order text itself) and are returned in `DagProjection.lineage`; any
  other metadata key, any spec field the blueprint cannot carry or a shell
  grant is refused (SPEC_*).

No durable state, no execution
------------------------------
No clock, network, environment or shell is used by this module; it writes
nothing. Its only I/O is reading host Work Order files at projection
(byte-compared with the authorized text) plus the native parser's own
read-only worktree/Work Order inspection. Selective resume, invalidation of
descendant evidence, durable authorization and atomic admission are NOT
implemented here; they are deferred to WOF-05/06 (`DEFERRED_TO_LATER_PHASES`).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

try:
    from scripts.ai import claude_runner
    from scripts.ai import fabric_dag_blueprint as bp
    from scripts.ai import fabric_director as director
    from scripts.ai import fabric_scheduler_conflicts as cf
    from scripts.ai import fabric_wof_admission as adm
    from scripts.ai import fabric_wof_contract as wof
    from scripts.ai import runner_pipeline as pipeline
    from scripts.ai import runner_providers as providers
except ImportError:  # pragma: no cover - direct script execution
    _this_dir = Path(__file__).resolve().parent
    if str(_this_dir) not in sys.path:
        sys.path.insert(0, str(_this_dir))
    import claude_runner  # type: ignore[no-redef]
    import fabric_dag_blueprint as bp  # type: ignore[no-redef]
    import fabric_director as director  # type: ignore[no-redef]
    import fabric_scheduler_conflicts as cf  # type: ignore[no-redef]
    import fabric_wof_admission as adm  # type: ignore[no-redef]
    import fabric_wof_contract as wof  # type: ignore[no-redef]
    import runner_pipeline as pipeline  # type: ignore[no-redef]
    import runner_providers as providers  # type: ignore[no-redef]


PROPOSAL_SCHEMA = "fab-wof-04a-dag-proposal-v1"
PLAN_SCHEMA = "fab-wof-04a-dag-plan-v1"
PROJECTION_SCHEMA = "fab-wof-04a-dag-projection-v1"
PLAN_MARKER = "FABWOF04A_PLAN_RECOMMENDATION_NOT_ADMITTED_NOT_AUTHORIZED_NOT_EXECUTED"
PROJECTION_MARKER = "FABWOF04A_PROJECTION_NOT_SUBMITTED_NOT_EXECUTED_NOT_A_PERMIT"

MIN_DAG_NODES = bp.MIN_BLUEPRINT_NODES
MAX_DAG_NODES = bp.MAX_BLUEPRINT_NODES
MAX_OBJECTIVE_CHARS = wof.MAX_TITLE_CHARS
MAX_SCOPE_ITEMS = wof.MAX_ITEMS

ROUTE_DAG = "DAG"
ROUTE_SINGLE_WORK_ORDER = "SINGLE_WORK_ORDER"
ROUTE_NONE = "NONE"

PLAN_VALID = "VALID"
PLAN_INVALID = "INVALID"
SAFETY_CLEAR = "CLEAR"
SAFETY_BLOCKED = "BLOCKED"
SAFETY_NOT_EVALUATED = "NOT_EVALUATED"
CAPACITY_UNKNOWN = "UNKNOWN"
CAPACITY_SATURATED = "SATURATED"
CAPACITY_NO_SATURATION_OBSERVED = "NO_SATURATION_OBSERVED"
CAPACITY_NOT_EVALUATED = "NOT_EVALUATED"

PROJECTION_COMPILED = "COMPILED"
PROJECTION_SINGLE_WORK_ORDER_SPEC = "SINGLE_WORK_ORDER_SPEC"
PROJECTION_PREVIEW_ONLY = "PREVIEW_ONLY"
PROJECTION_REFUSED = "REFUSED"
PROJECTION_NATIVE_REFUSED = "NATIVE_REFUSED"

TRANSFER_SAME_WORKTREE_CHECKPOINT = "SAME_WORKTREE_RUNNER_CHECKPOINT"
TRANSFER_HOST_INTEGRATION = "HOST_INTEGRATION_BEFORE_DISPATCH"
TRANSFER_MECHANISMS = (TRANSFER_SAME_WORKTREE_CHECKPOINT, TRANSFER_HOST_INTEGRATION)

# The Runner's own default (`WorkerSpec.dependency_policy`); never forwarded,
# only re-checked on the compiled plan.
NATIVE_DEPENDENCY_POLICY = "success"

DEFERRED_TO_LATER_PHASES = (
    "SELECTIVE_RESUME:WOF-05/06",
    "DESCENDANT_EVIDENCE_INVALIDATION:WOF-05/06",
    "DURABLE_AUTHORIZATION:WOF-05/06",
    "ATOMIC_ADMISSION_RESERVATION:WOF-05",
    "DIRECTOR_SUBMISSION:WOF-04B/05",
)

UNSUPPORTED_V1_NODE_FIELDS = ("fallback_providers", "metadata", "resume_from", "dependencies")

# Mapping keys that claim authority a proposal can never hold.
_AUTHORITY_CLAIM_KEYS = frozenset({
    "acceptance_commands", "allow_shell", "approval", "approved", "authorization", "authorize_path",
    "authorize_paths", "authorized", "authorized_scope", "backoff_seconds", "capabilities", "checkpoint_policy",
    "command", "commands", "completion_policy", "deadline_utc", "dependency_policy", "execution_permit",
    "max_attempts", "max_workers", "model", "not_before_utc", "owner", "permissions", "policy", "priority",
    "project_id", "provider", "provider_limits", "required_capabilities", "shell", "status", "submit",
    "timeout_seconds", "transfer", "transfers", "validated", "work_order", "worktree",
})

# Keys `fabric_wof_contract` writes into `DirectorWorkOrderSpec.metadata`.
LINEAGE_METADATA_KEYS = frozenset({
    "wof_schema", "wof_objective_id", "wof_draft_id", "wof_draft_version", "wof_draft_digest",
    "wof_parent_digest", "wof_baseline_sha", "wof_policy_digest", "wof_work_order_sha256",
    "wof_authorization_id",
})

# Every `DirectorWorkOrderSpec` field and how it reaches the blueprint. A new
# native field is refused (SPEC_FIELD_UNSUPPORTED) until mapped explicitly.
_SPEC_FIELDS_HANDLED = frozenset({
    "worktree", "work_order_text", "mode", "provider", "model", "authorize_paths", "required_capabilities",
    "allow_shell", "checkpoint_policy", "timeout_seconds", "metadata", "completion_policy", "acceptance_commands",
})

_AUTHORIZATION_CODES = frozenset({
    "AUTHORIZATION_MISSING", "AUTHORIZATION_REQUIRED", "AUTHORIZATION_INVALID", "AUTHORIZATION_FOREIGN_DRAFT",
    "AUTHORIZATION_STALE",
})

_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_SHA_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_DIGEST_RE = re.compile(r"[0-9a-f]{64}")
_GLOB_CHARS = frozenset("*?[]{}")
_FORBIDDEN_TEXT_CATEGORIES = frozenset({"Cc", "Cf", "Cn", "Co", "Cs", "Zl", "Zp"})


# ---------------------------------------------------------------------------
# Findings
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ComposerFinding:
    code: str
    node_id: Optional[str]
    message: str


@dataclass(frozen=True)
class NativeError:
    """One native `BlueprintError`/`ManifestError` entry, unchanged."""

    code: str
    worker: Optional[str]
    message: str


class ComposerError(Exception):
    """Refusal of structured input; nothing was planned or projected."""

    def __init__(self, findings):
        self.findings = tuple(findings)
        super().__init__("; ".join(f"{f.code}: {f.message}" for f in self.findings))


def _f(code: str, node_id: Optional[str], message: str) -> ComposerFinding:
    return ComposerFinding(code=code, node_id=node_id, message=message)


def _sorted_findings(findings) -> tuple:
    unique = {(f.code, f.node_id or "", f.message): f for f in findings}
    return tuple(unique[key] for key in sorted(unique))


def _wof_findings(exc: "wof.WofError", node_id: str) -> list:
    return [_f(item.code, node_id, f"{item.field}: {item.message}" if item.field else item.message)
            for item in exc.findings]


# ---------------------------------------------------------------------------
# Inputs: proposal (data) and host context (trusted)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ProposalNode:
    """One proposed Work Order. `draft_ref` identifies a WOF draft; the
    draft itself is materialized only by the host at projection. Mode,
    `write_scope` and `read_refs` are the REQUESTED footprint (repository-
    relative, WOF canonical form), never authority."""

    node_id: str
    objective: str
    depends_on: tuple
    draft_ref: "wof.DraftIdentity"
    mode: str
    write_scope: tuple = ()
    read_refs: tuple = ()
    requires_upstream_artifacts: bool = False


@dataclass(frozen=True)
class DagProposal:
    proposal_id: str
    objective_id: str
    baseline_sha: str
    nodes: tuple
    schema: str = PROPOSAL_SCHEMA


@dataclass(frozen=True)
class HostWorktreeBinding:
    """Host-attested execution place of one node: absolute worktree path,
    project (repository) id, the commit the worktree is at, the campaign that
    owns it (None = unknown) and the observed link state of the worktree."""

    node_id: str
    worktree: str
    project_id: str
    head_sha: str
    owner: Optional[str]
    link_state: str = cf.LINK_UNKNOWN
    sources: tuple = ()


@dataclass(frozen=True)
class ArtifactTransfer:
    """Host guarantee that `downstream` will see `upstream`'s produced code."""

    upstream: str
    downstream: str
    mechanism: str


@dataclass(frozen=True)
class NodeDemand:
    """Host-declared demand of one node, in WOF-05A1 admission data types."""

    node_id: str
    resources: tuple = ()
    providers: tuple = ()


@dataclass(frozen=True)
class HostPlanningContext:
    campaign_id: str
    current_baseline_sha: str
    allowed_roots: tuple
    bindings: tuple
    transfers: tuple = ()
    inventory: Optional["adm.AdmissionInventory"] = None
    demands: tuple = ()
    usage: Optional["adm.StateView"] = None


@dataclass(frozen=True)
class NodeMaterial:
    """Host-materialized inputs of one node for projection. `work_order_path`
    must name an EXISTING file whose bytes are exactly the authorized
    rendered Work Order; it is never written here."""

    node_id: str
    draft: "wof.WorkOrderDraft"
    policy: "wof.HostExecutionPolicy"
    authorization: Optional["wof.HostAuthorization"] = None
    work_order_path: Optional[str] = None


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PlannedNode:
    node_id: str
    objective: str
    depends_on: tuple
    ancestors: tuple
    mode: str
    write_scope: tuple
    read_refs: tuple
    requires_upstream_artifacts: bool
    draft_ref: "wof.DraftIdentity"


@dataclass(frozen=True)
class DagPlan:
    """Recommendation + safety + consultative capacity. Never a permit, never
    admitted capacity, never executed, never persisted."""

    proposal_id: Optional[str]
    objective_id: Optional[str]
    baseline_sha: Optional[str]
    route: str
    plan_status: str
    safety_status: str
    capacity_status: str
    nodes: tuple
    independent_pairs: tuple
    plan_errors: tuple
    safety_findings: tuple
    capacity_findings: tuple
    advisories: tuple
    proposal_digest: Optional[str]
    context_digest: Optional[str]
    conflict_request_fingerprint: Optional[str]
    fingerprint: str
    schema: str = field(default=PLAN_SCHEMA, init=False)
    marker: str = field(default=PLAN_MARKER, init=False)
    deferred_to_later_phases: tuple = field(default=DEFERRED_TO_LATER_PHASES, init=False)
    native_validation_at_projection_only: bool = field(default=True, init=False)
    capacity_admitted: bool = field(default=False, init=False)
    authorizes_execution: bool = field(default=False, init=False)
    executed: bool = field(default=False, init=False)
    durable_state_written: bool = field(default=False, init=False)


@dataclass(frozen=True)
class DagProjection:
    """Projection outcome. `compilation` (COMPILED only) is the native
    `BlueprintCompilation` for a later governed caller; `single_spec`
    (SINGLE_WORK_ORDER_SPEC only) the native `DirectorWorkOrderSpec`. Neither
    is submitted here."""

    proposal_id: Optional[str]
    plan_fingerprint: Optional[str]
    route: str
    status: str
    reasons: tuple
    native_errors: tuple
    previews: tuple
    lineage: tuple
    blueprint_plan: Optional["bp.BlueprintPlan"]
    fingerprint: str
    compilation: Optional["bp.BlueprintCompilation"] = field(default=None, compare=False)
    single_spec: Optional["director.DirectorWorkOrderSpec"] = field(default=None, compare=False)
    schema: str = field(default=PROJECTION_SCHEMA, init=False)
    marker: str = field(default=PROJECTION_MARKER, init=False)
    deferred_to_later_phases: tuple = field(default=DEFERRED_TO_LATER_PHASES, init=False)
    submitted: bool = field(default=False, init=False)
    executed: bool = field(default=False, init=False)
    execution_permit: bool = field(default=False, init=False)
    capacity_admitted: bool = field(default=False, init=False)
    durable_state_written: bool = field(default=False, init=False)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _canonical(payload) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _safe_id(value) -> bool:
    return isinstance(value, str) and _ID_RE.fullmatch(value) is not None


def _is_sha(value) -> bool:
    return isinstance(value, str) and _SHA_RE.fullmatch(value) is not None


def _clean_text(value, max_chars: int) -> bool:
    return (
        isinstance(value, str) and 0 < len(value) <= max_chars and value == value.strip()
        and all(unicodedata.category(c) not in _FORBIDDEN_TEXT_CATEGORIES for c in value)
    )


def _dataclass_digest(value) -> Optional[str]:
    """sha256 of the canonical dataclass content, or None when the value is
    not a dataclass instance or not canonically serializable."""
    if not dataclasses.is_dataclass(value) or isinstance(value, type):
        return None
    try:
        return _sha256_text(_canonical(dataclasses.asdict(value)))
    except (TypeError, ValueError):
        return None


def _literal_prefix(rel: str) -> str:
    """The literal leading segments of a (validated) scope entry: a glob
    claims at least everything below its literal prefix."""
    out = []
    for part in rel.split("/"):
        if set(part) & _GLOB_CHARS:
            break
        out.append(part)
    return "/".join(out)


def _join(worktree: str, flavor: str, rel: str) -> str:
    sep = "\\" if flavor == cf.FLAVOR_WINDOWS else "/"
    return worktree.rstrip("\\/") + sep + rel.replace("/", sep)


# ---------------------------------------------------------------------------
# Structured input
# ---------------------------------------------------------------------------

_PROPOSAL_KEYS = frozenset({"schema", "proposal_id", "objective_id", "baseline_sha", "nodes"})
_NODE_KEYS = frozenset({
    "node_id", "objective", "depends_on", "draft_ref", "mode", "write_scope", "read_refs",
    "requires_upstream_artifacts",
})
_DRAFT_REF_KEYS = frozenset(f.name for f in dataclasses.fields(wof.DraftIdentity))


def _key_findings(keys, known, prefix: str, node_id: Optional[str]) -> list:
    findings = []
    for key in sorted(k for k in keys if isinstance(k, str) and k not in known):
        if key in UNSUPPORTED_V1_NODE_FIELDS:
            findings.append(_f("UNSUPPORTED_V1_FIELD", node_id, f"{prefix}{key!r} is not supported by the native V1 blueprint"))
        elif key.lower() in _AUTHORITY_CLAIM_KEYS:
            findings.append(_f("AUTHORITY_FIELD_REFUSED", node_id, f"a proposal may not set {prefix}{key!r}"))
        else:
            findings.append(_f("UNKNOWN_FIELD", node_id, f"unknown field {prefix}{key!r}"))
    if any(not isinstance(k, str) for k in keys):
        findings.append(_f("INVALID_TYPE", node_id, f"{prefix}field names must be strings"))
    return findings


def _str_list(value) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def proposal_from_mapping(data) -> DagProposal:
    """Strict structured input (e.g. inference output): unknown keys refused,
    authority claims refused as AUTHORITY_FIELD_REFUSED, native V1
    unsupported fields as UNSUPPORTED_V1_FIELD, JSON lists become tuples.
    The returned proposal is NOT validated as a plan; `plan_dag` does that."""
    if not isinstance(data, dict):
        raise ComposerError([_f("INVALID_TYPE", None, "proposal data must be an object")])
    findings = _key_findings(data.keys(), _PROPOSAL_KEYS, "", None)
    for key in sorted(_PROPOSAL_KEYS - {"schema"}):
        if key not in data:
            findings.append(_f("MISSING_FIELD", None, f"{key!r} is required"))
    raw_nodes = data.get("nodes")
    if not isinstance(raw_nodes, list):
        findings.append(_f("INVALID_TYPE", None, "nodes must be a list"))
        raw_nodes = []
    nodes = []
    for index, raw in enumerate(raw_nodes):
        label = raw.get("node_id") if isinstance(raw, dict) and isinstance(raw.get("node_id"), str) else f"#{index}"
        if not isinstance(raw, dict):
            findings.append(_f("INVALID_TYPE", label, "node must be an object"))
            continue
        node_findings = _key_findings(raw.keys(), _NODE_KEYS, "", label)
        for key in ("node_id", "objective", "depends_on", "draft_ref", "mode"):
            if key not in raw:
                node_findings.append(_f("MISSING_FIELD", label, f"{key!r} is required"))
        for key in ("depends_on", "write_scope", "read_refs"):
            if key in raw and not _str_list(raw[key]):
                node_findings.append(_f("INVALID_TYPE", label, f"{key} must be a list of strings"))
        ref = raw.get("draft_ref")
        if not isinstance(ref, dict):
            node_findings.append(_f("INVALID_TYPE", label, "draft_ref must be an object"))
        else:
            node_findings += _key_findings(ref.keys(), _DRAFT_REF_KEYS, "draft_ref.", label)
            node_findings += [
                _f("MISSING_FIELD", label, f"draft_ref.{key!r} is required") for key in sorted(_DRAFT_REF_KEYS - set(ref))
            ]
        artifacts = raw.get("requires_upstream_artifacts", False)
        if not isinstance(artifacts, bool):
            node_findings.append(_f("INVALID_TYPE", label, "requires_upstream_artifacts must be a boolean"))
        findings += node_findings
        if node_findings:
            continue
        nodes.append(ProposalNode(
            node_id=raw["node_id"], objective=raw["objective"], depends_on=tuple(raw["depends_on"]),
            draft_ref=wof.DraftIdentity(**{key: ref[key] for key in sorted(_DRAFT_REF_KEYS)}), mode=raw["mode"],
            write_scope=tuple(raw.get("write_scope", [])), read_refs=tuple(raw.get("read_refs", [])),
            requires_upstream_artifacts=artifacts,
        ))
    if findings:
        raise ComposerError(_sorted_findings(findings))
    return DagProposal(
        proposal_id=data["proposal_id"], objective_id=data["objective_id"], baseline_sha=data["baseline_sha"],
        nodes=tuple(nodes), schema=data.get("schema", PROPOSAL_SCHEMA),
    )


# ---------------------------------------------------------------------------
# Plan: structure
# ---------------------------------------------------------------------------

def _scope_findings(value, name: str, node_id: str, *, allow_glob: bool) -> list:
    """Native `normalize_authorized_scope` plus the WOF canonical rules (no
    `.git`, no ':'/'~', globs only below a literal first segment)."""
    if type(value) is not tuple:
        return [_f("NOT_IMMUTABLE", node_id, f"{name} must be a tuple")]
    if len(value) > MAX_SCOPE_ITEMS:
        return [_f("TOO_MANY_ITEMS", node_id, f"{name} declares more than {MAX_SCOPE_ITEMS} entries")]
    findings = []
    for item in value:
        if not _clean_text(item, wof.MAX_ITEM_CHARS):
            findings.append(_f("SCOPE_INVALID", node_id, f"{name} entries must be clean single-line strings"))
            continue
        try:
            normalized = claude_runner.normalize_authorized_scope(item)
        except ValueError as exc:
            findings.append(_f("SCOPE_INVALID", node_id, f"{name}: {exc}"))
            continue
        if normalized != item:
            findings.append(_f("SCOPE_NOT_CANONICAL", node_id, f"{name}: {item!r} is not canonical ({normalized!r})"))
            continue
        segments = item.split("/")
        if any(s.lower() == ".git" for s in segments) or ":" in item or item.startswith("~"):
            findings.append(_f("SCOPE_INVALID", node_id, f"{name}: {item!r} targets Git internals or is unsafe"))
            continue
        globbed = [i for i, s in enumerate(segments) if set(s) & _GLOB_CHARS]
        if globbed and (not allow_glob or globbed[0] == 0):
            findings.append(_f("SCOPE_INVALID", node_id, f"{name}: {item!r} uses a wildcard that is not allowed here"))
    if not findings and len(set(value)) != len(value):
        findings.append(_f("DUPLICATE_ITEM", node_id, f"{name} contains duplicate entries"))
    return findings


def _draft_ref_findings(ref, node_id: str, proposal: DagProposal) -> list:
    if type(ref) is not wof.DraftIdentity:
        return [_f("DRAFT_REF_INVALID", node_id, "draft_ref must be a fabric_wof_contract.DraftIdentity")]
    findings = []
    if ref.schema != wof.DRAFT_SCHEMA:
        findings.append(_f("DRAFT_REF_INVALID", node_id, f"draft_ref.schema must be {wof.DRAFT_SCHEMA!r}"))
    if not (_safe_id(ref.objective_id) and _safe_id(ref.draft_id)):
        findings.append(_f("DRAFT_REF_INVALID", node_id, "draft_ref ids must be safe ids"))
    if type(ref.version) is not int or not 1 <= ref.version <= wof.MAX_VERSION:
        findings.append(_f("DRAFT_REF_INVALID", node_id, "draft_ref.version must be a positive integer"))
    if not (isinstance(ref.draft_digest, str) and _DIGEST_RE.fullmatch(ref.draft_digest)):
        findings.append(_f("DRAFT_REF_INVALID", node_id, "draft_ref.draft_digest must be a sha256 hex digest"))
    if ref.parent_digest is not None and not (isinstance(ref.parent_digest, str) and _DIGEST_RE.fullmatch(ref.parent_digest)):
        findings.append(_f("DRAFT_REF_INVALID", node_id, "draft_ref.parent_digest must be None or a sha256 digest"))
    if not _is_sha(ref.baseline_sha):
        findings.append(_f("DRAFT_REF_INVALID", node_id, "draft_ref.baseline_sha must be a full commit id"))
    elif ref.baseline_sha != proposal.baseline_sha:
        findings.append(_f("NODE_BASELINE_MISMATCH", node_id, "draft_ref baseline differs from the proposal baseline"))
    if ref.objective_id != proposal.objective_id:
        findings.append(_f("NODE_OBJECTIVE_MISMATCH", node_id, "draft_ref objective differs from the proposal objective"))
    return findings


def _node_findings(node, index: int, proposal: DagProposal) -> list:
    if type(node) is not ProposalNode:
        return [_f("NODE_INVALID_TYPE", f"#{index}", "node must be a ProposalNode")]
    if not _safe_id(node.node_id):
        return [_f("NODE_ID_INVALID", f"#{index}", f"node_id must match {_ID_RE.pattern}")]
    nid = node.node_id
    findings = []
    if not _clean_text(node.objective, MAX_OBJECTIVE_CHARS):
        findings.append(_f("OBJECTIVE_INVALID", nid, f"objective must be clean text of 1..{MAX_OBJECTIVE_CHARS} chars"))
    if type(node.depends_on) is not tuple:
        findings.append(_f("NOT_IMMUTABLE", nid, "depends_on must be a tuple"))
    elif any(not isinstance(d, str) for d in node.depends_on):
        findings.append(_f("DEPENDENCY_INVALID", nid, "depends_on entries must be node ids"))
    elif len(set(node.depends_on)) != len(node.depends_on):
        findings.append(_f("DUPLICATE_DEPENDENCY", nid, "depends_on names a node more than once"))
    if type(node.requires_upstream_artifacts) is not bool:
        findings.append(_f("INVALID_TYPE", nid, "requires_upstream_artifacts must be a boolean"))
    elif node.requires_upstream_artifacts and type(node.depends_on) is tuple and not node.depends_on:
        findings.append(_f("ARTIFACTS_WITHOUT_DEPENDENCY", nid, "a node needing upstream artifacts must depend on their producer"))
    if not (isinstance(node.mode, str) and node.mode in wof.MODES):
        findings.append(_f("MODE_INVALID", nid, f"mode must be one of {list(wof.MODES)}"))
    write_findings = _scope_findings(node.write_scope, "write_scope", nid, allow_glob=True)
    findings += write_findings
    findings += _scope_findings(node.read_refs, "read_refs", nid, allow_glob=False)
    if not write_findings and node.mode in wof.MODES and (node.mode == providers.MODE_WRITE) != bool(node.write_scope):
        findings.append(_f("MODE_SCOPE_INCOHERENT", nid, "write mode requires a write_scope; read-only declares none"))
    findings += _draft_ref_findings(node.draft_ref, nid, proposal)
    return findings


def _structure(proposal) -> tuple:
    """(errors, nodes in declared order, ancestors by id). Graph checks run
    only over well-typed nodes; any error makes the plan INVALID."""
    if type(proposal) is not DagProposal:
        return [_f("PROPOSAL_INVALID_TYPE", None, "proposal must be a DagProposal")], [], {}
    errors = []
    if proposal.schema != PROPOSAL_SCHEMA:
        errors.append(_f("PROPOSAL_SCHEMA_INVALID", None, f"schema must be {PROPOSAL_SCHEMA!r}"))
    if not _safe_id(proposal.proposal_id):
        errors.append(_f("PROPOSAL_ID_INVALID", None, f"proposal_id must match {_ID_RE.pattern}"))
    if not _safe_id(proposal.objective_id):
        errors.append(_f("OBJECTIVE_ID_INVALID", None, "objective_id must be a safe id"))
    if not _is_sha(proposal.baseline_sha):
        errors.append(_f("BASELINE_INVALID", None, "baseline_sha must be a full lowercase commit id"))
    if type(proposal.nodes) is not tuple:
        return errors + [_f("NOT_IMMUTABLE", None, "nodes must be a tuple")], [], {}
    if not proposal.nodes:
        return errors + [_f("NO_NODES", None, "a proposal declares at least one node")], [], {}
    if len(proposal.nodes) > MAX_DAG_NODES:
        return errors + [_f(
            "TOO_MANY_NODES", None, f"the native DAG blueprint accepts at most {MAX_DAG_NODES} nodes",
        )], [], {}
    nodes, seen, drafts = [], set(), set()
    for index, node in enumerate(proposal.nodes):
        node_errors = _node_findings(node, index, proposal)
        errors += node_errors
        if type(node) is not ProposalNode or not _safe_id(node.node_id):
            continue
        if node.node_id in seen:
            errors.append(_f("DUPLICATE_NODE_ID", node.node_id, f"duplicate node id {node.node_id!r}"))
            continue
        seen.add(node.node_id)
        if type(node.draft_ref) is wof.DraftIdentity:
            if node.draft_ref.draft_id in drafts:
                errors.append(_f("DUPLICATE_DRAFT_REF", node.node_id, "two nodes reference the same draft"))
            drafts.add(node.draft_ref.draft_id)
        if type(node.depends_on) is tuple and all(isinstance(d, str) for d in node.depends_on):
            nodes.append(node)
    by_id = {n.node_id: n for n in nodes}
    for node in nodes:
        for dep in node.depends_on:
            if dep == node.node_id:
                errors.append(_f("SELF_DEPENDENCY", node.node_id, "node depends on itself"))
            elif dep not in seen:
                errors.append(_f("UNKNOWN_DEPENDENCY", node.node_id, f"depends_on references unknown node {dep!r}"))
    # Kahn over known edges, declared order as tie-break (determinism only).
    remaining = {n.node_id: {d for d in n.depends_on if d in by_id and d != n.node_id} for n in nodes}
    order = []
    while True:
        ready = [n.node_id for n in nodes if n.node_id in remaining and not remaining[n.node_id]]
        if not ready:
            break
        for nid in ready:
            order.append(nid)
            del remaining[nid]
        for deps in remaining.values():
            deps.difference_update(ready)
    if remaining:
        errors.append(_f("DEPENDENCY_CYCLE", None, "dependency cycle among: " + ", ".join(sorted(remaining))))
        return errors, nodes, {}
    ancestors: dict = {}
    for nid in order:
        acc = set()
        for dep in by_id[nid].depends_on:
            if dep in ancestors:
                acc.add(dep)
                acc |= ancestors[dep]
        ancestors[nid] = frozenset(acc)
    return errors, nodes, ancestors


# ---------------------------------------------------------------------------
# Plan: safety (host context)
# ---------------------------------------------------------------------------

def _binding_findings(binding, proposal: DagProposal, campaign_id) -> list:
    nid = binding.node_id
    findings = []
    reasons, key = cf.target_key(binding.worktree) if isinstance(binding.worktree, str) else (("x",), None)
    if key is None or not Path(binding.worktree).is_absolute():
        findings.append(_f("WORKTREE_PATH_INVALID", nid, "worktree must be a clean absolute path (FCP-9B target_key)"))
    if not _safe_id(binding.project_id):
        findings.append(_f("PROJECT_ID_INVALID", nid, "project_id must be a safe id"))
    if not _is_sha(binding.head_sha):
        findings.append(_f("WORKTREE_HEAD_INVALID", nid, "head_sha must be a full commit id"))
    elif binding.head_sha != proposal.baseline_sha:
        findings.append(_f("WORKTREE_NOT_AT_BASELINE", nid, "host-attested worktree head is not the proposal baseline"))
    if binding.owner is None:
        findings.append(_f("WORKTREE_OWNERSHIP_UNKNOWN", nid, "the host did not attest who owns the worktree"))
    elif binding.owner != campaign_id:
        findings.append(_f("WORKTREE_OWNERSHIP_FOREIGN", nid, "the worktree is owned by another campaign"))
    if not (isinstance(binding.link_state, str) and binding.link_state in cf.LINK_STATES):
        findings.append(_f("LINK_STATE_INVALID", nid, f"link_state must be one of {list(cf.LINK_STATES)}"))
    if type(binding.sources) is not tuple or any(type(s) is not cf.SourceClaim for s in binding.sources):
        findings.append(_f("SOURCES_INVALID", nid, "sources must be a tuple of fabric_scheduler_conflicts.SourceClaim"))
    return findings


def _worker_claims(node: ProposalNode, binding: HostWorktreeBinding, flavor: str) -> "cf.WorkerClaims":
    claims = [
        cf.PathClaim(_join(binding.worktree, flavor, _literal_prefix(rel)), cf.ACCESS_WRITE, binding.link_state)
        for rel in node.write_scope
    ]
    claims += [cf.PathClaim(_join(binding.worktree, flavor, rel), cf.ACCESS_READ, binding.link_state)
               for rel in node.read_refs]
    claims += list(binding.sources)
    return cf.WorkerClaims(
        worker_id=node.node_id, mode=node.mode, worktree=binding.worktree,
        worktree_link_state=binding.link_state, claims=tuple(claims),
    )


def _relative_keys(node: ProposalNode, binding: HostWorktreeBinding, wt_key: tuple) -> Optional[list]:
    keys = []
    for rel in node.write_scope:
        reasons, key = cf.target_key(_join(binding.worktree, wt_key[0], _literal_prefix(rel)))
        if reasons or not cf.encloses(wt_key, key) or len(key) <= len(wt_key):
            return None
        keys.append(key[len(wt_key):])
    return keys


def _safety(proposal: DagProposal, nodes: list, ancestors: dict, context) -> tuple:
    """(safety findings, advisories, conflict request fingerprint)."""
    if type(context) is not HostPlanningContext:
        return [_f("HOST_CONTEXT_INVALID", None, "context must be a HostPlanningContext")], [], None
    findings, advisories = [], []
    if not _safe_id(context.campaign_id):
        findings.append(_f("CAMPAIGN_ID_INVALID", None, "campaign_id must be a safe id"))
    if not _is_sha(context.current_baseline_sha):
        findings.append(_f("BASELINE_INVALID", None, "current_baseline_sha must be a full commit id"))
    elif context.current_baseline_sha != proposal.baseline_sha:
        findings.append(_f("BASELINE_CHANGED", None, "the host baseline moved since the proposal was made"))

    by_id = {n.node_id: n for n in nodes}
    bindings: dict = {}
    if type(context.bindings) is not tuple:
        findings.append(_f("BINDINGS_INVALID", None, "bindings must be a tuple"))
    else:
        for binding in context.bindings:
            if type(binding) is not HostWorktreeBinding:
                findings.append(_f("BINDINGS_INVALID", None, "bindings must be HostWorktreeBinding entries"))
            elif not isinstance(binding.node_id, str) or binding.node_id not in by_id:
                findings.append(_f("BINDING_UNKNOWN_NODE", None, f"binding for unknown node {binding.node_id!r}"))
            elif binding.node_id in bindings:
                findings.append(_f("BINDING_DUPLICATE", binding.node_id, "node is bound more than once"))
            else:
                bindings[binding.node_id] = binding
                findings += _binding_findings(binding, proposal, context.campaign_id)
    for nid in by_id:
        if nid not in bindings:
            findings.append(_f("BINDING_MISSING", nid, "the host did not bind this node to a worktree"))

    def independent(a: str, b: str) -> bool:
        return a != b and a not in ancestors[b] and b not in ancestors[a]

    conflict_fingerprint = None
    bound = [n for n in nodes if n.node_id in bindings and cf.target_key(bindings[n.node_id].worktree)[1] is not None
             and type(bindings[n.node_id].sources) is tuple
             and all(type(s) is cf.SourceClaim for s in bindings[n.node_id].sources)]
    wt_keys = {n.node_id: cf.target_key(bindings[n.node_id].worktree)[1] for n in bound}
    if len(bound) == len(nodes):
        too_many = [n.node_id for n in bound if len(n.write_scope) + len(n.read_refs)
                    + len(bindings[n.node_id].sources) > cf.MAX_CLAIMS_PER_WORKER]
        for nid in too_many:
            findings.append(_f("ISOLATION_UNPROVEN", nid, f"more than {cf.MAX_CLAIMS_PER_WORKER} claims cannot be analysed"))
        if not too_many:
            graph = cf.analyze_conflicts(cf.ConflictRequest(
                dag_id=proposal.proposal_id, allowed_roots=context.allowed_roots,
                workers=tuple(_worker_claims(n, bindings[n.node_id], wt_keys[n.node_id][0]) for n in bound),
            ))
            if graph.outcome == cf.REFUSED:
                findings.append(_f(
                    "CONFLICT_ANALYSIS_REFUSED", None, "FCP-9B refused the request: " + ", ".join(graph.request_reasons),
                ))
            else:
                conflict_fingerprint = graph.request_fingerprint
                for wnode in graph.nodes:
                    if wnode.status == cf.UNKNOWN:
                        findings.append(_f("ISOLATION_UNPROVEN", wnode.worker_id, ", ".join(wnode.reasons)))
                for edge in graph.edges:
                    blocking = [r for r in edge.reasons if r in cf.BLOCKING_EDGE_REASONS
                                and r != cf.RESOURCE_UNIDENTIFIED_PEER]
                    if cf.WORKTREE_NESTED in blocking:
                        findings.append(_f("WORKTREE_NESTED", edge.worker_a, f"{edge.worker_a} / {edge.worker_b}"))
                    elif blocking and independent(edge.worker_a, edge.worker_b):
                        findings.append(_f(
                            "CONCURRENT_CONFLICT", edge.worker_a,
                            f"{edge.worker_a} / {edge.worker_b} are not ordered: " + ", ".join(edge.reasons),
                        ))
    else:
        findings.append(_f("CONFLICT_ANALYSIS_UNAVAILABLE", None, "not every node has a valid worktree binding"))

    # Same project, different worktrees, overlapping write scope: the
    # composer cannot prove how those branches would ever integrate.
    writers = [n for n in bound if n.mode == providers.MODE_WRITE]
    rel_keys = {n.node_id: _relative_keys(n, bindings[n.node_id], wt_keys[n.node_id]) for n in writers}
    for i, a in enumerate(writers):
        for b in writers[i + 1:]:
            ba, bb = bindings[a.node_id], bindings[b.node_id]
            if ba.project_id != bb.project_id or wt_keys[a.node_id] == wt_keys[b.node_id]:
                continue
            ka, kb = rel_keys[a.node_id], rel_keys[b.node_id]
            if ka is None or kb is None:
                findings.append(_f("ISOLATION_UNPROVEN", a.node_id, f"write scope of {a.node_id}/{b.node_id} not keyable"))
            elif any(cf.overlaps(x, y) for x in ka for y in kb):
                findings.append(_f(
                    "PROJECT_WRITE_OVERLAP", a.node_id,
                    f"{a.node_id} / {b.node_id} write overlapping paths of project {ba.project_id!r} in different worktrees",
                ))

    findings += _transfer_findings(nodes, by_id, bindings, wt_keys, context.transfers, advisories)
    return findings, advisories, conflict_fingerprint


def _transfer_findings(nodes, by_id, bindings, wt_keys, transfers, advisories: list) -> list:
    findings = []
    declared: dict = {}
    if type(transfers) is not tuple:
        return [_f("TRANSFERS_INVALID", None, "transfers must be a tuple")]
    for transfer in transfers:
        if type(transfer) is not ArtifactTransfer:
            findings.append(_f("TRANSFERS_INVALID", None, "transfers must be ArtifactTransfer entries"))
            continue
        edge = (transfer.upstream, transfer.downstream)
        if (not isinstance(transfer.downstream, str) or transfer.downstream not in by_id
                or transfer.upstream not in by_id[transfer.downstream].depends_on):
            findings.append(_f("TRANSFER_EDGE_UNKNOWN", None, f"transfer {edge!r} does not follow a declared direct dependency"))
        elif transfer.mechanism not in TRANSFER_MECHANISMS:
            findings.append(_f("TRANSFER_MECHANISM_INVALID", transfer.downstream, f"mechanism must be one of {list(TRANSFER_MECHANISMS)}"))
        elif edge in declared:
            findings.append(_f("TRANSFER_DUPLICATE", transfer.downstream, f"transfer {edge} declared twice"))
        else:
            declared[edge] = transfer.mechanism
    for node in nodes:
        for dep in node.depends_on:
            if dep not in by_id:
                continue
            same = node.node_id in wt_keys and dep in wt_keys and wt_keys[node.node_id] == wt_keys[dep]
            if not node.requires_upstream_artifacts:
                if not same:
                    advisories.append(_f(
                        "DEPENDENCY_ORDER_ONLY", node.node_id,
                        f"{dep} -> {node.node_id} orders execution only; no artifact transfer between worktrees",
                    ))
                continue
            mechanism = declared.get((dep, node.node_id))
            if mechanism is None:
                findings.append(_f(
                    "ARTIFACT_TRANSFER_UNPROVEN", node.node_id,
                    f"needs artifacts of {dep} but the host declared no transfer; depends_on does not integrate Git changes",
                ))
            elif mechanism == TRANSFER_HOST_INTEGRATION:
                findings.append(_f(
                    "EXECUTABLE_REQUIRES_HOST_INTEGRATION", node.node_id,
                    f"{dep} -> {node.node_id}: the native blueprint has no integration step between nodes",
                ))
            elif not same or by_id[dep].mode != providers.MODE_WRITE:
                findings.append(_f(
                    "TRANSFER_MECHANISM_INVALID", node.node_id,
                    f"{TRANSFER_SAME_WORKTREE_CHECKPOINT} needs {dep} to write in the same worktree",
                ))
    return findings


# ---------------------------------------------------------------------------
# Plan: capacity (consultative only)
# ---------------------------------------------------------------------------

_CAPACITY_UNKNOWN_CODES = frozenset({
    "CAPACITY_INVENTORY_UNKNOWN", "CAPACITY_INVENTORY_INVALID", "NODE_DEMAND_UNKNOWN", "DEMAND_INVALID",
    "RESOURCE_UNDECLARED", "PROVIDER_QUOTA_UNDECLARED", "USAGE_UNOBSERVED",
})
_CAPACITY_SATURATED_CODES = frozenset({"DEMAND_EXCEEDS_CAPACITY", "RESOURCE_SATURATED", "PROVIDER_QUOTA_SATURATED"})


def _capacity(nodes: list, context) -> tuple:
    if type(context) is not HostPlanningContext:
        return CAPACITY_NOT_EVALUATED, []
    inv = context.inventory
    if inv is None:
        return CAPACITY_UNKNOWN, [_f("CAPACITY_INVENTORY_UNKNOWN", None, "the host declared no resource inventory")]
    if (type(inv) is not adm.AdmissionInventory or type(inv.resources) is not tuple or type(inv.providers) is not tuple
            or any(type(r) is not adm.ResourceCapacity for r in inv.resources)
            or any(type(p) is not adm.ProviderQuota for p in inv.providers)):
        return CAPACITY_UNKNOWN, [_f("CAPACITY_INVENTORY_INVALID", None, "inventory must be a typed AdmissionInventory")]
    capacity = {r.resource_id: r.capacity for r in inv.resources}
    slots = {p.provider_id: p.slots for p in inv.providers}
    findings = []
    usage = context.usage
    used_r = used_p = None
    if type(usage) is adm.StateView and usage.outcome == adm.OBSERVED:
        used_r = {rid: used for rid, used, _ in usage.resources}
        used_p = {pid: used for pid, used, _ in usage.providers}
    else:
        findings.append(_f("USAGE_UNOBSERVED", None, "no observed admission usage; saturation cannot be judged"))
    demands: dict = {}
    ids = {n.node_id for n in nodes}
    for demand in context.demands if type(context.demands) is tuple else (None,):
        if type(demand) is not NodeDemand or demand.node_id not in ids or demand.node_id in demands:
            findings.append(_f("DEMAND_INVALID", None, "demands must be unique NodeDemand entries of known nodes"))
            continue
        demands[demand.node_id] = demand
    for node in nodes:
        demand = demands.get(node.node_id)
        if demand is None or type(demand.resources) is not tuple or type(demand.providers) is not tuple or not (
            demand.resources or demand.providers
        ):
            findings.append(_f("NODE_DEMAND_UNKNOWN", node.node_id, "the host declared no resource/provider demand"))
            continue
        for item, kind, limits, used, undeclared, saturated in (
            *[(r, adm.ResourceDemand, capacity, used_r, "RESOURCE_UNDECLARED", "RESOURCE_SATURATED") for r in demand.resources],
            *[(p, adm.ProviderDemand, slots, used_p, "PROVIDER_QUOTA_UNDECLARED", "PROVIDER_QUOTA_SATURATED")
              for p in demand.providers],
        ):
            if type(item) is not kind:
                findings.append(_f("DEMAND_INVALID", node.node_id, "demand entries must be admission demand types"))
                continue
            ident = item.resource_id if kind is adm.ResourceDemand else item.provider_id
            amount = item.amount if kind is adm.ResourceDemand else item.slots
            if type(amount) is not int or amount < 1:
                findings.append(_f("DEMAND_INVALID", node.node_id, f"{ident!r}: amount must be a positive integer"))
            elif ident not in limits:
                findings.append(_f(undeclared, node.node_id, f"{ident!r} is not in the host inventory"))
            elif amount > limits[ident]:
                findings.append(_f("DEMAND_EXCEEDS_CAPACITY", node.node_id, f"{ident!r}: {amount} > {limits[ident]}"))
            elif used is not None and used.get(ident, 0) + amount > limits[ident]:
                findings.append(_f(saturated, node.node_id, f"{ident!r}: observed usage leaves no room for {amount}"))
    codes = {f.code for f in findings}
    if codes & _CAPACITY_SATURATED_CODES:
        return CAPACITY_SATURATED, findings
    if codes & _CAPACITY_UNKNOWN_CODES:
        return CAPACITY_UNKNOWN, findings
    return CAPACITY_NO_SATURATION_OBSERVED, findings


# ---------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------

def _plan_material(plan: DagPlan) -> dict:
    material = dataclasses.asdict(plan)
    material.pop("fingerprint")
    return material


def plan_fingerprint(plan: DagPlan) -> str:
    return _sha256_text(_canonical(_plan_material(plan)))


def verify_dag_plan(plan) -> bool:
    """True only for an untampered plan: exact type, constant flags intact and
    fingerprint matching its content."""
    if type(plan) is not DagPlan:
        return False
    constants = (
        plan.schema == PLAN_SCHEMA and plan.marker == PLAN_MARKER
        and plan.deferred_to_later_phases == DEFERRED_TO_LATER_PHASES
        and plan.native_validation_at_projection_only is True and plan.capacity_admitted is False
        and plan.authorizes_execution is False and plan.executed is False and plan.durable_state_written is False
    )
    try:
        return constants and plan.fingerprint == plan_fingerprint(plan)
    except (TypeError, ValueError):
        return False


def plan_dag(proposal, context=None) -> DagPlan:
    """Pure planning. Never raises on bad input: every problem is a finding.
    Without a host context safety and capacity are NOT_EVALUATED (and a plan
    cannot be projected)."""
    errors, nodes, ancestors = _structure(proposal)
    valid = not errors
    route = ROUTE_NONE
    if valid:
        route = ROUTE_SINGLE_WORK_ORDER if len(nodes) == 1 else ROUTE_DAG
    safety_findings, advisories, conflict_fp = [], [], None
    safety_status, capacity_status, capacity_findings = SAFETY_NOT_EVALUATED, CAPACITY_NOT_EVALUATED, []
    if valid and context is not None:
        safety_findings, advisories, conflict_fp = _safety(proposal, nodes, ancestors, context)
        safety_status = SAFETY_BLOCKED if safety_findings else SAFETY_CLEAR
        capacity_status, capacity_findings = _capacity(nodes, context)
    planned = tuple(
        PlannedNode(
            node_id=n.node_id, objective=n.objective, depends_on=n.depends_on,
            ancestors=tuple(sorted(ancestors[n.node_id])), mode=n.mode, write_scope=n.write_scope,
            read_refs=n.read_refs, requires_upstream_artifacts=n.requires_upstream_artifacts, draft_ref=n.draft_ref,
        )
        for n in nodes
    ) if valid else ()
    pairs = tuple(
        (a, b) for a in sorted(ancestors) for b in sorted(ancestors)
        if a < b and a not in ancestors[b] and b not in ancestors[a]
    ) if valid else ()
    typed = type(proposal) is DagProposal
    draft = DagPlan(
        proposal_id=proposal.proposal_id if typed and _safe_id(proposal.proposal_id) else None,
        objective_id=proposal.objective_id if typed and _safe_id(proposal.objective_id) else None,
        baseline_sha=proposal.baseline_sha if typed and _is_sha(proposal.baseline_sha) else None,
        route=route, plan_status=PLAN_VALID if valid else PLAN_INVALID, safety_status=safety_status,
        capacity_status=capacity_status, nodes=planned, independent_pairs=pairs,
        plan_errors=_sorted_findings(errors), safety_findings=_sorted_findings(safety_findings),
        capacity_findings=_sorted_findings(capacity_findings), advisories=_sorted_findings(advisories),
        proposal_digest=_dataclass_digest(proposal) if valid else None,
        context_digest=_dataclass_digest(context) if valid and context is not None else None,
        conflict_request_fingerprint=conflict_fp, fingerprint="",
    )
    return dataclasses.replace(draft, fingerprint=plan_fingerprint(draft))


# ---------------------------------------------------------------------------
# Projection
# ---------------------------------------------------------------------------

def blueprint_node_from_spec(node_id: str, spec, work_order_path: str, depends_on: tuple) -> "bp.BlueprintNode":
    """Explicit, total mapping of an authorized native spec onto a native V1
    `BlueprintNode`. Refuses (ComposerError) anything the blueprint cannot
    carry instead of translating it; `dependency_policy`, `priority`,
    `max_attempts` and `backoff_seconds` are never set (native defaults)."""
    if type(spec) is not director.DirectorWorkOrderSpec:
        raise ComposerError([_f("SPEC_INVALID", node_id, "spec must be a fabric_director.DirectorWorkOrderSpec")])
    findings = []
    names = {f.name for f in dataclasses.fields(spec)}
    if names != _SPEC_FIELDS_HANDLED:
        findings.append(_f(
            "SPEC_FIELD_UNSUPPORTED", node_id,
            "spec fields not representable in a V1 blueprint: " + ", ".join(sorted(names ^ _SPEC_FIELDS_HANDLED)),
        ))
    if spec.allow_shell is not False:
        findings.append(_f("SPEC_SHELL_REFUSED", node_id, "allow_shell is never projected"))
    metadata = spec.metadata if isinstance(spec.metadata, dict) else None
    if metadata is None or set(metadata) - LINEAGE_METADATA_KEYS:
        extra = sorted(set(metadata) - LINEAGE_METADATA_KEYS) if metadata is not None else ["<not a dict>"]
        findings.append(_f(
            "SPEC_METADATA_UNSUPPORTED", node_id,
            "V1 blueprints carry no metadata; only WOF lineage keys are accepted (kept in the projection): "
            + ", ".join(map(str, extra)),
        ))
    if findings:
        raise ComposerError(findings)
    return bp.BlueprintNode(
        id=node_id, worktree=spec.worktree, work_order=work_order_path, provider=spec.provider, mode=spec.mode,
        depends_on=tuple(depends_on), model=spec.model,
        required_capabilities=tuple(spec.required_capabilities) or None,
        authorize_path=tuple(spec.authorize_paths) or None, checkpoint_policy=spec.checkpoint_policy,
        timeout_seconds=spec.timeout_seconds, completion_policy=spec.completion_policy,
        acceptance_commands=tuple(spec.acceptance_commands) or None,
    )


def _material_for(pnode: PlannedNode, binding: HostWorktreeBinding, material) -> tuple:
    """(spec or None, preview or None, refusals, authorization findings)."""
    nid = pnode.node_id
    if type(material) is not NodeMaterial:
        return None, None, [_f("MATERIAL_INVALID", nid, "material must be a NodeMaterial")], []
    try:
        identity = wof.draft_identity(material.draft)
    except wof.WofError as exc:
        return None, None, _wof_findings(exc, nid), []
    except (TypeError, AttributeError):
        return None, None, [_f("MATERIAL_INVALID", nid, "draft must be a WorkOrderDraft")], []
    refusals = []
    if identity != pnode.draft_ref:
        refusals.append(_f("DRAFT_REF_STALE", nid, "the materialized draft is not the referenced identity"))
    draft = material.draft
    if (draft.mode != pnode.mode or set(draft.write_scope) != set(pnode.write_scope)
            or set(draft.context_refs) != set(pnode.read_refs)):
        refusals.append(_f("DRAFT_PROPOSAL_MISMATCH", nid, "draft mode/write_scope/context_refs differ from the proposal"))
    if type(material.policy) is not wof.HostExecutionPolicy or material.policy.worktree != binding.worktree:
        refusals.append(_f("POLICY_WORKTREE_MISMATCH", nid, "host policy worktree is not the host-bound worktree"))
    if refusals:
        return None, None, refusals, []
    validation = wof.validate_draft(draft, material.policy)
    if validation.errors or validation.authority_blocks:
        return None, None, [
            _f(item.code, nid, f"{item.field}: {item.message}" if item.field else item.message)
            for item in validation.authority_blocks + validation.errors
        ], []
    preview = wof.preview_work_order(draft, material.policy)
    if material.authorization is None:
        return None, preview, [], [_f("AUTHORIZATION_MISSING", nid, "no host authorization: preview only")]
    try:
        spec = wof.project_authorized_spec(draft, material.policy, material.authorization)
    except wof.WofAuthorityError as exc:
        return None, preview, [], _wof_findings(exc, nid)
    except wof.WofValidationError as exc:
        return None, None, _wof_findings(exc, nid), []
    return spec, preview, [], []


def _work_order_file_findings(node_id: str, path, text: str) -> list:
    if not isinstance(path, str) or not Path(path).is_absolute():
        return [_f("WORK_ORDER_PATH_INVALID", node_id, "work_order_path must be an absolute host path")]
    try:
        data = Path(path).read_bytes()
    except OSError:
        return [_f("WORK_ORDER_FILE_MISSING", node_id, "the host-materialized Work Order file is not readable")]
    if data != text.encode("utf-8"):
        return [_f("WORK_ORDER_FILE_MISMATCH", node_id, "Work Order file bytes differ from the authorized text")]
    return []


def _projection_material(p: DagProjection) -> dict:
    return {
        "schema": p.schema, "marker": p.marker, "proposal_id": p.proposal_id, "plan_fingerprint": p.plan_fingerprint,
        "route": p.route, "status": p.status, "reasons": [dataclasses.asdict(r) for r in p.reasons],
        "native_errors": [dataclasses.asdict(e) for e in p.native_errors],
        "previews": [[nid, pv.work_order_sha256, _sha256_text(pv.native_spec_fields_json)] for nid, pv in p.previews],
        "lineage": [list(item) for item in p.lineage],
        "blueprint_plan": p.blueprint_plan.fingerprint if p.blueprint_plan is not None else None,
        "single_spec": _sha256_text(_canonical(dataclasses.asdict(p.single_spec))) if p.single_spec is not None else None,
        "deferred": list(p.deferred_to_later_phases),
        "flags": [p.submitted, p.executed, p.execution_permit, p.capacity_admitted, p.durable_state_written],
    }


def projection_fingerprint(projection: DagProjection) -> str:
    return _sha256_text(_canonical(_projection_material(projection)))


def _projection(plan: Optional[DagPlan], route: str, status: str, reasons=(), **extra) -> DagProjection:
    draft = DagProjection(
        proposal_id=plan.proposal_id if plan else None, plan_fingerprint=plan.fingerprint if plan else None,
        route=route, status=status, reasons=_sorted_findings(reasons),
        native_errors=extra.pop("native_errors", ()), previews=extra.pop("previews", ()),
        lineage=extra.pop("lineage", ()), blueprint_plan=extra.pop("blueprint_plan", None), fingerprint="", **extra,
    )
    return dataclasses.replace(draft, fingerprint=projection_fingerprint(draft))


def project_dag(
    proposal, context, materials, *, expected_plan_fingerprint: str,
    self_worktree: Optional[Path] = None, registered_providers: Optional[list] = None,
) -> DagProjection:
    """Re-plans from scratch (an earlier plan is never trusted), refuses a
    plan whose fingerprint moved (PLAN_STALE), an invalid plan, a plan whose
    safety is not CLEAR and any material that does not match the proposal or
    the host binding. Nodes without a current host authorization yield
    PREVIEW_ONLY. A single node yields the native `DirectorWorkOrderSpec`;
    2..64 nodes are compiled with the native `compile_blueprint`. Nothing
    is submitted, executed, reserved or written."""
    plan = plan_dag(proposal, context)
    if plan.fingerprint != expected_plan_fingerprint:
        return _projection(plan, plan.route, PROJECTION_REFUSED, [_f(
            "PLAN_STALE", None, "proposal or host context changed since the plan was reviewed",
        )])
    if plan.plan_status != PLAN_VALID:
        return _projection(plan, plan.route, PROJECTION_REFUSED, [_f("PLAN_INVALID", None, "plan is not VALID")]
                           + list(plan.plan_errors))
    if plan.safety_status != SAFETY_CLEAR:
        code = "HOST_CONTEXT_MISSING" if plan.safety_status == SAFETY_NOT_EVALUATED else "SAFETY_BLOCKED"
        return _projection(plan, plan.route, PROJECTION_REFUSED, [_f(code, None, f"safety is {plan.safety_status}")]
                           + list(plan.safety_findings))

    bindings = {b.node_id: b for b in context.bindings}
    by_node: dict = {}
    refusals, auth = [], []
    if type(materials) is not tuple:
        refusals.append(_f("MATERIALS_INVALID", None, "materials must be a tuple of NodeMaterial"))
        materials = ()
    for material in materials:
        nid = getattr(material, "node_id", None)
        if type(material) is not NodeMaterial or not isinstance(nid, str) or nid not in bindings:
            refusals.append(_f("MATERIAL_UNKNOWN_NODE", None, "material for an unknown node or of the wrong type"))
        elif nid in by_node:
            refusals.append(_f("MATERIAL_DUPLICATE", nid, "node materialized more than once"))
        else:
            by_node[nid] = material
    specs, previews = {}, []
    for pnode in plan.nodes:
        if pnode.node_id not in by_node:
            refusals.append(_f("MATERIAL_MISSING", pnode.node_id, "the host did not materialize this node"))
            continue
        spec, preview, node_refusals, node_auth = _material_for(pnode, bindings[pnode.node_id], by_node[pnode.node_id])
        refusals += node_refusals
        auth += node_auth
        if preview is not None:
            previews.append((pnode.node_id, preview))
        if spec is not None:
            specs[pnode.node_id] = spec
    for transfer in context.transfers:
        if transfer.mechanism == TRANSFER_SAME_WORKTREE_CHECKPOINT and transfer.upstream in by_node:
            upstream_policy = by_node[transfer.upstream].policy
            if getattr(upstream_policy, "checkpoint_policy", None) != claude_runner.CHECKPOINT_POLICY_ON_SUCCESS:
                refusals.append(_f(
                    "TRANSFER_REQUIRES_CHECKPOINT", transfer.downstream,
                    f"{transfer.upstream} must checkpoint ON_SUCCESS for its code to be committed in the shared worktree",
                ))
    if refusals:
        return _projection(plan, plan.route, PROJECTION_REFUSED, refusals + auth)
    if auth:
        return _projection(plan, plan.route, PROJECTION_PREVIEW_ONLY, auth, previews=tuple(previews))

    lineage = tuple((nid, _canonical(specs[nid].metadata)) for nid in sorted(specs))
    if plan.route == ROUTE_SINGLE_WORK_ORDER:
        nid = plan.nodes[0].node_id
        try:
            blueprint_node_from_spec(nid, specs[nid], "", ())
        except ComposerError as exc:
            return _projection(plan, plan.route, PROJECTION_REFUSED, exc.findings)
        return _projection(plan, plan.route, PROJECTION_SINGLE_WORK_ORDER_SPEC, lineage=lineage, single_spec=specs[nid])

    blueprint_nodes, findings = [], []
    for pnode in plan.nodes:
        spec, material = specs[pnode.node_id], by_node[pnode.node_id]
        findings += _work_order_file_findings(pnode.node_id, material.work_order_path, spec.work_order_text)
        try:
            blueprint_nodes.append(
                blueprint_node_from_spec(pnode.node_id, spec, material.work_order_path, pnode.depends_on),
            )
        except ComposerError as exc:
            findings += exc.findings
    if findings:
        return _projection(plan, plan.route, PROJECTION_REFUSED, findings)
    blueprint = bp.DagBlueprint(pipeline_id=plan.proposal_id, nodes=tuple(blueprint_nodes))
    try:
        compilation = bp.compile_blueprint(
            blueprint, self_worktree=self_worktree, registered_providers=registered_providers,
        )
    except (bp.BlueprintError, pipeline.ManifestError) as exc:
        native = tuple(NativeError(code=e.get("code"), worker=e.get("worker"), message=e.get("message"))
                       for e in exc.errors)
        return _projection(plan, plan.route, PROJECTION_NATIVE_REFUSED, [
            _f("NATIVE_VALIDATION_REFUSED", None, "the native blueprint/manifest parser refused the projection"),
        ], native_errors=native)

    post = []
    if not bp.verify_plan(compilation.plan):
        post.append(_f("NATIVE_PLAN_UNVERIFIED", None, "native blueprint plan failed verification"))
    for pnode, native_node in zip(plan.nodes, compilation.plan.nodes):
        expected_pin = hashlib.sha256(specs[pnode.node_id].work_order_text.encode("utf-8")).hexdigest()
        if compilation.manifest.work_order_sha256.get(pnode.node_id) != expected_pin:
            post.append(_f("WORK_ORDER_PIN_MISMATCH", pnode.node_id, "native pin differs from the authorized text"))
        if native_node.id != pnode.node_id or native_node.depends_on != pnode.depends_on:
            post.append(_f("NATIVE_GRAPH_MISMATCH", pnode.node_id, "native node order/edges differ from the plan"))
        if native_node.dependency_policy != NATIVE_DEPENDENCY_POLICY:
            post.append(_f("DEPENDENCY_POLICY_RELAXED", pnode.node_id, "native dependency policy is not the default"))
    if post:
        return _projection(plan, plan.route, PROJECTION_REFUSED, post)
    return _projection(
        plan, plan.route, PROJECTION_COMPILED, lineage=lineage, blueprint_plan=compilation.plan,
        compilation=compilation,
    )
