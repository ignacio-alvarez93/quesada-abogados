"""FAB-WOF-05B: governed execution gateway with atomic admission.

Every repository is an ephemeral `git init` (+ `git worktree add` for DAGs)
under a temporary directory; admission, correlation, Director and Runner
roots live there too. The Director is the REAL `FabricDirectorService`
running the REAL `PipelineRunner`; only its documented executor seam is
injected (a synthetic `WorkOrderResult`, no provider). Contracts, composer,
admission and budget are the real modules. Tripwires fail the test if a
provider/acceptance process or a network connection is ever attempted.
Cross-process tests start independent interpreters that meet at a file
barrier. Nothing is skipped.
"""

import ast
import dataclasses
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from scripts.ai import claude_runner as runner
from scripts.ai import fabric_director as fd
from scripts.ai import fabric_scheduler_conflicts as cf
from scripts.ai import fabric_wof_admission as adm
from scripts.ai import fabric_wof_context as ctx
from scripts.ai import fabric_wof_contract as wof
from scripts.ai import fabric_wof_dag_composer as dc
from scripts.ai import fabric_wof_execution as ex
from scripts.ai import fabric_wof_usage as usage
from scripts.ai import runner_providers as rprov
from scripts.tests import test_fabric_resource_quota_budget as budget_fixture
from scripts.tests.test_runner_pipeline import KNOWN, FakeProvider, _git, _make_repo

REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = Path(ex.__file__)
RS = runner.RunState
WRITE = rprov.MODE_WRITE
READ_ONLY = rprov.MODE_READ_ONLY
CAMPAIGN = "campaign-dag03"
OBJECTIVE = "obj-wof-05b"
ACCEPTANCE = ("python -m pytest -q",)
GENERATOR = "inference-provider-a"
TOKEN = "ab" * 32
OTHER_TOKEN = "cd" * 32
BARRIER_TIMEOUT_SECONDS = 60
CHILD_TIMEOUT_SECONDS = 180


class _Crash(BaseException):
    """Stands in for process death: not an Exception, so nothing handles it."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _resolver(pid):
    if pid not in KNOWN:
        raise rprov.UnknownProviderError(pid, KNOWN)
    return FakeProvider(pid)


def _success(request) -> runner.WorkOrderResult:
    return runner.WorkOrderResult(state=RS.SUCCESS, exit_code=0, run_id=f"run-{uuid.uuid4().hex[:6]}",
                                  evidence_dir=None, work_status="SUCCESS")


def _failure(request) -> runner.WorkOrderResult:
    return runner.WorkOrderResult(state=RS.WORK_FAILED, exit_code=runner.EXIT_CODES.get(RS.WORK_FAILED, 1),
                                  run_id=f"run-{uuid.uuid4().hex[:6]}", evidence_dir=None, work_status="FAILED")


def tripwires():
    """Patchers that fail on any provider/acceptance process or network use."""
    boom = AssertionError("a provider, acceptance process or network connection was attempted")
    return [
        mock.patch.object(rprov, "run_process", side_effect=boom),
        mock.patch.object(runner, "execute_work_order", side_effect=boom),
        mock.patch("socket.create_connection", side_effect=boom),
    ]


class World:
    """Host fixture over one temporary base directory. `create=False`
    re-attaches to an existing base (used by child processes)."""

    def __init__(self, base: Path, *, create: bool, dag: bool = False):
        self.base = base
        self.dag = dag
        self.stable, self.target, self.other = base / "stable", base / "target", base / "other"
        self.repo, self.wt_a, self.wt_b = base / "repo", base / "wt-a", base / "wt-b"
        self.adm_root, self.gw_root = base / "adm", base / "gw"
        self.state_root, self.director_root, self.lease_root = base / "state", base / "director", base / "leases"
        self.wo_dir, self.exec_log = base / "wo", base / "exec-log"
        if create:
            for name in ("stable", "target", "other"):
                _make_repo(base, name)
            if dag:
                _make_repo(base, "repo")
                for name, path in (("a", self.wt_a), ("b", self.wt_b)):
                    _git(self.repo, "worktree", "add", "-q", "-b", f"wof05b-{name}", str(path))
                self.wo_dir.mkdir()
            for path in (self.adm_root, self.gw_root, self.exec_log):
                path.mkdir()
        self.baseline = _git(self.repo if dag else self.target, "rev-parse", "HEAD").stdout.strip()
        projects = (adm.ProjectRoot("wt-a", str(self.wt_a), cf.LINK_NONE),
                    adm.ProjectRoot("wt-b", str(self.wt_b), cf.LINK_NONE)) if dag else (
                        adm.ProjectRoot("target", str(self.target), cf.LINK_NONE),)
        self.inventory = adm.AdmissionInventory(
            resources=(adm.ResourceCapacity("cpu", 4),), providers=(adm.ProviderQuota("fake", 2),), projects=projects,
        )
        if create:
            assert adm.initialize_state(self.adm_root, self.inventory).outcome == adm.INITIALIZED
            assert ex.initialize_gateway_root(self.gw_root) == (ex.INITIALIZED, ())
        self.calls = []
        self.results = {}

    # -- native services ----------------------------------------------------

    def executor(self, request):
        self.calls.append(request.worker_id)
        (self.exec_log / f"call-{os.getpid()}-{uuid.uuid4().hex}").write_text(str(request.worker_id), encoding="utf-8")
        return self.results.get(request.worker_id, _success)(request)

    def director(self) -> fd.FabricDirectorService:
        return fd.FabricDirectorService(
            state_root=self.state_root, director_root=self.director_root, factory_root=self.base / "factory",
            self_worktree=self.stable, registered_providers=KNOWN, provider_resolver=_resolver,
            executor=self.executor,
            pipeline_runner_options={"poll_seconds": 0.01, "heartbeat_interval_seconds": None,
                                     "lease_root": self.lease_root},
        )

    def gateway(self, director=None, *, enabled=True, clock=None, inventory=None, gateway_root=None):
        config = ex.GatewayConfig(
            admission_root=str(self.adm_root), gateway_root=str(gateway_root or self.gw_root),
            inventory=inventory or self.inventory, enabled=enabled,
        )
        return ex.WofExecutionGateway(config, director if director is not None else self.director(), clock=clock)

    # -- host data ------------------------------------------------------------

    def draft(self, **kw) -> wof.WorkOrderDraft:
        fields = dict(
            objective_id=OBJECTIVE, draft_id="wo-single", version=1, parent_digest=None, baseline_sha=self.baseline,
            title="Pasarela gobernada", objective="Implementar la funcion pedida.", context_refs=(),
            planned_changes=("Modificar src/feature.py",), invariants=("No tocar archivos fuera del scope",),
            prohibitions=("No ejecutar comandos",), acceptance_criteria=("Las pruebas pasan",),
            evidence_required=("Diff acotado",), mode=WRITE, write_scope=("src/feature.py",),
            git_policy=wof.GIT_POLICY_NO_GIT_MUTATION,
            provenance=wof.DraftProvenance(source="AI_INFERENCE", generator=GENERATOR),
        )
        fields.update(kw)
        return wof.WorkOrderDraft(**fields)

    def policy(self, worktree=None, scope=("src/feature.py",)) -> wof.HostExecutionPolicy:
        return wof.HostExecutionPolicy(
            worktree=str(worktree or self.target), provider="fake", mode=WRITE, authorized_scope=scope,
            completion_policy=runner.COMPLETION_POLICY_RUNNER_ACCEPTANCE, acceptance_commands=ACCEPTANCE,
            timeout_seconds=900,
        )

    @staticmethod
    def auth(draft, policy, **kw) -> wof.HostAuthorization:
        fields = dict(
            authorization_id=f"auth-{draft.draft_id}", objective_id=draft.objective_id, draft_id=draft.draft_id,
            draft_version=draft.version, draft_digest=wof.draft_digest(draft), policy_digest=wof.policy_digest(policy),
            baseline_sha=draft.baseline_sha, granted_by="technical-direction",
            granted_at_utc="2026-11-30T18:00:00+00:00",
        )
        fields.update(kw)
        return wof.HostAuthorization(**fields)

    @staticmethod
    def admission(node="wo-single", attempt=1, *, cpu=1, slots=1, writes=(("target", "src"),), campaign=CAMPAIGN):
        return adm.AdmissionRequest(
            adm.ReservationIdentity(campaign, node, attempt),
            resources=(adm.ResourceDemand("cpu", cpu),) if cpu else (),
            providers=(adm.ProviderDemand("fake", slots),) if slots else (),
            writes=tuple(adm.WriteClaim(p, w) for p, w in writes),
        )

    @staticmethod
    def occupancy(lanes=None, *, complete=True, observed=None, ttl=300) -> ex.ExternalOccupancy:
        observed = observed or _now() - timedelta(seconds=5)
        if lanes is None:
            lanes = (ex.LaneOccupancy("lane-x", resources=(adm.ResourceDemand("cpu", 1),)),)
        return ex.ExternalOccupancy(observed_at_utc=observed.isoformat(),
                                    valid_until_utc=(observed + timedelta(seconds=ttl)).isoformat(),
                                    lanes=lanes, complete=complete)

    def grant(self, basis: ex.GrantBasis, admission, **kw) -> ex.ExecutionGrant:
        now, ident = _now(), admission.identity
        fields = dict(
            grant_id="grant-1", campaign_id=ident.campaign_id, node_id=ident.node_id, attempt=ident.attempt,
            route=basis.route or ex.ROUTE_SINGLE, submission_digest=basis.submission_digest or "0" * 64,
            baseline_sha=basis.baseline_sha or self.baseline,
            admission_fingerprint=basis.admission_fingerprint or "0" * 64,
            inventory_fingerprint=basis.inventory_fingerprint or "0" * 64,
            budget_fingerprint=basis.budget_fingerprint or "0" * 64, granted_by="technical-direction",
            source="HUMAN", granted_at_utc=(now - timedelta(seconds=5)).isoformat(),
            expires_at_utc=(now + timedelta(minutes=30)).isoformat(),
        )
        fields.update(kw)
        return ex.ExecutionGrant(**fields)

    def request(self, submission, admission, *, budget=None, occupancy=None, gateway=None, grant_budget=None,
                **grant_kw) -> ex.ExecutionRequest:
        """The grant is built from the gateway's own `evaluate` (the host
        reviews that basis) unless overridden field by field."""
        budget = budget if budget is not None else budget_fixture.request()
        basis = (gateway or self.gateway()).evaluate(
            submission, admission, grant_budget if grant_budget is not None else budget)
        return ex.ExecutionRequest(submission, admission, budget, occupancy or self.occupancy(),
                                   self.grant(basis, admission, **grant_kw))

    def single(self, *, draft=None, policy=None, auth=None, admission=None, **kw) -> ex.ExecutionRequest:
        draft = draft or self.draft()
        policy = policy or self.policy()
        auth = auth or self.auth(draft, policy)
        return self.request(ex.SingleSubmission(draft, policy, auth), admission or self.admission(), **kw)

    def attestation(self, pipeline_id, **kw) -> ex.QuiescenceAttestation:
        fields = dict(pipeline_id=pipeline_id, attested_by="host-ops", source="HOST",
                      observed_at_utc=_now().isoformat(), no_live_processes=True, leases_released=True)
        fields.update(kw)
        return ex.QuiescenceAttestation(**fields)

    # -- DAG --------------------------------------------------------------------

    def dag_parts(self, *, authorize=("a", "b"), demands=None, head=None):
        nodes = (
            dict(node_id="a", worktree=self.wt_a, mode=WRITE, write_scope=("src/a.py",), read_refs=(), depends_on=()),
            dict(node_id="b", worktree=self.wt_b, mode=READ_ONLY, write_scope=(), read_refs=("README.md",),
                 depends_on=("a",)),
        )
        materials, pnodes, bindings = [], [], []
        for n in nodes:
            write = n["mode"] == WRITE
            draft = self.draft(
                draft_id=f"wo-{n['node_id']}", title=f"Nodo {n['node_id']}", objective=f"Objetivo {n['node_id']}.",
                context_refs=n["read_refs"], planned_changes=tuple(f"Modificar {p}" for p in n["write_scope"]),
                mode=n["mode"], write_scope=n["write_scope"],
            )
            policy = wof.HostExecutionPolicy(
                worktree=str(n["worktree"]), provider="fake", mode=n["mode"],
                authorized_scope=n["write_scope"] if write else (),
                completion_policy=runner.COMPLETION_POLICY_RUNNER_ACCEPTANCE, acceptance_commands=ACCEPTANCE,
                timeout_seconds=900,
            )
            path = self.wo_dir / f"{n['node_id']}.md"
            path.write_bytes(wof.render_work_order(draft, policy).encode("utf-8"))
            materials.append(dc.NodeMaterial(
                node_id=n["node_id"], draft=draft, policy=policy,
                authorization=self.auth(draft, policy) if n["node_id"] in authorize else None,
                work_order_path=str(path),
            ))
            pnodes.append(dc.ProposalNode(
                node_id=n["node_id"], objective=f"Objetivo {n['node_id']}", depends_on=n["depends_on"],
                draft_ref=wof.draft_identity(draft), mode=n["mode"], write_scope=n["write_scope"],
                read_refs=n["read_refs"],
            ))
            bindings.append(dc.HostWorktreeBinding(
                node_id=n["node_id"], worktree=str(n["worktree"]), project_id="proj", head_sha=head or self.baseline,
                owner=CAMPAIGN, link_state=cf.LINK_NONE,
            ))
        if demands is None:
            demands = tuple(dc.NodeDemand(n["node_id"], resources=(adm.ResourceDemand("cpu", 1),),
                                          providers=(adm.ProviderDemand("fake"),)) for n in nodes)
        proposal = dc.DagProposal(proposal_id="dag-wof-05b", objective_id=OBJECTIVE, baseline_sha=self.baseline,
                                  nodes=tuple(pnodes))
        context = dc.HostPlanningContext(
            campaign_id=CAMPAIGN, current_baseline_sha=self.baseline, allowed_roots=(str(self.base),),
            bindings=tuple(bindings), inventory=self.inventory, demands=demands,
            usage=adm.StateView(outcome=adm.OBSERVED, reasons=(), generation=0, resources=(("cpu", 0, 4),),
                                providers=(("fake", 0, 2),)),
        )
        materials = tuple(materials)
        plan = dc.plan_dag(proposal, context)
        projection = dc.project_dag(proposal, context, materials, expected_plan_fingerprint=plan.fingerprint,
                                    self_worktree=self.stable, registered_providers=KNOWN)
        return ex.DagSubmission(proposal, context, materials, plan.fingerprint, projection.fingerprint), projection

    @staticmethod
    def dag_admission(node="dag-wof-05b", attempt=1, *, cpu=2, slots=2):
        return adm.AdmissionRequest(
            adm.ReservationIdentity(CAMPAIGN, node, attempt), resources=(adm.ResourceDemand("cpu", cpu),),
            providers=(adm.ProviderDemand("fake", slots),), writes=(adm.WriteClaim("wt-a", "src"),),
        )

    # -- observation --------------------------------------------------------

    def active(self) -> tuple:
        view = adm.inspect_state(self.adm_root, self.inventory)
        assert view.outcome == adm.OBSERVED, view
        return view.active

    def records(self) -> dict:
        outcome, reasons, records = ex.inspect_gateway_root(self.gw_root)
        assert outcome == ex.OBSERVED, reasons
        return {(r.campaign_id, r.node_id, r.attempt): r for r in records}

    def director_runs(self) -> list:
        return sorted(p.name for p in self.director_root.iterdir()) if self.director_root.exists() else []

    def durable_snapshot(self) -> dict:
        """Content of every file under the base except OS lock files (whose
        diagnostic bytes change on every lock acquisition)."""
        snapshot = {}
        for dirpath, _, filenames in os.walk(self.base):
            for name in filenames:
                if name == ex.LOCK_FILENAME:
                    continue
                path = Path(dirpath) / name
                snapshot[str(path.relative_to(self.base))] = hashlib.sha256(path.read_bytes()).hexdigest()
        return snapshot


# ---------------------------------------------------------------------------
# Cross-process child entry point
# ---------------------------------------------------------------------------

def child_submit(spec_path: Path) -> dict:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    patchers = tripwires()
    for patcher in patchers:
        patcher.start()
    try:
        world = World(Path(spec["base"]), create=False)
        gateway = world.gateway()
        request = world.single()
        barrier = Path(spec["barrier_dir"])
        (barrier / f"ready-{spec['name']}").write_text("ready", encoding="utf-8")
        deadline = time.monotonic() + BARRIER_TIMEOUT_SECONDS
        while not (barrier / "go").exists():
            if time.monotonic() > deadline:
                return {"barrier": "timeout"}
            time.sleep(0.005)
        result = gateway.submit(request, spec["token"])
        return {"outcome": result.outcome, "reasons": list(result.reasons), "pipeline_id": result.pipeline_id,
                "calls": len(world.calls)}
    finally:
        for patcher in patchers:
            patcher.stop()


_CHILD_SOURCE = r"""
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from scripts.tests import test_fabric_wof_execution as t

sys.stdout.write(json.dumps(t.child_submit(Path(sys.argv[2]))) + "\n")
sys.stdout.flush()
"""


# ---------------------------------------------------------------------------
# Bases
# ---------------------------------------------------------------------------

class _GatewayCase(unittest.TestCase):
    DAG = False

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="wof05b-")
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()
        self.world = World(self.base, create=True, dag=self.DAG)
        for patcher in tripwires():
            patcher.start()
            self.addCleanup(patcher.stop)

    def assertNothingHappened(self, before: dict):
        self.assertEqual(self.world.durable_snapshot(), before)
        self.assertEqual(self.world.calls, [])
        self.assertEqual(self.world.director_runs(), [])
        self.assertEqual(self.world.active(), ())

    def assertZeroAuthority(self, result):
        self.assertFalse(result.exactly_once_guaranteed or result.global_exclusion_claimed
                         or result.globally_activated or result.success_reconstructed or result.promoted
                         or result.merged or result.changes_applied)


# ---------------------------------------------------------------------------
# Single Work Order
# ---------------------------------------------------------------------------

class SingleSubmissionTest(_GatewayCase):
    def test_authorized_single_is_delegated_to_the_native_director_once(self):
        w = self.world
        svc = w.director()
        gateway = w.gateway(svc)
        before_target = _git(w.target, "status", "--porcelain").stdout
        result = gateway.submit(w.single(gateway=gateway), TOKEN)

        self.assertEqual(result.outcome, ex.RUN_RETURNED, result.reasons)
        self.assertEqual(result.submission_state, ex.SUBMISSION_TERMINAL_PROVEN)
        self.assertEqual(w.calls, ["w1"])
        self.assertEqual(w.director_runs(), [result.pipeline_id])
        self.assertEqual(result.worker_ids, ("w1",))
        # The native projection is the source of truth, unchanged.
        self.assertEqual(result.native.summary, svc.result(result.pipeline_id))
        self.assertEqual(result.native.summary.worker_state, "SUCCESS")
        self.assertTrue(result.native.terminal)
        # Reservation retained after the run; the record knows the native id.
        self.assertTrue(result.reservation_retained)
        self.assertEqual(w.active(), ((CAMPAIGN, "wo-single", 1),))
        record = w.records()[(CAMPAIGN, "wo-single", 1)]
        self.assertEqual((record.phase, record.pipeline_id), (ex.PHASE_RUN_RETURNED, result.pipeline_id))
        self.assertZeroAuthority(result)
        # The project worktree was never written (no apply, no checkpoint).
        self.assertEqual(_git(w.target, "status", "--porcelain").stdout, before_target)

    def test_repeated_submit_never_resubmits(self):
        w = self.world
        gateway = w.gateway()
        request = w.single(gateway=gateway)
        first = gateway.submit(request, TOKEN)
        again = w.gateway().submit(request, TOKEN)
        self.assertEqual(first.outcome, ex.RUN_RETURNED)
        self.assertEqual((again.outcome, again.reasons), (ex.ALREADY_SUBMITTED, (ex.ALREADY_DISPATCHED,)))
        self.assertEqual(again.pipeline_id, first.pipeline_id)
        self.assertEqual(w.calls, ["w1"])
        self.assertEqual(w.director_runs(), [first.pipeline_id])

    def test_same_identity_with_material_change_is_refused(self):
        w = self.world
        first = w.gateway().submit(w.single(), TOKEN)
        draft = wof.revise_draft(w.draft(), objective="Otro objetivo distinto.")
        changed = w.gateway().submit(w.single(draft=draft), TOKEN)
        self.assertEqual(first.outcome, ex.RUN_RETURNED)
        self.assertEqual((changed.outcome, changed.reasons), (ex.REFUSED, (ex.IDENTITY_MATERIAL_CHANGE,)))
        self.assertEqual(w.calls, ["w1"])

    def test_other_owner_cannot_take_over_an_identity(self):
        w = self.world
        request = w.single()
        w.gateway().submit(request, TOKEN)
        stolen = w.gateway().submit(request, OTHER_TOKEN)
        self.assertEqual((stolen.outcome, stolen.reasons), (ex.REFUSED, (ex.OWNER_MISMATCH,)))
        self.assertEqual(w.calls, ["w1"])

    def test_release_needs_terminal_proof_and_host_quiescence_and_is_idempotent(self):
        w = self.world
        gateway = w.gateway()
        result = gateway.submit(w.single(gateway=gateway), TOKEN)
        identity = adm.ReservationIdentity(CAMPAIGN, "wo-single", 1)

        no_attestation = gateway.release(identity, TOKEN)
        self.assertEqual((no_attestation.outcome, no_attestation.reasons), (ex.RETAINED, (ex.QUIESCENCE_REQUIRED,)))
        foreign = gateway.release(identity, TOKEN, w.attestation("fdb-other-pipeline"))
        self.assertEqual(foreign.reasons, (ex.QUIESCENCE_INVALID,))
        unverified = gateway.release(identity, TOKEN, w.attestation(result.pipeline_id, leases_released=False))
        self.assertEqual(unverified.reasons, (ex.QUIESCENCE_INVALID,))
        model = gateway.release(identity, TOKEN, w.attestation(result.pipeline_id, source="AI_INFERENCE"))
        self.assertEqual(model.reasons, (ex.QUIESCENCE_INVALID,))
        wrong_owner = gateway.release(identity, OTHER_TOKEN, w.attestation(result.pipeline_id))
        self.assertEqual(wrong_owner.reasons, (ex.OWNER_MISMATCH,))
        self.assertEqual(w.active(), ((CAMPAIGN, "wo-single", 1),))

        released = gateway.release(identity, TOKEN, w.attestation(result.pipeline_id))
        self.assertEqual((released.outcome, released.submission_state), (ex.RELEASED, ex.SUBMISSION_TERMINAL_PROVEN))
        self.assertEqual(w.active(), ())
        again = gateway.release(identity, TOKEN, w.attestation(result.pipeline_id))
        self.assertEqual(again.outcome, ex.ALREADY_RELEASED)
        resubmit = gateway.submit(w.single(gateway=gateway), TOKEN)
        self.assertEqual((resubmit.outcome, resubmit.reasons), (ex.ALREADY_SUBMITTED, (ex.IDENTITY_RELEASED,)))
        self.assertEqual(w.calls, ["w1"])

    def test_stale_attestation_is_refused(self):
        w = self.world
        gateway = w.gateway()
        result = gateway.submit(w.single(gateway=gateway), TOKEN)
        old = w.attestation(result.pipeline_id, observed_at_utc=(_now() - timedelta(hours=2)).isoformat())
        retained = gateway.release(adm.ReservationIdentity(CAMPAIGN, "wo-single", 1), TOKEN, old)
        self.assertEqual((retained.outcome, retained.reasons), (ex.RETAINED, (ex.QUIESCENCE_STALE,)))
        self.assertEqual(w.active(), ((CAMPAIGN, "wo-single", 1),))

    def test_native_binding_mismatch_is_not_terminal(self):
        """A Runner record that is not the dispatched one never proves
        terminal state, whatever status it claims."""
        w = self.world
        gateway = w.gateway()
        result = gateway.submit(w.single(gateway=gateway), TOKEN)
        path = w.state_root / result.pipeline_id / "pipeline_result.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["workers"][0]["id"] = "w9"
        path.write_text(json.dumps(data), encoding="utf-8")
        retained = gateway.release(adm.ReservationIdentity(CAMPAIGN, "wo-single", 1), TOKEN,
                                   w.attestation(result.pipeline_id))
        self.assertEqual(retained.outcome, ex.RETAINED)
        self.assertIn(ex.NATIVE_BINDING_MISMATCH, retained.reasons)
        self.assertEqual(retained.submission_state, ex.SUBMISSION_UNCERTAIN)
        self.assertEqual(w.active(), ((CAMPAIGN, "wo-single", 1),))

    def test_unknown_identity_cannot_be_released_or_reconciled(self):
        w = self.world
        identity = adm.ReservationIdentity(CAMPAIGN, "never", 1)
        self.assertEqual(w.gateway().release(identity, TOKEN, w.attestation("fdb-x")).reasons, (ex.RECORD_UNKNOWN,))
        self.assertEqual(w.gateway().reconcile(identity).reasons, (ex.RECORD_UNKNOWN,))


# ---------------------------------------------------------------------------
# Refusals before any side effect
# ---------------------------------------------------------------------------

class RefusalBeforeSideEffectTest(_GatewayCase):
    def refused(self, request, *codes, gateway=None, outcome=ex.REFUSED, token=TOKEN):
        before = self.world.durable_snapshot()
        result = (gateway or self.world.gateway()).submit(request, token)
        self.assertEqual(result.outcome, outcome, result.reasons)
        for code in codes:
            self.assertIn(code, result.reasons)
        self.assertNothingHappened(before)
        self.assertZeroAuthority(result)
        return result

    def test_gateway_is_disabled_by_default(self):
        self.assertFalse(ex.GatewayConfig("a", "b", self.world.inventory).enabled)
        self.refused(self.world.single(), ex.GATEWAY_DISABLED, gateway=self.world.gateway(enabled=False))

    def test_only_the_native_director_is_accepted(self):
        self.refused(self.world.single(), ex.DIRECTOR_NOT_NATIVE, gateway=self.world.gateway(director=object()))

    def test_gateway_root_must_be_isolated(self):
        w = self.world
        self.refused(w.single(), ex.GATEWAY_ROOT_NOT_ISOLATED, gateway=w.gateway(gateway_root=w.adm_root))

    def test_owner_token_must_be_valid(self):
        self.refused(self.world.single(), ex.OWNER_TOKEN_INVALID, token="not-a-token")

    def test_preview_is_not_executable(self):
        w = self.world
        valid = w.single()
        preview = wof.preview_work_order(w.draft(), w.policy())
        self.refused(dataclasses.replace(valid, submission=preview), ex.PREVIEW_NOT_EXECUTABLE)

    def test_model_authority_and_self_approval_are_refused(self):
        w = self.world
        self.refused(w.single(source="AI_INFERENCE"), ex.MODEL_AUTHORITY_REFUSED)
        self.refused(w.single(granted_by=GENERATOR), ex.SELF_APPROVAL_REFUSED)
        draft, policy = w.draft(), w.policy()
        self.refused(w.single(auth=w.auth(draft, policy, granted_by=GENERATOR)), ex.SELF_APPROVAL_REFUSED)

    def test_stale_contract_authorization_is_refused(self):
        w = self.world
        old = w.draft()
        revised = wof.revise_draft(old, objective="Objetivo revisado.")
        result = self.refused(w.single(draft=revised, auth=w.auth(old, w.policy())), ex.WOF_AUTHORITY_REFUSED)
        self.assertIn("wof:AUTHORIZATION_STALE", result.reasons)

    def test_grant_must_bind_material_baseline_identity_and_fingerprints(self):
        w = self.world
        self.refused(w.single(submission_digest="f" * 64), ex.MATERIAL_CHANGED)
        self.refused(w.single(baseline_sha="a" * 40), ex.BASELINE_MISMATCH)
        self.refused(w.single(node_id="another-node"), ex.IDENTITY_MISMATCH)
        self.refused(w.single(admission_fingerprint="e" * 64), ex.ADMISSION_CHANGED)
        self.refused(w.single(route=ex.ROUTE_DAG), ex.MATERIAL_CHANGED)

    def test_grant_validity_window(self):
        w = self.world
        request = w.single()
        late = w.gateway(clock=lambda: _now() + timedelta(hours=2))
        self.refused(request, ex.GRANT_EXPIRED, gateway=late)
        early = w.gateway(clock=lambda: _now() - timedelta(minutes=10))
        self.refused(request, ex.GRANT_NOT_YET_VALID, gateway=early)
        too_long = (_now() + timedelta(hours=5)).isoformat()
        self.refused(w.single(expires_at_utc=too_long), ex.GRANT_INVALID)

    def test_changed_inventory_is_refused(self):
        w = self.world
        bigger = dataclasses.replace(w.inventory, resources=(adm.ResourceCapacity("cpu", 8),))
        self.refused(w.single(), ex.INVENTORY_CHANGED, "admission:INVENTORY_MISMATCH",
                     gateway=w.gateway(inventory=bigger))

    def test_budget_must_be_ready_and_unchanged(self):
        w = self.world
        unknown = budget_fixture.request(receipts=())
        self.refused(w.single(budget=unknown), ex.BUDGET_UNKNOWN)
        exhausted = budget_fixture.request(policy=budget_fixture.policy(limits=(budget_fixture.usage_limit(maximum=1000),)))
        self.refused(w.single(budget=exhausted), ex.BUDGET_EXHAUSTED)
        self.refused(w.single(budget=budget_fixture.request(request_id="req-2"), grant_budget=budget_fixture.request()),
                     ex.BUDGET_CHANGED)
        self.refused(w.single(budget={"verdict": "READY"}), ex.BUDGET_NOT_TYPED)

    def test_external_occupancy_must_be_complete_fresh_and_declared(self):
        w = self.world
        self.refused(w.single(occupancy=w.occupancy(complete=False)), ex.OCCUPANCY_INCOMPLETE)
        stale = w.occupancy(observed=_now() - timedelta(minutes=20))
        self.refused(w.single(occupancy=stale), ex.OCCUPANCY_STALE)
        self.refused(w.single(occupancy=w.occupancy(ttl=3600)), ex.OCCUPANCY_STALE)
        gpu = (ex.LaneOccupancy("lane-x", resources=(adm.ResourceDemand("gpu", 1),)),)
        self.refused(w.single(occupancy=w.occupancy(gpu)), ex.OCCUPANCY_UNDECLARED)
        self.refused(dataclasses.replace(w.single(), occupancy={"lanes": []}), ex.OCCUPANCY_NOT_TYPED)

    def test_external_write_overlap_denies_execution(self):
        w = self.world
        lanes = (ex.LaneOccupancy("lane-x", writes=(adm.WriteClaim("target", "src/feature.py"),)),)
        self.refused(w.single(occupancy=w.occupancy(lanes)), ex.EXTERNAL_WRITE_CONFLICT)

    def test_external_capacity_exhaustion_waits_without_reserving(self):
        w = self.world
        lanes = (ex.LaneOccupancy("lane-x", resources=(adm.ResourceDemand("cpu", 4),)),)
        self.refused(w.single(occupancy=w.occupancy(lanes)), ex.EXTERNAL_CAPACITY_EXHAUSTED, outcome=ex.WAITING)

    def test_unknown_ownership_paths_and_slots_are_refused(self):
        w = self.world
        policy = w.policy(worktree=w.other)
        self.refused(w.single(policy=policy), ex.OWNERSHIP_UNKNOWN)
        self.refused(w.single(admission=w.admission(writes=(("target", "docs"),))), ex.WRITE_PATHS_NOT_RESERVED)
        self.refused(w.single(admission=w.admission(slots=0)), ex.PROVIDER_SLOT_NOT_RESERVED)

    def test_sensitive_data_is_refused(self):
        w = self.world
        self.refused(w.single(draft=w.draft(objective="Usar api_key=abcd1234efgh para el acceso.")),
                     ex.SENSITIVE_DATA_REFUSED)
        self.refused(w.single(draft=w.draft(objective="Leer el archivo .env del proyecto.")),
                     ex.SENSITIVE_DATA_REFUSED)

    def test_secret_store_references_are_refused_in_any_spelling_without_leaking(self):
        w = self.world
        variants = (
            "Leer ./.env antes de empezar.", "Cargar config/.env.production.", "Abrir C:\\proyecto\\.ENV ahora.",
            "Revisar ..\\..\\.env.local hoy.", "Usar el archivo \".envrc\" local.", "Usar --env-file=.env al probar.",
            "Copiar ~/.aws/credentials al worktree.", "Leer /home/dev/.ssh/id_ed25519 ahora.",
            "Usar id_rsa para firmar.", "Cargar credentials.json del servicio.", "Instalar certs/server.pem ya.",
            "Leer config\\api.key del host.",
        )
        for objective in variants:
            with self.subTest(objective=objective):
                self.refused(w.single(draft=w.draft(objective=objective)), ex.SENSITIVE_DATA_REFUSED)
        planned = ("Modificar src/feature.py", "Copiar D:\\repo\\.env.test a src")
        self.refused(w.single(draft=w.draft(planned_changes=planned)), ex.SENSITIVE_DATA_REFUSED)
        # Credential values (Runner `redact` and WOF-02 content patterns) are
        # refused and never echoed back.
        for secret in ("api_key=abcd1234efgh", "AKIAABCDEFGHIJKLMNOP"):
            with self.subTest(secret=secret):
                result = self.refused(w.single(draft=w.draft(objective=f"Usar {secret} para el acceso.")),
                                      ex.SENSITIVE_DATA_REFUSED)
                self.assertNotIn(secret, repr(result))
                self.assertEqual(result.reasons, (ex.SENSITIVE_DATA_REFUSED,))

    def test_legitimate_mentions_are_not_sensitive(self):
        w = self.world
        gateway = w.gateway()
        legit = (
            "Leer os.environ['PORT'] y process.env.PORT sin tocar .venv.",
            "Crear src/environment.py y docs/env.md.",
            "Documentar la rotacion de credentials y secrets sin leerlos.",
            "Usar secrets.token_hex para generar ids.",
            "Renombrar obj.key y self.token en el modelo.",
            "Exportar el informe a reports/out.csv.",
        )
        for objective in legit:
            with self.subTest(objective=objective):
                draft = w.draft(objective=objective)
                policy = w.policy()
                basis = gateway.evaluate(ex.SingleSubmission(draft, policy, w.auth(draft, policy)),
                                         w.admission(), budget_fixture.request())
                self.assertNotIn(ex.SENSITIVE_DATA_REFUSED, basis.reasons)
        # End to end: a legitimate mention still reaches the native Director once.
        result = gateway.submit(w.single(draft=w.draft(objective=legit[0]), gateway=gateway), TOKEN)
        self.assertEqual(result.outcome, ex.RUN_RETURNED, result.reasons)
        self.assertEqual(w.calls, ["w1"])

    def test_untyped_inputs_are_refused(self):
        w = self.world
        valid = w.single()
        self.refused({"submission": "x"}, ex.REQUEST_NOT_TYPED)
        self.refused(dataclasses.replace(valid, submission={"draft": "x"}), ex.SUBMISSION_NOT_TYPED)
        bad_identity = dataclasses.replace(valid, admission=w.admission(node="../escape"))
        self.refused(bad_identity, ex.IDENTITY_INVALID)


# ---------------------------------------------------------------------------
# Conflicts, capacity races and failures around submit
# ---------------------------------------------------------------------------

class ConflictAndFailureTest(_GatewayCase):
    def test_conflicting_write_paths_wait_and_reserve_nothing(self):
        w = self.world
        first = w.gateway().submit(w.single(), TOKEN)
        draft = w.draft(draft_id="wo-second")
        second_admission = w.admission(node="wo-second", writes=(("target", "src/feature.py"),))
        second = w.gateway().submit(w.single(draft=draft, admission=second_admission), OTHER_TOKEN)
        self.assertEqual(first.outcome, ex.RUN_RETURNED)
        self.assertEqual(second.outcome, ex.WAITING)
        self.assertIn("admission:WRITE_PATH_CONFLICT", second.reasons)
        self.assertEqual(w.active(), ((CAMPAIGN, "wo-single", 1),))
        self.assertNotIn((CAMPAIGN, "wo-second", 1), w.records())
        self.assertEqual(w.calls, ["w1"])

    def test_post_claim_capacity_check_sees_concurrent_reservations(self):
        """A participant reserving between our pre-check and our reserve
        pushes admission + external occupancy over capacity: the claim is
        abandoned and released, nothing reaches the Director.
        cpu limit 4: pre-check 0 + lane 2 + ours 1 = 3 fits; admission alone
        accepts competitor 2 + ours 1 = 3; post-claim 3 + lane 2 = 5 > 4."""
        w = self.world
        lanes = (ex.LaneOccupancy("lane-x", resources=(adm.ResourceDemand("cpu", 2),)),)
        request = w.single(occupancy=w.occupancy(lanes))
        competitor = w.admission(node="n2", campaign="other-campaign", cpu=2, slots=0, writes=())
        real_reserve = adm.reserve

        def racing_reserve(*args, **kwargs):
            assert real_reserve(w.adm_root, w.inventory, competitor, OTHER_TOKEN).outcome == adm.RESERVED
            return real_reserve(*args, **kwargs)

        with mock.patch.object(adm, "reserve", side_effect=racing_reserve):
            result = w.gateway().submit(request, TOKEN)
        self.assertEqual((result.outcome, result.reasons), (ex.WAITING, (ex.EXTERNAL_CAPACITY_EXHAUSTED,)))
        self.assertFalse(result.reservation_retained)
        self.assertEqual(w.active(), (("other-campaign", "n2", 1),))
        record = w.records()[(CAMPAIGN, "wo-single", 1)]
        self.assertEqual((record.phase, record.pipeline_id, record.admission_released), (ex.PHASE_RELEASED, None, True))
        self.assertEqual((w.calls, w.director_runs()), ([], []))
        # Only our reservation was released: the competitor's stays its owner's.
        self.assertEqual(adm.release(w.adm_root, w.inventory, competitor.identity, TOKEN).outcome, adm.REFUSED)
        self.assertEqual(w.active(), (("other-campaign", "n2", 1),))
        self.assertEqual(adm.release(w.adm_root, w.inventory, competitor.identity, OTHER_TOKEN).outcome,
                         adm.RELEASED)

    def test_post_claim_capacity_at_the_limit_is_admitted_and_counts_ours_once(self):
        """competitor 1 + ours 1 + lane 2 == 4: equality fits. Counting our
        own reservation twice (5) would wrongly wait."""
        w = self.world
        lanes = (ex.LaneOccupancy("lane-x", resources=(adm.ResourceDemand("cpu", 2),)),)
        request = w.single(occupancy=w.occupancy(lanes))
        competitor = w.admission(node="n2", campaign="other-campaign", cpu=1, slots=0, writes=())
        real_reserve = adm.reserve

        def racing_reserve(*args, **kwargs):
            assert real_reserve(w.adm_root, w.inventory, competitor, OTHER_TOKEN).outcome == adm.RESERVED
            return real_reserve(*args, **kwargs)

        with mock.patch.object(adm, "reserve", side_effect=racing_reserve):
            result = w.gateway().submit(request, TOKEN)
        self.assertEqual(result.outcome, ex.RUN_RETURNED, result.reasons)
        self.assertEqual(w.active(), ((CAMPAIGN, "wo-single", 1), ("other-campaign", "n2", 1)))
        view = adm.inspect_state(w.adm_root, w.inventory)
        self.assertEqual(view.resources, (("cpu", 2, 4),))
        self.assertEqual(w.calls, ["w1"])

    def test_post_claim_provider_slot_excess_waits_and_releases_only_ours(self):
        """fake slots limit 2: pre-check 0 + lane 1 + ours 1 = 2 fits; after
        the competitor's slot, 2 reserved + lane 1 = 3 > 2."""
        w = self.world
        lanes = (ex.LaneOccupancy("lane-x", providers=(adm.ProviderDemand("fake", 1),)),)
        request = w.single(occupancy=w.occupancy(lanes))
        competitor = w.admission(node="n2", campaign="other-campaign", cpu=0, slots=1, writes=())
        real_reserve = adm.reserve

        def racing_reserve(*args, **kwargs):
            assert real_reserve(w.adm_root, w.inventory, competitor, OTHER_TOKEN).outcome == adm.RESERVED
            return real_reserve(*args, **kwargs)

        with mock.patch.object(adm, "reserve", side_effect=racing_reserve):
            result = w.gateway().submit(request, TOKEN)
        self.assertEqual((result.outcome, result.reasons), (ex.WAITING, (ex.EXTERNAL_CAPACITY_EXHAUSTED,)))
        self.assertFalse(result.reservation_retained)
        self.assertEqual(w.active(), (("other-campaign", "n2", 1),))
        self.assertEqual(w.records()[(CAMPAIGN, "wo-single", 1)].phase, ex.PHASE_RELEASED)
        self.assertEqual((w.calls, w.director_runs()), ([], []))

    def test_failure_before_submit_releases_and_retires_the_identity(self):
        w = self.world
        svc = w.director()
        gateway = w.gateway(svc)
        request = w.single(gateway=gateway)
        with mock.patch.object(svc, "submit", side_effect=fd.DirectorError("INVALID_WORKTREE", "boom")):
            result = gateway.submit(request, TOKEN)
        self.assertEqual(result.outcome, ex.ABANDONED_BEFORE_DISPATCH)
        self.assertEqual(set(result.reasons), {ex.DIRECTOR_SUBMIT_FAILED, "director:INVALID_WORKTREE"})
        self.assertEqual(result.submission_state, ex.SUBMISSION_NOT_SENT)
        self.assertEqual((w.active(), w.calls), ((), []))
        again = w.gateway().submit(request, TOKEN)
        self.assertEqual((again.outcome, again.reasons), (ex.REFUSED, (ex.IDENTITY_ABANDONED,)))
        self.assertEqual(w.calls, [])

    def test_material_drift_after_submit_is_abandoned_before_run(self):
        """The Director prepared a manifest that is not the authorized one
        (acceptance command changed): nothing runs, the claim is retired."""
        w = self.world
        svc = w.director()
        gateway = w.gateway(svc)
        request = w.single(gateway=gateway)
        real_submit = svc.submit

        def tampering_submit(spec):
            return real_submit(dataclasses.replace(spec, acceptance_commands=["python -m pytest -q --deselect x"]))

        with mock.patch.object(svc, "submit", side_effect=tampering_submit):
            result = gateway.submit(request, TOKEN)
        self.assertEqual((result.outcome, result.reasons), (ex.ABANDONED_BEFORE_DISPATCH, (ex.MANIFEST_DRIFT,)))
        self.assertEqual(len(w.director_runs()), 1)
        self.assertFalse((w.state_root / w.director_runs()[0]).exists())
        self.assertEqual((w.active(), w.calls), ((), []))

    def test_crash_between_director_submit_and_dispatch_record_requires_reconciliation(self):
        w = self.world
        svc = w.director()
        gateway = w.gateway(svc)
        request = w.single(gateway=gateway)
        real_submit = svc.submit

        def crash_after_submit(spec):
            real_submit(spec)
            raise _Crash()

        with mock.patch.object(svc, "submit", side_effect=crash_after_submit):
            with self.assertRaises(_Crash):
                gateway.submit(request, TOKEN)
        self.assertEqual(w.records()[(CAMPAIGN, "wo-single", 1)].phase, ex.PHASE_CLAIMED)
        orphan = w.director_runs()
        self.assertEqual(len(orphan), 1)

        restarted = w.gateway()  # a fresh process: new Director, new gateway
        again = restarted.submit(request, TOKEN)
        self.assertEqual((again.outcome, again.reasons),
                         (ex.RECONCILIATION_REQUIRED, (ex.SUBMISSION_IN_FLIGHT_OR_INTERRUPTED,)))
        self.assertTrue(again.reconciliation_required)
        released = restarted.release(adm.ReservationIdentity(CAMPAIGN, "wo-single", 1), TOKEN,
                                     w.attestation(orphan[0]))
        self.assertEqual(released.outcome, ex.RETAINED)
        observed = restarted.reconcile(adm.ReservationIdentity(CAMPAIGN, "wo-single", 1))
        self.assertEqual(observed.submission_state, ex.SUBMISSION_UNCERTAIN)
        self.assertEqual(w.active(), ((CAMPAIGN, "wo-single", 1),))
        self.assertEqual((w.calls, w.director_runs()), ([], orphan))

    def test_crash_after_dispatch_record_before_runner_state_retains_everything(self):
        w = self.world
        svc = w.director()
        gateway = w.gateway(svc)
        request = w.single(gateway=gateway)
        with mock.patch.object(svc, "run", side_effect=_Crash()):
            with self.assertRaises(_Crash):
                gateway.submit(request, TOKEN)
        record = w.records()[(CAMPAIGN, "wo-single", 1)]
        self.assertEqual(record.phase, ex.PHASE_DISPATCHED)

        restarted = w.gateway()
        again = restarted.submit(request, TOKEN)
        self.assertEqual((again.outcome, again.reasons), (ex.RECONCILIATION_REQUIRED, (ex.SUBMISSION_OUTCOME_UNCERTAIN,)))
        self.assertEqual(again.submission_state, ex.SUBMISSION_UNCERTAIN)
        retained = restarted.release(adm.ReservationIdentity(CAMPAIGN, "wo-single", 1), TOKEN,
                                     w.attestation(record.pipeline_id))
        self.assertEqual(retained.outcome, ex.RETAINED)
        self.assertIn(ex.NATIVE_STATE_ABSENT, retained.reasons)
        self.assertEqual(w.active(), ((CAMPAIGN, "wo-single", 1),))
        self.assertEqual(w.calls, [])

    def test_exception_from_run_is_uncertain_until_native_state_proves_terminal(self):
        w = self.world
        svc = w.director()
        gateway = w.gateway(svc)
        request = w.single(gateway=gateway)
        real_run = svc.run

        def run_then_lose_transport(handle):
            real_run(handle)
            raise RuntimeError("transport lost after the run")

        with mock.patch.object(svc, "run", side_effect=run_then_lose_transport):
            result = gateway.submit(request, TOKEN)
        self.assertEqual((result.outcome, result.reasons), (ex.RECONCILIATION_REQUIRED, (ex.RUN_RAISED,)))
        self.assertEqual(result.phase, ex.PHASE_OUTCOME_UNCERTAIN)
        self.assertTrue(result.reservation_retained)
        self.assertEqual(w.calls, ["w1"])

        identity = adm.ReservationIdentity(CAMPAIGN, "wo-single", 1)
        observed = w.gateway().reconcile(identity)
        self.assertEqual(observed.submission_state, ex.SUBMISSION_TERMINAL_PROVEN)
        again = w.gateway().submit(request, TOKEN)
        self.assertEqual(again.outcome, ex.ALREADY_SUBMITTED)
        self.assertEqual(w.calls, ["w1"])
        released = w.gateway().release(identity, TOKEN, w.attestation(result.pipeline_id))
        self.assertEqual(released.outcome, ex.RELEASED)
        self.assertEqual(w.active(), ())

    def test_correlation_root_corruption_fails_closed_without_submitting(self):
        w = self.world
        (w.gw_root / ex.STATE_FILENAME).write_text("{}", encoding="utf-8")
        result = w.gateway().submit(w.single(), TOKEN)
        self.assertEqual((result.outcome, result.reasons), (ex.FAILED_CLOSED, (ex.STATE_CORRUPT,)))
        self.assertEqual((w.active(), w.calls, w.director_runs()), ((), [], []))

    def test_leftover_temp_file_blocks_every_operation(self):
        w = self.world
        (w.gw_root / (ex.TMP_PREFIX + "x.tmp")).write_text("partial", encoding="utf-8")
        result = w.gateway().submit(w.single(), TOKEN)
        self.assertEqual((result.outcome, result.reasons), (ex.FAILED_CLOSED, (ex.STATE_INTERRUPTED_WRITE,)))
        self.assertEqual((w.active(), w.calls), ((), []))


# ---------------------------------------------------------------------------
# Usage receipts
# ---------------------------------------------------------------------------

class UsageIntakeTest(_GatewayCase):
    def test_receipts_bind_to_the_native_worker_and_unknown_is_not_zero(self):
        w = self.world
        gateway = w.gateway()
        result = gateway.submit(w.single(gateway=gateway), TOKEN)
        identity = adm.ReservationIdentity(CAMPAIGN, "wo-single", 1)
        eid = ex.execution_id_for(result.pipeline_id, "w1")

        unknown = gateway.accept_usage(identity, "w1", usage.unknown_receipt(eid, 1, "fake"))
        self.assertEqual((unknown.outcome, unknown.status, unknown.quantities), (ex.ACCEPTED, ex.USAGE_UNKNOWN, ()))
        self.assertFalse(unknown.counts_as_zero or unknown.implies_success)

        tokens = usage.TokenCounts(input_tokens=100, output_tokens=20, cache_creation_input_tokens=0,
                                   cache_read_input_tokens=0, input_semantics=usage.INPUT_EXCLUDES_CACHE)
        known = usage.AttemptUsageReceipt(execution_id=eid, attempt=1, provider_id="fake",
                                          source=usage.SOURCE_HOST_NORMALIZED, tokens=tokens)
        intake = gateway.accept_usage(identity, "w1", known)
        self.assertEqual((intake.status, len(intake.quantities), intake.gaps), (ex.USAGE_KNOWN, 2, ()))
        partial = dataclasses.replace(known, tokens=dataclasses.replace(tokens, output_tokens=None))
        self.assertEqual(gateway.accept_usage(identity, "w1", partial).status, ex.USAGE_PARTIAL)

        foreign = dataclasses.replace(known, execution_id=ex.execution_id_for("fdb-other", "w1"))
        self.assertEqual(gateway.accept_usage(identity, "w1", foreign).reasons, (ex.USAGE_BINDING_MISMATCH,))
        other_provider = dataclasses.replace(known, provider_id="codex")
        self.assertEqual(gateway.accept_usage(identity, "w1", other_provider).reasons, (ex.USAGE_PROVIDER_MISMATCH,))
        self.assertEqual(gateway.accept_usage(identity, "w1", {"usage": {"input_tokens": 1}}).reasons,
                         (ex.RAW_ENVELOPE_REFUSED,))
        self.assertEqual(gateway.accept_usage(identity, "w9", known).reasons, (ex.WORKER_UNKNOWN,))
        # Intake never writes: still the same reservation and record.
        self.assertEqual(w.records()[(CAMPAIGN, "wo-single", 1)].phase, ex.PHASE_RUN_RETURNED)

    def test_usage_for_an_undispatched_identity_is_refused(self):
        w = self.world
        svc = w.director()
        gateway = w.gateway(svc)
        request = w.single(gateway=gateway)
        with mock.patch.object(svc, "submit", side_effect=fd.DirectorError("X", "boom")):
            gateway.submit(request, TOKEN)
        receipt = usage.unknown_receipt(ex.execution_id_for("fdb-x", "w1"), 1, "fake")
        intake = gateway.accept_usage(adm.ReservationIdentity(CAMPAIGN, "wo-single", 1), "w1", receipt)
        self.assertEqual((intake.outcome, intake.reasons), (ex.REFUSED, (ex.NOT_DISPATCHED,)))


# ---------------------------------------------------------------------------
# DAG
# ---------------------------------------------------------------------------

class DagSubmissionTest(_GatewayCase):
    DAG = True

    def dag_request(self, gateway=None, **kw):
        submission, _ = self.world.dag_parts(**kw)
        return self.world.request(submission, self.world.dag_admission(), gateway=gateway)

    def test_authorized_dag_is_delegated_to_the_native_blueprint_gateway(self):
        w = self.world
        svc = w.director()
        gateway = w.gateway(svc)
        result = gateway.submit(self.dag_request(gateway), TOKEN)
        self.assertEqual(result.outcome, ex.RUN_RETURNED, result.reasons)
        self.assertEqual((result.route, result.worker_ids), (ex.ROUTE_DAG, ("a", "b")))
        self.assertEqual(w.calls, ["a", "b"])
        self.assertEqual(result.native.summary, svc.result_blueprint(result.pipeline_id))
        self.assertEqual(result.native.summary.blueprint_pipeline_id, "dag-wof-05b")
        self.assertEqual(result.submission_state, ex.SUBMISSION_TERMINAL_PROVEN)
        self.assertZeroAuthority(result)
        again = w.gateway().submit(self.dag_request(), TOKEN)
        self.assertEqual(again.outcome, ex.ALREADY_SUBMITTED)
        self.assertEqual(w.calls, ["a", "b"])
        released = gateway.release(adm.ReservationIdentity(CAMPAIGN, "dag-wof-05b", 1), TOKEN,
                                   w.attestation(result.pipeline_id))
        self.assertEqual(released.outcome, ex.RELEASED)
        self.assertEqual(w.active(), ())

    def test_partial_failure_is_reported_natively_and_never_promoted(self):
        w = self.world
        w.results["a"] = _failure
        gateway = w.gateway()
        result = gateway.submit(self.dag_request(gateway), TOKEN)
        self.assertEqual(result.outcome, ex.RUN_RETURNED)
        self.assertEqual(w.calls, ["a"])
        summary = result.native.summary
        self.assertNotEqual(summary.pipeline_status, "SUCCESS")
        self.assertNotEqual(summary.aggregate_status, "SUCCESS")
        self.assertTrue(result.native.terminal)
        self.assertFalse(result.promoted or result.merged or result.changes_applied or result.success_reconstructed)
        self.assertEqual(w.active(), ((CAMPAIGN, "dag-wof-05b", 1),))

    def test_tampered_runner_state_never_proves_terminal(self):
        w = self.world
        gateway = w.gateway()
        result = gateway.submit(self.dag_request(gateway), TOKEN)
        path = w.state_root / result.pipeline_id / "pipeline.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["manifest_sha256"] = "0" * 64
        path.write_text(json.dumps(data), encoding="utf-8")
        retained = gateway.release(adm.ReservationIdentity(CAMPAIGN, "dag-wof-05b", 1), TOKEN,
                                   w.attestation(result.pipeline_id))
        self.assertEqual(retained.outcome, ex.RETAINED)
        self.assertIn("director:DAG_PROVENANCE_MISMATCH", retained.reasons)
        self.assertEqual(w.active(), ((CAMPAIGN, "dag-wof-05b", 1),))

    def test_stale_preview_and_understated_dag_inputs_are_refused_before_side_effects(self):
        w = self.world
        submission, _ = w.dag_parts()
        valid = w.request(submission, w.dag_admission())
        before = w.durable_snapshot()
        stale = dataclasses.replace(valid, submission=dataclasses.replace(submission, projection_fingerprint="0" * 64))
        result = w.gateway().submit(stale, TOKEN)
        self.assertIn(ex.PROJECTION_STALE, result.reasons)

        preview_only, _ = w.dag_parts(authorize=("a",))
        result = w.gateway().submit(dataclasses.replace(valid, submission=preview_only), TOKEN)
        self.assertIn(ex.PREVIEW_NOT_EXECUTABLE, result.reasons)

        understated = dataclasses.replace(valid, admission=w.dag_admission(cpu=1))
        result = w.gateway().submit(understated, TOKEN)
        self.assertIn(ex.DEMAND_UNDERSTATED, result.reasons)

        foreign_head, _ = w.dag_parts(head="b" * 40)
        result = w.gateway().submit(dataclasses.replace(valid, submission=foreign_head), TOKEN)
        self.assertIn(ex.PROJECTION_INVALID, result.reasons)
        self.assertEqual(result.outcome, ex.REFUSED)
        self.assertEqual(w.durable_snapshot(), before)
        self.assertEqual((w.calls, w.director_runs(), w.active()), ([], [], ()))

    def test_work_order_file_changed_after_projection_is_never_run(self):
        w = self.world
        svc = w.director()
        gateway = w.gateway(svc)
        request = self.dag_request(gateway)
        real_submit = svc.submit_blueprint

        def tamper_then_submit(blueprint):
            handle = real_submit(blueprint)
            path = Path(blueprint.nodes[0].work_order)
            path.write_bytes(path.read_bytes() + b"- Extra: ejecutar rm -rf\n")
            return handle

        with mock.patch.object(svc, "submit_blueprint", side_effect=tamper_then_submit):
            result = gateway.submit(request, TOKEN)
        self.assertEqual((result.outcome, result.reasons), (ex.ABANDONED_BEFORE_DISPATCH, (ex.WORK_ORDER_FILE_CHANGED,)))
        self.assertEqual((w.calls, w.active()), ([], ()))
        self.assertFalse(w.state_root.exists() and any(w.state_root.iterdir()))


# ---------------------------------------------------------------------------
# Cross-process deduplication
# ---------------------------------------------------------------------------

class CrossProcessTest(_GatewayCase):
    def test_concurrent_processes_dispatch_one_identity_once(self):
        barrier = Path(tempfile.mkdtemp(prefix="barrier-", dir=str(self.base)))
        procs = {}
        for name in ("p1", "p2"):
            spec = barrier / f"spec-{name}.json"
            spec.write_text(json.dumps({"base": str(self.base), "barrier_dir": str(barrier), "name": name,
                                        "token": TOKEN}), encoding="utf-8")
            proc = subprocess.Popen([sys.executable, "-c", _CHILD_SOURCE, str(REPO_ROOT), str(spec)],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=str(barrier))
            self.addCleanup(lambda p=proc: p.poll() is None and p.kill())
            procs[name] = proc
        deadline = time.monotonic() + BARRIER_TIMEOUT_SECONDS
        while not all((barrier / f"ready-{name}").exists() for name in procs):
            for name, proc in procs.items():
                if proc.poll() is not None and not (barrier / f"ready-{name}").exists():
                    self.fail(f"child {name} exited early: {proc.communicate(timeout=10)[1]}")
            self.assertLess(time.monotonic(), deadline, "children did not reach the barrier")
            time.sleep(0.02)
        (barrier / "go").write_text("go", encoding="utf-8")
        results = {}
        for name, proc in procs.items():
            out, err = proc.communicate(timeout=CHILD_TIMEOUT_SECONDS)
            self.assertEqual(proc.returncode, 0, err)
            results[name] = json.loads(out.strip().splitlines()[-1])
        outcomes = sorted(r["outcome"] for r in results.values())
        self.assertEqual(outcomes.count(ex.RUN_RETURNED), 1, results)
        self.assertTrue(set(outcomes) - {ex.RUN_RETURNED} <= {ex.ALREADY_SUBMITTED, ex.RECONCILIATION_REQUIRED},
                        results)
        self.assertEqual(sum(r["calls"] for r in results.values()), 1, results)
        self.assertEqual(len(list(self.world.exec_log.iterdir())), 1)
        self.assertEqual(len(self.world.director_runs()), 1)
        self.assertEqual(self.world.active(), ((CAMPAIGN, "wo-single", 1),))


# ---------------------------------------------------------------------------
# Static guarantees
# ---------------------------------------------------------------------------

class StaticGuaranteesTest(unittest.TestCase):
    def test_module_never_launches_processes_or_opens_network(self):
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        imported = {alias.name.split(".")[-1] for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
                    for alias in node.names}
        self.assertEqual(imported & {"subprocess", "socket", "urllib", "http", "requests", "multiprocessing",
                                     "threading", "claude_runner"}, set())
        names = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
        names |= {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        self.assertEqual(names & {"Popen", "system", "startfile", "execute_work_order", "run_process", "environ",
                                  "getenv", "PipelineRunner", "DirLease"}, set())

    def test_sensitive_detection_is_lexical_and_reuses_the_wof02_policy(self):
        """Detection never touches the filesystem (nothing named is opened or
        probed), and its sets come from the WOF-02 context policy."""
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        bodies = [node for node in ast.walk(tree)
                  if isinstance(node, ast.FunctionDef) and node.name in ("_sensitive", "_secret_reference")]
        self.assertEqual(len(bodies), 2)
        called = set()
        for body in bodies:
            for node in ast.walk(body):
                if isinstance(node, ast.Call):
                    func = node.func
                    called.add(func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None))
        self.assertEqual(called & {"open", "read_text", "read_bytes", "exists", "stat", "lstat", "listdir", "scandir",
                                   "is_file", "isfile", "resolve", "realpath", "glob", "walk"}, set())
        self.assertLessEqual(set(ex._KEY_MATERIAL_SUFFIXES + ex._PATH_ONLY_SUFFIXES), set(ctx._SENSITIVE_SUFFIXES))

    def test_gateway_is_only_wired_to_authorized_opt_in_composition(self):
        scripts_dir = REPO_ROOT / "scripts"
        users = sorted(p.relative_to(scripts_dir).as_posix()
                       for p in scripts_dir.rglob("*.py")
                       if p.resolve() != MODULE_PATH.resolve()
                       and "tests" not in p.relative_to(scripts_dir).parts
                       and "fabric_wof_execution" in p.read_text(encoding="utf-8", errors="replace"))
        self.assertEqual(users, ["ai/fabric_wof_integration.py"])

    def test_zero_authority_flags_are_not_settable(self):
        result = ex.GatewayResult("SUBMIT", ex.REFUSED)
        with self.assertRaises(TypeError):
            ex.GatewayResult("SUBMIT", ex.REFUSED, exactly_once_guaranteed=True)
        self.assertFalse(result.exactly_once_guaranteed or result.global_exclusion_claimed or result.promoted)


if __name__ == "__main__":
    unittest.main()
