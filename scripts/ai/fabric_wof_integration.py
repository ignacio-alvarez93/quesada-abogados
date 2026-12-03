"""FAB-WOF-05C: governed end-to-end composition of the nine WOF engines -
HOST-CALLABLE, DEFAULT-DISABLED, NOT WIRED INTO ANY CLI, NOT ACTIVATED.

Answers ONE question per call, always through the real engines: for an
explicitly authorized objective and a host-verified Git binding, what local
proposal does governed inference produce (`propose`), what would it render
to (`preview_single` / `plan_dag`), what must a host grant bind
(`grant_basis`) and - only against a separate, matching host grant and
immediately re-verified material - what does the native Director say
happened when the gateway delegates it exactly once (`dispatch`)? It is a
thin composition, never a scheduler, ledger, ownership engine, router,
recovery engine or second contract authority.

Reused public contracts (composed, never duplicated)
----------------------------------------------------
* Objective / draft / policy / authorization / projection:
  `fabric_wof_contract` (`validate_draft`, `draft_digest`, `policy_digest`,
  `preview_work_order`, `render_work_order`; `project_authorized_spec` runs
  inside the gateway).
* Context: `fabric_wof_context_host.open_git_source` / `assemble_git_context`
  / `result_intact` / `project_git_context_for_external` over a host
  `GitHostBinding`; only Git OBJECTS at the bound commit are read, never
  checkout content (`verify_execution_worktrees` only resolves worktree
  identity and HEAD). Selection, pins and secret checks stay in
  `fabric_wof_context`.
* Inference: `fabric_wof_gemini_transport.run_governed_inference` (explicit
  `InferenceAuthorization`, approved package/projection, FCP-10 budget,
  single-shot `GeminiApiTransport`) over the real WOF-03A engine. Only an
  offline exchange or an injected transport is ever used here; the live
  HTTPS gate stays closed in the transport module and nothing is registered
  in the Runner provider registry.
* DAG: `fabric_wof_dag_composer.plan_dag` / `project_dag`; dependencies,
  bindings, transfers and capacity are host-owned (the model has no DAG
  operation: PROPOSE_DAG is unsupported in WOF-03A).
* Admission / execution / usage: `fabric_wof_execution.WofExecutionGateway`
  (`evaluate`, `submit`, `reconcile`, `release`, `accept_usage`), which uses
  `fabric_wof_admission`'s atomic reservations and delegates to the native
  `FabricDirectorService`; usage receipts are `fabric_wof_usage`'s.

Authority (fail closed, refused BEFORE any unsafe side effect)
-------------------------------------------------------------
* Disabled unless `IntegrationConfig.enabled is True`; there is no default
  root. Disabled, `propose` exports nothing and `dispatch` / `release`
  change nothing; previews, planning, `grant_basis`, `reconcile` and
  `accept_usage` stay available (they write nothing).
* `AuthorizedObjective` is typed host data (HOST/HUMAN source only).
* A `Proposal` is an accepted LOCAL proposal: data with a digest, never a
  permit. Inference success never authorizes execution, materializes a file
  or submits anything; host-owned draft fields are the host's inference
  request, never model output (the engine refuses them as HOST_CONFLICT and
  nothing here fills a missing field).
* `CompositionGrant` is a separate host grant binding objective, baseline,
  every proposal digest (and through it the context result, package,
  projection, inference authorization, response and draft), the rendered
  Work Order material, the gateway submission digest and `ExecutionGrant`,
  the admission identity and fingerprint (resources/writes), the budget
  fingerprint and the permitted write scope, inside a bounded window. Each
  separately approved inference keeps its own proposal: a grant must name
  each one; nothing here pretends one approval covers another.
* The proposal digest also binds the draft's full validated provenance
  (source, timestamp, generator, generator model), which
  `wof.draft_digest` intentionally excludes; a submitted draft whose
  provenance differs from its proposal's is DRAFT_PROVENANCE_MISMATCH, so
  provenance cannot be swapped under an existing proposal or grant (and the
  self-approval guard reads provenance that is bound).
* `dispatch` re-verifies immediately before delegating: objective, current
  binding (= proposal binding, = objective baseline), proposal integrity,
  every draft/policy (and provenance) against its proposal, the grant
  against recomputed material, the participating admission root, a fresh
  Git re-assembly of every proposal's context (same result digest) and,
  last, the actual identity of every execution worktree through
  `host.verify_execution_worktrees` (non-bare worktree of the bound
  repository, same common Git dir, HEAD = bound commit; for a DAG every
  attested `HostWorktreeBinding` must name the node policy's worktree and
  the bound commit) - then calls `gateway.submit` exactly once. The gateway
  re-runs its own preflight (contracts, grant, budget, occupancy, sensitive
  data, admission) and decides.

Results
-------
`CompositionResult.stage` keeps the steps apart: REFUSED_BEFORE_SUBMISSION
(nothing reserved or submitted here), NOT_SUBMITTED (the gateway refused,
waited, failed closed or abandoned), NATIVE_SUBMITTED_NOT_TERMINAL,
NATIVE_TERMINAL and UNCERTAIN_RECONCILIATION_REQUIRED. The gateway result,
native pipeline id, worker ids, native status and summary are carried
unchanged; nothing is upgraded, promoted, merged or applied. Reconciliation
and release are the gateway's (quiescence attestation, terminal proof,
retention on uncertainty, never by time).

Rollback
--------
`rolled_back()` returns a disabled composition over the same gateway
configuration and Director: dispatch and release refuse, history,
correlation records and reservations are untouched, read-only
reconciliation and usage intake keep working. Disabling the gateway
configuration itself (`GatewayConfig.enabled=False`) also disables the
gateway's own reconciliation: that is the gateway's contract, not changed
here.

Explicit gaps and limits (typed, not worked around)
---------------------------------------------------
* No exactly-once or global ownership beyond the gateway's contract
  (`exactly_once_guaranteed` / `global_exclusion_claimed` are False). Lanes
  that do not use the shared admission root are only host-attested
  occupancy and are outside the atomic guarantee.
* The execution worktree check is a read-only OBSERVATION before
  `gateway.submit`, not an atomic lock held through native execution: a
  HEAD moved between the check and the Runner's own start is not caught
  here (remaining boundary for DAG04B / final certification). It checks
  HEAD only; branch, dirty-tree and ownership authority stay with the
  native guards, and no Runner code is changed.
* Work Order files for DAG nodes are host-materialized; this module never
  writes one.
* No router connection for the inference provider, no live transport, no
  durable usage export, no activation or promotion (WOF-06 and later).
"""

from __future__ import annotations

import dataclasses
import hashlib
import hmac
import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

try:
    from scripts.ai import fabric_resource_quota_budget as bg
    from scripts.ai import fabric_wof_admission as adm
    from scripts.ai import fabric_wof_context as ctx
    from scripts.ai import fabric_wof_context_host as host
    from scripts.ai import fabric_wof_contract as wof
    from scripts.ai import fabric_wof_dag_composer as dc
    from scripts.ai import fabric_wof_execution as ex
    from scripts.ai import fabric_wof_gemini as g
    from scripts.ai import fabric_wof_gemini_transport as tr
    from scripts.ai import fabric_wof_usage as usage
except ImportError:  # pragma: no cover - direct script execution
    _this_dir = Path(__file__).resolve().parent
    if str(_this_dir) not in sys.path:
        sys.path.insert(0, str(_this_dir))
    import fabric_resource_quota_budget as bg  # type: ignore[no-redef]
    import fabric_wof_admission as adm  # type: ignore[no-redef]
    import fabric_wof_context as ctx  # type: ignore[no-redef]
    import fabric_wof_context_host as host  # type: ignore[no-redef]
    import fabric_wof_contract as wof  # type: ignore[no-redef]
    import fabric_wof_dag_composer as dc  # type: ignore[no-redef]
    import fabric_wof_execution as ex  # type: ignore[no-redef]
    import fabric_wof_gemini as g  # type: ignore[no-redef]
    import fabric_wof_gemini_transport as tr  # type: ignore[no-redef]
    import fabric_wof_usage as usage  # type: ignore[no-redef]


INTEGRATION_MARKER = "WOF05C_COMPOSITION_HOST_OPT_IN_NOT_ACTIVATED_NOT_A_PERMIT"
OBJECTIVE_SCHEMA = "wof05c-authorized-objective-v1"
PROPOSAL_SCHEMA = "wof05c-local-proposal-v1"
GRANT_SCHEMA = "wof05c-composition-grant-v1"

OBJECTIVE_SOURCES = ex.GRANT_SOURCES
GRANT_SOURCES = ex.GRANT_SOURCES
MAX_GRANT_SECONDS = ex.MAX_GRANT_SECONDS

# Stages reported to the host (never collapsed into one another).
STAGE_PROPOSAL_ACCEPTED = "LOCAL_PROPOSAL_ACCEPTED"
STAGE_REFUSED = "REFUSED_BEFORE_SUBMISSION"
STAGE_NOT_SUBMITTED = "NOT_SUBMITTED"
STAGE_RUNNING = "NATIVE_SUBMITTED_NOT_TERMINAL"
STAGE_TERMINAL = "NATIVE_TERMINAL"
STAGE_UNCERTAIN = "UNCERTAIN_RECONCILIATION_REQUIRED"

# Reasons (engine codes are carried with a "context:", "export:",
# "inference:" or "gateway:" prefix; gateway results are kept unchanged).
CONFIG_NOT_TYPED = "CONFIG_NOT_TYPED"
INTEGRATION_DISABLED = "INTEGRATION_DISABLED"
GATEWAY_CONFIG_NOT_TYPED = "GATEWAY_CONFIG_NOT_TYPED"
PARTICIPATING_ROOTS_INVALID = "PARTICIPATING_ROOTS_INVALID"
ADMISSION_ROOT_NOT_PARTICIPATING = "ADMISSION_ROOT_NOT_PARTICIPATING"
OBJECTIVE_NOT_TYPED = "OBJECTIVE_NOT_TYPED"
OBJECTIVE_INVALID = "OBJECTIVE_INVALID"
OBJECTIVE_MISMATCH = "OBJECTIVE_MISMATCH"
BINDING_NOT_TYPED = "BINDING_NOT_TYPED"
BASELINE_STALE = "BASELINE_STALE"
PROJECT_MISMATCH = "PROJECT_MISMATCH"
CONTEXT_REQUEST_MISMATCH = "CONTEXT_REQUEST_MISMATCH"
CONTEXT_HOST_REFUSED = "CONTEXT_HOST_REFUSED"
CONTEXT_NOT_READY = "CONTEXT_NOT_READY"
CONTEXT_STALE = "CONTEXT_STALE"
CONTEXT_CHANGED = "CONTEXT_CHANGED"
EXPORT_NOT_AUTHORIZED = "EXPORT_NOT_AUTHORIZED"
EXPORT_MISMATCH = "EXPORT_MISMATCH"
INFERENCE_REQUEST_MISMATCH = "INFERENCE_REQUEST_MISMATCH"
INFERENCE_BLOCKED = "INFERENCE_BLOCKED"
INFERENCE_NO_VALID_DRAFT = "INFERENCE_NO_VALID_DRAFT"
DRAFT_HOST_FIELD_MISMATCH = "DRAFT_HOST_FIELD_MISMATCH"
DRAFT_CONTEXT_REF_NOT_EXPORTED = "DRAFT_CONTEXT_REF_NOT_EXPORTED"
PROPOSALS_INVALID = "PROPOSALS_INVALID"
PROPOSAL_NOT_INTACT = "PROPOSAL_NOT_INTACT"
PROPOSAL_DUPLICATE = "PROPOSAL_DUPLICATE"
PROPOSAL_UNUSED = "PROPOSAL_UNUSED"
DRAFT_NOT_FROM_PROPOSAL = "DRAFT_NOT_FROM_PROPOSAL"
DRAFT_PROVENANCE_MISMATCH = "DRAFT_PROVENANCE_MISMATCH"
POLICY_NOT_PROPOSED = "POLICY_NOT_PROPOSED"
WORKTREE_ATTESTATION_MISMATCH = "WORKTREE_ATTESTATION_MISMATCH"
WORKTREE_NOT_VERIFIED = "WORKTREE_NOT_VERIFIED"
SUBMISSION_NOT_TYPED = "SUBMISSION_NOT_TYPED"
REQUEST_NOT_TYPED = "REQUEST_NOT_TYPED"
BUDGET_NOT_TYPED = "BUDGET_NOT_TYPED"
GRANT_REQUIRED = "GRANT_REQUIRED"
GRANT_INVALID = "GRANT_INVALID"
GRANT_NOT_YET_VALID = "GRANT_NOT_YET_VALID"
GRANT_EXPIRED = "GRANT_EXPIRED"
GRANT_MODEL_AUTHORITY_REFUSED = "GRANT_MODEL_AUTHORITY_REFUSED"
GRANT_SELF_APPROVAL_REFUSED = "GRANT_SELF_APPROVAL_REFUSED"
GRANT_OBJECTIVE_MISMATCH = "GRANT_OBJECTIVE_MISMATCH"
GRANT_BASELINE_MISMATCH = "GRANT_BASELINE_MISMATCH"
GRANT_PROPOSAL_MISMATCH = "GRANT_PROPOSAL_MISMATCH"
GRANT_WORK_ORDER_MISMATCH = "GRANT_WORK_ORDER_MISMATCH"
GRANT_PLAN_MISMATCH = "GRANT_PLAN_MISMATCH"
GRANT_SUBMISSION_MISMATCH = "GRANT_SUBMISSION_MISMATCH"
GRANT_EXECUTION_GRANT_MISMATCH = "GRANT_EXECUTION_GRANT_MISMATCH"
GRANT_IDENTITY_MISMATCH = "GRANT_IDENTITY_MISMATCH"
GRANT_RESOURCES_MISMATCH = "GRANT_RESOURCES_MISMATCH"
GRANT_BUDGET_MISMATCH = "GRANT_BUDGET_MISMATCH"
GRANT_SCOPE_EXCEEDED = "GRANT_SCOPE_EXCEEDED"


# ---------------------------------------------------------------------------
# Host inputs
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class IntegrationConfig:
    """Host opt-in. `gateway` is the WOF-05B gateway configuration;
    `participating_roots` lists, explicitly, the admission roots of the pilot
    participants and must contain the gateway's own. Disabled unless
    `enabled is True`."""
    gateway: "ex.GatewayConfig"
    participating_roots: tuple
    enabled: bool = False


@dataclass(frozen=True)
class AuthorizedObjective:
    """A typed objective the host (or a human) already authorized."""
    objective_id: str
    objective: str
    project_id: str
    baseline_sha: str
    authorized_by: str
    source: str
    schema: str = OBJECTIVE_SCHEMA


@dataclass(frozen=True)
class CompositionGrant:
    """Separate host authorization of ONE dispatch. Data only: no signature
    is verified or invented here. `proposal_digests` and
    `work_order_sha256` are ((draft_id, sha256), ...) sorted by draft id."""
    grant_id: str
    objective_id: str
    objective_digest: str
    baseline_sha: str
    proposal_digests: tuple
    work_order_sha256: tuple
    plan_fingerprint: Optional[str]
    projection_fingerprint: Optional[str]
    submission_digest: str
    execution_grant_id: str
    campaign_id: str
    node_id: str
    attempt: int
    admission_fingerprint: str
    budget_fingerprint: str
    permitted_write_scope: tuple
    granted_by: str
    source: str
    granted_at_utc: str
    expires_at_utc: str
    schema: str = GRANT_SCHEMA


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------

class _CompositionGuarantees:
    """Read-only constants (properties, so no constructor can set them)."""

    @property
    def marker(self) -> str:
        return INTEGRATION_MARKER

    @property
    def authorizes_execution(self) -> bool:
        return False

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
    def promoted(self) -> bool:
        return False

    @property
    def live_transport_used(self) -> bool:
        return False


@dataclass(frozen=True)
class Proposal(_CompositionGuarantees):
    """An accepted LOCAL proposal: one VALID draft produced by one governed
    inference over one verified Git context export. Never a permit."""
    objective_id: str
    objective_digest: str
    baseline_sha: str
    binding: "host.GitHostBinding"
    context_request: "ctx.ContextRequest"
    context_result_digest: str
    package_digest: str
    projection_sha256: str
    exported_paths: tuple
    inference_request_id: str
    inference_authorization_id: str
    budget_request_fingerprint: str
    prompt_sha256: str
    response_sha256: str
    draft: "wof.WorkOrderDraft"
    draft_digest: str
    policy_digest: str
    usage_receipts: tuple
    usage_status: str
    billing_status: str
    proposal_digest: str = ""


@dataclass(frozen=True)
class ProposalOutcome(_CompositionGuarantees):
    stage: str
    reasons: tuple
    proposal: Optional[Proposal] = None
    context_status: Optional[str] = None
    http_requests: int = 0
    governed: object = dataclasses.field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class CompositionBasis(_CompositionGuarantees):
    """What a `CompositionGrant` must bind, recomputed from real material.
    Data for the host's decision; never itself an authorization."""
    objective_digest: Optional[str]
    baseline_sha: Optional[str]
    proposal_digests: tuple
    work_order_sha256: tuple
    plan_fingerprint: Optional[str]
    projection_fingerprint: Optional[str]
    submission_digest: Optional[str]
    admission_fingerprint: Optional[str]
    budget_fingerprint: Optional[str]
    write_scope: tuple
    reasons: tuple = ()
    gateway_basis: object = dataclasses.field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class CompositionResult(_CompositionGuarantees):
    operation: str
    stage: str
    reasons: tuple = ()
    gateway_outcome: Optional[str] = None
    submission_state: Optional[str] = None
    route: Optional[str] = None
    pipeline_id: Optional[str] = None
    worker_ids: tuple = ()
    native_status: Optional[str] = None
    native_terminal: bool = False
    reservation_retained: bool = False
    proposal_digests: tuple = ()
    gateway: object = dataclasses.field(default=None, compare=False, repr=False)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _canonical(payload) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sorted(reasons) -> tuple:
    return tuple(sorted(set(reasons)))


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


def _label(value) -> bool:
    return isinstance(value, str) and wof._LABEL_RE.fullmatch(value) is not None


def _digest_eq(a, b) -> bool:
    return isinstance(a, str) and isinstance(b, str) and hmac.compare_digest(a, b)


def objective_findings(objective) -> tuple:
    if type(objective) is not AuthorizedObjective:
        return (OBJECTIVE_NOT_TYPED,)
    ok = (
        objective.schema == OBJECTIVE_SCHEMA
        and isinstance(objective.objective_id, str) and wof._ID_RE.fullmatch(objective.objective_id) is not None
        and isinstance(objective.project_id, str) and wof._ID_RE.fullmatch(objective.project_id) is not None
        and isinstance(objective.baseline_sha, str) and wof._BASELINE_RE.fullmatch(objective.baseline_sha) is not None
        and not wof._text_findings(objective.objective, "objective", wof.MAX_OBJECTIVE_CHARS, multiline=True)
        and _label(objective.authorized_by) and objective.source in OBJECTIVE_SOURCES
    )
    return () if ok else (OBJECTIVE_INVALID,)


def objective_digest(objective: AuthorizedObjective) -> str:
    return _sha256(_canonical(dataclasses.asdict(objective)))


def _binding_material(binding) -> dict:
    return dataclasses.asdict(binding)


def _provenance_material(provenance) -> Optional[dict]:
    """The full WOF-01A-valid provenance (source, timestamp, generator,
    generator model). `wof.draft_digest` deliberately excludes it, so it is
    bound here separately; raises ValueError when WOF-01A refuses it."""
    if wof._provenance_findings(provenance):
        raise ValueError("provenance")
    return None if provenance is None else dataclasses.asdict(provenance)


def _proposal_material(p: Proposal) -> dict:
    return {
        "schema": PROPOSAL_SCHEMA, "objective_id": p.objective_id, "objective_digest": p.objective_digest,
        "baseline_sha": p.baseline_sha, "binding": _binding_material(p.binding),
        "context_request_digest": ctx.request_digest(p.context_request),
        "context_result_digest": p.context_result_digest, "package_digest": p.package_digest,
        "projection_sha256": p.projection_sha256, "exported_paths": list(p.exported_paths),
        "inference_request_id": p.inference_request_id, "inference_authorization_id": p.inference_authorization_id,
        "budget_request_fingerprint": p.budget_request_fingerprint, "prompt_sha256": p.prompt_sha256,
        "response_sha256": p.response_sha256, "draft_digest": wof.draft_digest(p.draft),
        "draft_provenance": _provenance_material(p.draft.provenance),
        "recorded_draft_digest": p.draft_digest, "policy_digest": p.policy_digest,
        "usage_receipts": [usage.receipt_fingerprint(r) for r in p.usage_receipts],
        "usage_status": p.usage_status, "billing_status": p.billing_status,
    }


def proposal_digest(p: Proposal) -> str:
    return _sha256(_canonical(_proposal_material(p)))


def proposal_intact(p) -> bool:
    """True only for an untampered `Proposal` whose recorded draft digest is
    the draft's own and whose digest matches its content."""
    if type(p) is not Proposal or type(p.binding) is not host.GitHostBinding or type(p.draft) is not wof.WorkOrderDraft:
        return False
    try:
        if not _digest_eq(p.draft_digest, wof.draft_digest(p.draft)):
            return False
        return _digest_eq(p.proposal_digest, proposal_digest(p))
    except (wof.WofError, TypeError, ValueError, AttributeError):
        return False


def _submission_nodes(submission) -> Optional[list]:
    """[(draft, policy)] of a single or DAG submission, or None."""
    if type(submission) is ex.SingleSubmission:
        return [(submission.draft, submission.policy)]
    if type(submission) is ex.DagSubmission and type(submission.materials) is tuple:
        if any(type(m) is not dc.NodeMaterial for m in submission.materials):
            return None
        return [(m.draft, m.policy) for m in submission.materials]
    return None


def _covered(path: str, permitted) -> bool:
    return any(path == p or path.startswith(p.rstrip("/") + "/") for p in permitted if isinstance(p, str) and p)


def _stage_for(result) -> str:
    if result.outcome == ex.RECONCILIATION_REQUIRED or result.submission_state == ex.SUBMISSION_UNCERTAIN:
        return STAGE_UNCERTAIN
    if result.submission_state == ex.SUBMISSION_TERMINAL_PROVEN:
        return STAGE_TERMINAL
    if result.submission_state == ex.SUBMISSION_SENT_KNOWN:
        return STAGE_RUNNING
    return STAGE_NOT_SUBMITTED


# ---------------------------------------------------------------------------
# Composition
# ---------------------------------------------------------------------------

class WofIntegration:
    """Host-side composition over ONE `WofExecutionGateway` and ONE native
    `FabricDirectorService`. Builds nothing durable of its own."""

    def __init__(self, config: IntegrationConfig, director_service, *,
                 clock: Optional[Callable[[], datetime]] = None):
        self.config = config
        self.director = director_service
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        gateway_config = config.gateway if type(config) is IntegrationConfig else None
        self.gateway = ex.WofExecutionGateway(gateway_config, director_service, clock=clock)

    def rolled_back(self) -> "WofIntegration":
        """The same composition, disabled. Nothing is deleted or released."""
        if type(self.config) is not IntegrationConfig:
            return self
        return WofIntegration(dataclasses.replace(self.config, enabled=False), self.director, clock=self._clock)

    # -- configuration ------------------------------------------------------

    def _setup(self, *, dispatching: bool) -> list:
        cfg = self.config
        if type(cfg) is not IntegrationConfig:
            return [CONFIG_NOT_TYPED]
        reasons = []
        if dispatching and cfg.enabled is not True:
            reasons.append(INTEGRATION_DISABLED)
        if type(cfg.gateway) is not ex.GatewayConfig:
            return reasons + [GATEWAY_CONFIG_NOT_TYPED]
        roots = cfg.participating_roots
        if type(roots) is not tuple or not roots or any(type(r) is not str or not os.path.isabs(r) for r in roots):
            reasons.append(PARTICIPATING_ROOTS_INVALID)
        elif os.path.normcase(str(cfg.gateway.admission_root)) not in {os.path.normcase(r) for r in roots}:
            reasons.append(ADMISSION_ROOT_NOT_PARTICIPATING)
        return reasons

    # -- context + inference -> local proposal ------------------------------

    def propose(self, objective, binding, context_request, inference_request, inference_policy, *,
                authorization=None, projection_policy=None, budget=None, transport=None,
                normative_sources=None, git_transport=None, inference_clock=None) -> ProposalOutcome:
        """Verified Git context -> explicit export -> ONE governed inference
        -> a VALID draft kept as a local proposal. No transport call, and no
        export, on any refusal; never an execution authorization."""
        reasons = self._setup(dispatching=True)
        reasons += list(objective_findings(objective))
        if type(binding) is not host.GitHostBinding:
            reasons.append(BINDING_NOT_TYPED)
        if reasons:
            return ProposalOutcome(STAGE_REFUSED, _sorted(reasons))
        if binding.commit != objective.baseline_sha:
            reasons.append(BASELINE_STALE)
        if binding.project_id != objective.project_id:
            reasons.append(PROJECT_MISMATCH)
        if (type(context_request) is not ctx.ContextRequest or context_request.objective_id != objective.objective_id
                or context_request.project_id != objective.project_id
                or context_request.baseline_sha != objective.baseline_sha):
            reasons.append(CONTEXT_REQUEST_MISMATCH)
        if (type(inference_request) is not g.InferenceRequest or inference_request.objective_id != objective.objective_id
                or inference_request.objective != objective.objective
                or inference_request.baseline_sha != objective.baseline_sha
                or inference_request.operation != g.OP_GENERATE_WO_DRAFT):
            reasons.append(INFERENCE_REQUEST_MISMATCH)
        if reasons:
            return ProposalOutcome(STAGE_REFUSED, _sorted(reasons))

        try:
            source = host.open_git_source(binding, normative_sources=normative_sources, transport=git_transport)
        except host.GitContextHostError as exc:
            return ProposalOutcome(STAGE_REFUSED, _sorted([CONTEXT_HOST_REFUSED]
                                                          + [f"context:{f.code}" for f in exc.findings]))
        result = host.assemble_git_context(context_request, source)
        if not host.result_intact(result) or not result.ready or result.git_origin_verified is not True:
            return ProposalOutcome(STAGE_REFUSED, _sorted([CONTEXT_NOT_READY] + [f"context:{r}" for r in result.reasons]
                                                          + [f"context:{f.code}" for f in result.findings]),
                                   context_status=result.status)
        try:
            projection = host.project_git_context_for_external(result, projection_policy)
        except wof.WofError as exc:
            return ProposalOutcome(STAGE_REFUSED, _sorted([EXPORT_NOT_AUTHORIZED]
                                                          + [f"export:{f.code}" for f in exc.findings]),
                                   context_status=result.status)

        governed = tr.run_governed_inference(
            inference_request, inference_policy, authorization=authorization, package=result.package,
            projection_policy=projection_policy, budget=budget, transport=transport, clock=inference_clock,
        )
        common = dict(context_status=result.status, http_requests=governed.http_requests, governed=governed)
        if governed.status == tr.STATUS_BLOCKED:
            codes = [f"inference:{f.code}" for f in governed.findings]
            if governed.inference is not None:
                codes += [f"inference:{f.code}" for f in governed.inference.findings]
            return ProposalOutcome(STAGE_REFUSED, _sorted([INFERENCE_BLOCKED] + codes), **common)
        outcome = governed.inference
        if outcome is None or outcome.draft is None or outcome.draft_status != g.DRAFT_VALID:
            status = outcome.draft_status if outcome is not None else g.DRAFT_NOT_EVALUATED
            output = outcome.output_status if outcome is not None else g.OUTPUT_NOT_AVAILABLE
            return ProposalOutcome(STAGE_REFUSED, _sorted([INFERENCE_NO_VALID_DRAFT, f"inference:{output}",
                                                           f"inference:{status}"]), **common)
        if not _digest_eq(governed.projection_sha256, projection.text_sha256) or not _digest_eq(
                governed.package_digest, result.package.package_digest):
            return ProposalOutcome(STAGE_REFUSED, (EXPORT_MISMATCH,), **common)

        draft = outcome.draft
        reasons = []
        if (draft.objective_id, draft.baseline_sha, draft.draft_id, draft.version) != (
                objective.objective_id, objective.baseline_sha, inference_request.draft_id, 1):
            reasons.append(DRAFT_HOST_FIELD_MISMATCH)
        exported = tuple(sorted(path for _, path, _ in projection.included))
        if not set(draft.context_refs) <= set(exported):
            reasons.append(DRAFT_CONTEXT_REF_NOT_EXPORTED)
        validation = wof.validate_draft(draft, inference_request.host_policy)
        if validation.status != wof.STATUS_VALID:
            reasons.append(INFERENCE_NO_VALID_DRAFT)
        if reasons:
            return ProposalOutcome(STAGE_REFUSED, _sorted(reasons), **common)

        proposal = Proposal(
            objective_id=objective.objective_id, objective_digest=objective_digest(objective),
            baseline_sha=objective.baseline_sha, binding=binding, context_request=context_request,
            context_result_digest=result.result_digest, package_digest=result.package.package_digest,
            projection_sha256=projection.text_sha256, exported_paths=exported,
            inference_request_id=inference_request.request_id,
            inference_authorization_id=governed.authorization_id, budget_request_fingerprint=governed.budget_request_fingerprint,
            prompt_sha256=outcome.prompt_sha256, response_sha256=outcome.response_sha256, draft=draft,
            draft_digest=validation.draft_digest, policy_digest=validation.policy_digest,
            usage_receipts=tuple(outcome.usage_receipts), usage_status=governed.usage_status,
            billing_status=governed.billing_status,
        )
        proposal = dataclasses.replace(proposal, proposal_digest=proposal_digest(proposal))
        return ProposalOutcome(STAGE_PROPOSAL_ACCEPTED, (), proposal=proposal, **common)

    # -- previews (read-only, available while disabled) ---------------------

    @staticmethod
    def preview_single(proposal, policy) -> "wof.WorkOrderPreview":
        """The real WOF-01A preview of a proposal's draft. Never a permit."""
        if not proposal_intact(proposal):
            raise wof.WofValidationError([wof.WofFinding(PROPOSAL_NOT_INTACT, "proposal", "proposal does not verify")])
        return wof.preview_work_order(proposal.draft, policy)

    @staticmethod
    def plan_dag(dag_proposal, planning_context) -> "dc.DagPlan":
        """The real composer plan; dependencies are the host's."""
        return dc.plan_dag(dag_proposal, planning_context)

    # -- what a grant must bind ---------------------------------------------

    def _bound(self, objective, proposals, request) -> tuple:
        """(material dict, reasons) recomputed from real inputs."""
        reasons = list(objective_findings(objective))
        if reasons:
            return None, reasons
        if type(proposals) is not tuple or not proposals:
            return None, [PROPOSALS_INVALID]
        if type(request) is not ex.ExecutionRequest or type(request.admission) is not adm.AdmissionRequest:
            return None, reasons + [REQUEST_NOT_TYPED]
        nodes = _submission_nodes(request.submission)
        if nodes is None:
            return None, reasons + [SUBMISSION_NOT_TYPED]
        if type(request.budget) is not bg.BudgetRequest:
            return None, reasons + [BUDGET_NOT_TYPED]
        by_draft = {}
        for p in proposals:
            if not proposal_intact(p):
                reasons.append(PROPOSAL_NOT_INTACT)
                continue
            if p.draft.draft_id in by_draft:
                reasons.append(PROPOSAL_DUPLICATE)
            by_draft[p.draft.draft_id] = p
            if p.objective_id != objective.objective_id or not _digest_eq(
                    p.objective_digest, objective_digest(objective)):
                reasons.append(OBJECTIVE_MISMATCH)
            if p.baseline_sha != objective.baseline_sha:
                reasons.append(BASELINE_STALE)
        if reasons:
            return None, reasons
        work_orders, scope, used = [], set(), set()
        for draft, policy in nodes:
            p = by_draft.get(getattr(draft, "draft_id", None))
            if p is None or type(draft) is not wof.WorkOrderDraft or not _digest_eq(
                    wof.validate_draft(draft).draft_digest, p.draft_digest):
                reasons.append(DRAFT_NOT_FROM_PROPOSAL)
                continue
            try:
                same_provenance = _provenance_material(draft.provenance) == _provenance_material(p.draft.provenance)
            except ValueError:
                same_provenance = False
            if not same_provenance:
                reasons.append(DRAFT_PROVENANCE_MISMATCH)
                continue
            used.add(draft.draft_id)
            validation = wof.validate_draft(draft, policy)
            if validation.status != wof.STATUS_VALID or not _digest_eq(validation.policy_digest, p.policy_digest):
                reasons.append(POLICY_NOT_PROPOSED)
                continue
            work_orders.append((draft.draft_id, _sha256(wof.render_work_order(draft, policy))))
            scope.update(draft.write_scope)
        if set(by_draft) - used:
            reasons.append(PROPOSAL_UNUSED)
        if reasons:
            return None, reasons
        dag = type(request.submission) is ex.DagSubmission
        material = {
            "objective_digest": objective_digest(objective), "baseline_sha": objective.baseline_sha,
            "proposal_digests": tuple(sorted((d, p.proposal_digest) for d, p in by_draft.items())),
            "work_order_sha256": tuple(sorted(work_orders)),
            "plan_fingerprint": request.submission.plan_fingerprint if dag else None,
            "projection_fingerprint": request.submission.projection_fingerprint if dag else None,
            "admission_fingerprint": ex.admission_fingerprint(request.admission),
            "budget_fingerprint": bg.evaluate_budget(request.budget).request_fingerprint,
            "write_scope": tuple(sorted(scope)),
        }
        return material, []

    def grant_basis(self, objective, proposals, request) -> CompositionBasis:
        """Read-only: what a `CompositionGrant` must bind, including the
        gateway's own basis for the `ExecutionGrant`. Never a permit."""
        empty = dict(objective_digest=None, baseline_sha=None, proposal_digests=(), work_order_sha256=(),
                     plan_fingerprint=None, projection_fingerprint=None, submission_digest=None,
                     admission_fingerprint=None, budget_fingerprint=None, write_scope=())
        reasons = self._setup(dispatching=False)
        if reasons:
            return CompositionBasis(**empty, reasons=_sorted(reasons))
        material, reasons = self._bound(objective, proposals, request)
        if material is None:
            return CompositionBasis(**empty, reasons=_sorted(reasons))
        basis = self.gateway.evaluate(request.submission, request.admission, request.budget)
        return CompositionBasis(**material, submission_digest=basis.submission_digest,
                                reasons=_sorted(f"gateway:{r}" for r in basis.reasons), gateway_basis=basis)

    # -- dispatch -------------------------------------------------------------

    def _grant_reasons(self, grant, material: dict, submission_digest, request, proposals) -> list:
        if grant is None:
            return [GRANT_REQUIRED]
        if type(grant) is not CompositionGrant:
            return [GRANT_INVALID]
        reasons = []
        if grant.schema != GRANT_SCHEMA or not ex._safe_id(grant.grant_id) or not _label(grant.granted_by):
            reasons.append(GRANT_INVALID)
        if grant.source not in GRANT_SOURCES:
            reasons.append(GRANT_MODEL_AUTHORITY_REFUSED)
        generators = set()
        for p in proposals:
            prov = p.draft.provenance
            generators |= {v for v in (getattr(prov, "generator", None), getattr(prov, "generator_model", None)) if v}
        if grant.granted_by in generators:
            reasons.append(GRANT_SELF_APPROVAL_REFUSED)
        now = self._clock()
        granted, expires = _parse_utc(grant.granted_at_utc), _parse_utc(grant.expires_at_utc)
        if granted is None or expires is None or expires <= granted \
                or expires - granted > timedelta(seconds=MAX_GRANT_SECONDS):
            reasons.append(GRANT_INVALID)
        elif now < granted:
            reasons.append(GRANT_NOT_YET_VALID)
        elif now >= expires:
            reasons.append(GRANT_EXPIRED)
        checks = (
            (GRANT_OBJECTIVE_MISMATCH, grant.objective_digest, material["objective_digest"]),
            (GRANT_BASELINE_MISMATCH, grant.baseline_sha, material["baseline_sha"]),
            (GRANT_PROPOSAL_MISMATCH, grant.proposal_digests, material["proposal_digests"]),
            (GRANT_WORK_ORDER_MISMATCH, grant.work_order_sha256, material["work_order_sha256"]),
            (GRANT_PLAN_MISMATCH, (grant.plan_fingerprint, grant.projection_fingerprint),
             (material["plan_fingerprint"], material["projection_fingerprint"])),
            (GRANT_RESOURCES_MISMATCH, grant.admission_fingerprint, material["admission_fingerprint"]),
            (GRANT_BUDGET_MISMATCH, grant.budget_fingerprint, material["budget_fingerprint"]),
        )
        reasons += [code for code, granted_value, actual in checks if granted_value != actual]
        if grant.objective_id != material.get("objective_id", grant.objective_id):
            reasons.append(GRANT_OBJECTIVE_MISMATCH)
        if submission_digest is None or grant.submission_digest != submission_digest:
            reasons.append(GRANT_SUBMISSION_MISMATCH)
        exec_grant = request.grant
        if type(exec_grant) is not ex.ExecutionGrant or grant.execution_grant_id != exec_grant.grant_id \
                or grant.submission_digest != exec_grant.submission_digest:
            reasons.append(GRANT_EXECUTION_GRANT_MISMATCH)
        ident = request.admission.identity
        if type(ident) is not adm.ReservationIdentity or (grant.campaign_id, grant.node_id, grant.attempt) != (
                ident.campaign_id, ident.node_id, ident.attempt):
            reasons.append(GRANT_IDENTITY_MISMATCH)
        permitted = grant.permitted_write_scope
        if type(permitted) is not tuple or not all(_covered(path, permitted) for path in material["write_scope"]):
            reasons.append(GRANT_SCOPE_EXCEEDED)
        return reasons

    def _context_reasons(self, current_binding, proposals, normative_sources, git_transport) -> list:
        """Fresh Git re-assembly of every proposal's context at the current,
        host-verified binding; any difference is stale or changed context."""
        if type(current_binding) is not host.GitHostBinding:
            return [BINDING_NOT_TYPED]
        current = _binding_material(current_binding)
        if any(_binding_material(p.binding) != current for p in proposals):
            return [CONTEXT_STALE]
        try:
            source = host.open_git_source(current_binding, normative_sources=normative_sources,
                                          transport=git_transport)
        except host.GitContextHostError as exc:
            return [CONTEXT_CHANGED] + [f"context:{f.code}" for f in exc.findings]
        reasons = []
        for p in proposals:
            result = host.assemble_git_context(p.context_request, source)
            if (not host.result_intact(result) or not result.ready or result.git_origin_verified is not True
                    or not _digest_eq(result.result_digest, p.context_result_digest)
                    or not _digest_eq(result.package.package_digest, p.package_digest)):
                reasons.append(CONTEXT_CHANGED)
        return reasons

    @staticmethod
    def _worktree_reasons(current_binding, submission, git_transport) -> list:
        """Read-only observation of every execution policy's worktree: it
        must be a non-bare worktree of the bound repository whose actual
        HEAD is the bound commit (= objective baseline, = every attested DAG
        head). A point-in-time check, not a lock through native execution."""
        reasons = []
        if type(submission) is ex.SingleSubmission:
            worktrees = (submission.policy.worktree,)
        else:
            context = submission.context
            bindings = context.bindings if type(context) is dc.HostPlanningContext else None
            if type(bindings) is not tuple:
                return [WORKTREE_ATTESTATION_MISMATCH]
            attested = {b.node_id: b for b in bindings if type(b) is dc.HostWorktreeBinding}
            worktrees = []
            for m in submission.materials:
                b = attested.get(m.node_id)
                if (b is None or type(b.worktree) is not str or type(m.policy.worktree) is not str
                        or os.path.normcase(b.worktree) != os.path.normcase(m.policy.worktree)
                        or b.head_sha != current_binding.commit or b.project_id != current_binding.project_id):
                    reasons.append(WORKTREE_ATTESTATION_MISMATCH)
                worktrees.append(m.policy.worktree)
            worktrees = tuple(dict.fromkeys(worktrees))
        if reasons:
            return reasons
        findings = host.verify_execution_worktrees(current_binding, worktrees, transport=git_transport)
        if findings:
            return [WORKTREE_NOT_VERIFIED] + [f"worktree:{f.code}" for f in findings]
        return []

    def dispatch(self, objective, current_binding, proposals, grant, request, owner_token, *,
                 normative_sources=None, git_transport=None) -> CompositionResult:
        """Re-verifies identity and every bound input, then delegates ONCE to
        `WofExecutionGateway.submit`. Any refusal happens before any
        reservation, claim or native submission made through this call."""
        op = "DISPATCH"
        reasons = self._setup(dispatching=True)
        if reasons:
            return CompositionResult(op, STAGE_REFUSED, _sorted(reasons))
        material, reasons = self._bound(objective, proposals, request)
        if material is None:
            return CompositionResult(op, STAGE_REFUSED, _sorted(reasons))
        digests = material["proposal_digests"]
        if type(current_binding) is not host.GitHostBinding:
            return CompositionResult(op, STAGE_REFUSED, (BINDING_NOT_TYPED,), proposal_digests=digests)
        if current_binding.commit != objective.baseline_sha:
            reasons.append(BASELINE_STALE)
        if current_binding.project_id != objective.project_id:
            reasons.append(PROJECT_MISMATCH)
        material["objective_id"] = objective.objective_id
        basis = self.gateway.evaluate(request.submission, request.admission, request.budget)
        reasons += self._grant_reasons(grant, material, basis.submission_digest, request, proposals)
        if reasons:
            return CompositionResult(op, STAGE_REFUSED, _sorted(reasons), proposal_digests=digests)
        # Immediately before delegation: the context must still be exactly
        # what the proposals were built from.
        reasons = self._context_reasons(current_binding, proposals, normative_sources, git_transport)
        if reasons:
            return CompositionResult(op, STAGE_REFUSED, _sorted(reasons), proposal_digests=digests)
        # ... and every execution worktree must actually be checked out at
        # the bound commit (observed now; native guards still apply).
        reasons = self._worktree_reasons(current_binding, request.submission, git_transport)
        if reasons:
            return CompositionResult(op, STAGE_REFUSED, _sorted(reasons), proposal_digests=digests)
        result = self.gateway.submit(request, owner_token)
        return self._wrap(op, result, digests)

    @staticmethod
    def _wrap(op: str, result, digests=()) -> CompositionResult:
        native = result.native
        return CompositionResult(
            op, _stage_for(result), tuple(f"gateway:{r}" for r in result.reasons), gateway_outcome=result.outcome,
            submission_state=result.submission_state, route=result.route, pipeline_id=result.pipeline_id,
            worker_ids=result.worker_ids, native_status=native.pipeline_status if native is not None else None,
            native_terminal=bool(native is not None and native.terminal),
            reservation_retained=result.reservation_retained, proposal_digests=digests, gateway=result,
        )

    # -- after dispatch (delegated) -----------------------------------------

    def reconcile(self, identity) -> CompositionResult:
        """Read-only, also while disabled: the gateway correlates its record
        with native state; nothing is submitted, run, released or written."""
        reasons = self._setup(dispatching=False)
        if reasons:
            return CompositionResult("RECONCILE", STAGE_REFUSED, _sorted(reasons))
        return self._wrap("RECONCILE", self.gateway.reconcile(identity))

    def release(self, identity, owner_token, attestation=None) -> CompositionResult:
        """Delegated to the gateway (terminal proof + quiescence). Refused
        while disabled so a rollback never drops a reservation."""
        reasons = self._setup(dispatching=True)
        if reasons:
            return CompositionResult("RELEASE", STAGE_REFUSED, _sorted(reasons))
        return self._wrap("RELEASE", self.gateway.release(identity, owner_token, attestation))

    def accept_usage(self, identity, worker_id: str, receipt, *,
                     token_source: str = usage.TOKEN_SOURCE_PROVIDER_AGGREGATE) -> "ex.UsageIntake":
        """Gateway usage intake (writes nothing; unknown is never zero)."""
        reasons = self._setup(dispatching=False)
        if reasons:
            return ex.UsageIntake(ex.REFUSED, _sorted(reasons))
        return self.gateway.accept_usage(identity, worker_id, receipt, token_source=token_source)
