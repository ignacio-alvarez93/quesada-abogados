"""FAB-WOF-05C: governed end-to-end composition (isolated certification
candidate).

Every repository is an ephemeral `git init` (+ `git worktree add` for the
DAG) under a temporary directory; context is read from real Git OBJECTS at
the bound commit by `fabric_wof_context_host`. Inference is the real WOF-03A
engine behind the real governed WOF-03B transport over a RECORDED offline
HTTP exchange (`RecordedExchange`; `live is False`). Admission, correlation,
Director and Runner roots live in the temporary directory too. The Director
is the REAL `FabricDirectorService` running the REAL `PipelineRunner`; only
its documented executor seam is injected (a synthetic `WorkOrderResult`, no
provider) together with the explicit fake provider/resolver of the native
pipeline tests. Tripwires fail the test if a provider/acceptance process or
a network connection is attempted. Nothing is skipped.
"""

import ast
import dataclasses
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from scripts.ai import claude_runner as runner
from scripts.ai import fabric_director as fd
from scripts.ai import fabric_resource_quota_budget as bg
from scripts.ai import fabric_scheduler_conflicts as cf
from scripts.ai import fabric_wof_admission as adm
from scripts.ai import fabric_wof_context as ctx
from scripts.ai import fabric_wof_context_host as host
from scripts.ai import fabric_wof_contract as wof
from scripts.ai import fabric_wof_dag_composer as dc
from scripts.ai import fabric_wof_execution as ex
from scripts.ai import fabric_wof_gemini as g
from scripts.ai import fabric_wof_gemini_transport as tr
from scripts.ai import fabric_wof_integration as wi
from scripts.ai import fabric_wof_usage as usage
from scripts.ai import runner_providers as rprov
from scripts.tests import test_fabric_resource_quota_budget as budget_fixture
from scripts.tests.test_runner_pipeline import KNOWN, FakeProvider, _git, _make_repo

REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = Path(wi.__file__).resolve()
RS = runner.RunState
WRITE = rprov.MODE_WRITE
READ_ONLY = rprov.MODE_READ_ONLY
PROJECT = "proj-wof05c"
OBJECTIVE = "obj-wof-05c"
OBJECTIVE_TEXT = "Add input validation to the feature parser."
CAMPAIGN = "campaign-dag03-05c"
DAG_ID = "dag-wof-05c"
MODEL = "gemini-2.5-pro"
CREDENTIAL_TEXT = "offline-recorded-not-a-key"
DIRECTION = "technical-direction"
ACCEPTANCE = ("python -m pytest -q",)
TOKEN = "ab" * 32
OTHER_TOKEN = "cd" * 32
USAGE_METADATA = {"promptTokenCount": 900, "candidatesTokenCount": 250}
# Ordinary newline-terminated source files: exported and prompted unchanged.
FEATURE_SOURCE = b"def parse(value):\n    return value.strip()\n"
NODE_SOURCES = {node: f"def node_{node}(value):\n    return value\n".encode("utf-8") for node in ("a", "b", "c")}
SINGLE_IDENTITY = adm.ReservationIdentity(CAMPAIGN, "wo-single", 1)
DAG_IDENTITY = adm.ReservationIdentity(CAMPAIGN, DAG_ID, 1)
# (node, mode, write scope, depends_on): b is ordered after a, c is independent.
DAG_NODES = (
    ("a", WRITE, ("src/a.py",), ()),
    ("b", READ_ONLY, (), ("a",)),
    ("c", READ_ONLY, (), ()),
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _resolver(pid):
    if pid not in KNOWN:
        raise rprov.UnknownProviderError(pid, KNOWN)
    return FakeProvider(pid)


def _commit(repo: Path, files: dict, message: str = "fixture") -> str:
    for rel, data in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    _git(repo, "add", *files)
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def tripwires():
    """Patchers that fail on any provider/acceptance process or network use."""
    boom = AssertionError("a provider, acceptance process or network connection was attempted")
    return [
        mock.patch.object(rprov, "run_process", side_effect=boom),
        mock.patch.object(runner, "execute_work_order", side_effect=boom),
        mock.patch("socket.create_connection", side_effect=boom),
    ]


def draft_fields(*, title, objective, refs, mode, write_scope=(), planned=()) -> dict:
    """The content-only draft a model may propose (no host-owned field)."""
    return {
        "title": title, "objective": objective, "context_refs": list(refs), "planned_changes": list(planned),
        "invariants": ["Do not touch files outside the authorized scope"],
        "prohibitions": ["Do not run shell commands"],
        "acceptance_criteria": ["The host acceptance command passes"],
        "evidence_required": ["Bounded diff of the authorized paths"],
        "mode": mode, "write_scope": list(write_scope), "git_policy": wof.GIT_POLICY_NO_GIT_MUTATION,
    }


def model_answer(draft, clarifications=()) -> str:
    return json.dumps({
        "schema": g.OUTPUT_SCHEMA, "operation": g.OP_GENERATE_WO_DRAFT, "draft": draft,
        "clarifications_needed": list(clarifications), "notes": ["Recorded offline fixture"],
    })


SINGLE_DRAFT = draft_fields(
    title="Validate parser input", objective="Add input validation to src/feature.py.", refs=("src/feature.py",),
    mode=WRITE, write_scope=("src/feature.py",), planned=("Modify src/feature.py",),
)


def recorded_transport(body: str, usage_metadata=USAGE_METADATA) -> tuple:
    """A single-shot governed transport over ONE recorded generateContent
    envelope. Offline: the exchange never touches a network."""
    envelope = tr.generate_content_envelope((body,), usage_metadata=usage_metadata)
    exchange = tr.RecordedExchange([tr.HttpResult(status=200, body=envelope, elapsed_ms=40)])
    return tr.GeminiApiTransport(exchange, tr.ApiCredential(CREDENTIAL_TEXT)), exchange


def host_authorization(draft, policy, **kw) -> wof.HostAuthorization:
    fields = dict(
        authorization_id=f"wo-auth-{draft.draft_id}", objective_id=draft.objective_id, draft_id=draft.draft_id,
        draft_version=draft.version, draft_digest=wof.draft_digest(draft), policy_digest=wof.policy_digest(policy),
        baseline_sha=draft.baseline_sha, granted_by=DIRECTION, granted_at_utc="2026-12-02T08:30:00+00:00",
    )
    fields.update(kw)
    return wof.HostAuthorization(**fields)


def occupancy(*, complete=True, observed=None, ttl=300) -> ex.ExternalOccupancy:
    """Host-attested occupancy of one lane that does NOT use the shared
    admission root (it holds one cpu unit)."""
    observed = observed or _now() - timedelta(seconds=5)
    lanes = (ex.LaneOccupancy("lane-x", resources=(adm.ResourceDemand("cpu", 1),)),)
    return ex.ExternalOccupancy(observed_at_utc=observed.isoformat(),
                                valid_until_utc=(observed + timedelta(seconds=ttl)).isoformat(),
                                lanes=lanes, complete=complete)


def execution_grant(basis: ex.GrantBasis, admission, **kw) -> ex.ExecutionGrant:
    now, ident = _now(), admission.identity
    fields = dict(
        grant_id="grant-1", campaign_id=ident.campaign_id, node_id=ident.node_id, attempt=ident.attempt,
        route=basis.route or ex.ROUTE_SINGLE, submission_digest=basis.submission_digest or "0" * 64,
        baseline_sha=basis.baseline_sha or "0" * 40, admission_fingerprint=basis.admission_fingerprint or "0" * 64,
        inventory_fingerprint=basis.inventory_fingerprint or "0" * 64,
        budget_fingerprint=basis.budget_fingerprint or "0" * 64, granted_by=DIRECTION, source="HUMAN",
        granted_at_utc=(now - timedelta(seconds=5)).isoformat(), expires_at_utc=(now + timedelta(minutes=30)).isoformat(),
    )
    fields.update(kw)
    return ex.ExecutionGrant(**fields)


class Host:
    """Host fixture over one temporary base directory."""

    def __init__(self, base: Path, *, dag: bool = False):
        self.base, self.dag = base, dag
        self.stable = _make_repo(base, "stable")
        self.adm_root, self.gw_root = base / "adm", base / "gw"
        self.state_root, self.director_root, self.lease_root = base / "state", base / "director", base / "leases"
        self.factory_root, self.wo_dir = base / "factory", base / "wo"
        for path in (self.adm_root, self.gw_root, self.wo_dir):
            path.mkdir()
        if dag:
            self.git_root = _make_repo(base, "repo")
            self.baseline = _commit(self.git_root, {f"src/{n}.py": data for n, data in NODE_SOURCES.items()})
            self.worktrees = {}
            for node, *_ in DAG_NODES:
                path = base / f"wt-{node}"
                _git(self.git_root, "worktree", "add", "-q", "-b", f"wof05c-{node}", str(path))
                self.worktrees[node] = path
            projects = tuple(adm.ProjectRoot(f"wt-{n}", str(p), cf.LINK_NONE) for n, p in self.worktrees.items())
            slots = 3
        else:
            self.git_root = _make_repo(base, "target")
            self.baseline = _commit(self.git_root, {"src/feature.py": FEATURE_SOURCE})
            projects = (adm.ProjectRoot("target", str(self.git_root), cf.LINK_NONE),)
            slots = 2
        self.inventory = adm.AdmissionInventory(
            resources=(adm.ResourceCapacity("cpu", 4),), providers=(adm.ProviderQuota("fake", slots),),
            projects=projects,
        )
        assert adm.initialize_state(self.adm_root, self.inventory).outcome == adm.INITIALIZED
        assert ex.initialize_gateway_root(self.gw_root) == (ex.INITIALIZED, ())
        self.calls, self.run_ids, self.failing = [], {}, set()

    # -- native services ----------------------------------------------------

    def executor(self, request) -> runner.WorkOrderResult:
        """The Director's documented executor seam: a synthetic result with a
        fresh run id, recorded so the test can find it in native evidence."""
        run_id = f"run-{uuid.uuid4().hex[:10]}"
        self.calls.append(request.worker_id)
        self.run_ids[request.worker_id] = run_id
        if request.worker_id in self.failing:
            return runner.WorkOrderResult(state=RS.WORK_FAILED, exit_code=runner.EXIT_CODES.get(RS.WORK_FAILED, 1),
                                          run_id=run_id, evidence_dir=None, work_status="FAILED")
        return runner.WorkOrderResult(state=RS.SUCCESS, exit_code=0, run_id=run_id, evidence_dir=None,
                                      work_status="SUCCESS")

    def director(self) -> fd.FabricDirectorService:
        return fd.FabricDirectorService(
            state_root=self.state_root, director_root=self.director_root, factory_root=self.factory_root,
            self_worktree=self.stable, registered_providers=KNOWN, provider_resolver=_resolver,
            executor=self.executor,
            pipeline_runner_options={"poll_seconds": 0.01, "heartbeat_interval_seconds": None,
                                     "lease_root": self.lease_root},
        )

    def gateway_config(self) -> ex.GatewayConfig:
        return ex.GatewayConfig(admission_root=str(self.adm_root), gateway_root=str(self.gw_root),
                                inventory=self.inventory, enabled=True)

    def integration(self, *, enabled=True, director=None, participating=None) -> wi.WofIntegration:
        config = wi.IntegrationConfig(gateway=self.gateway_config(),
                                      participating_roots=participating or (str(self.adm_root),), enabled=enabled)
        return wi.WofIntegration(config, director if director is not None else self.director())

    # -- host data ------------------------------------------------------------

    def commit(self, files: dict, message: str = "move") -> str:
        return _commit(self.git_root, files, message)

    def objective(self, *, baseline=None, text=OBJECTIVE_TEXT) -> wi.AuthorizedObjective:
        return wi.AuthorizedObjective(objective_id=OBJECTIVE, objective=text, project_id=PROJECT,
                                      baseline_sha=baseline or self.baseline, authorized_by=DIRECTION, source="HUMAN")

    def binding(self, *, commit=None, prefixes=("src",)) -> host.GitHostBinding:
        return host.GitHostBinding(project_id=PROJECT, repo_root=str(self.git_root), commit=commit or self.baseline,
                                   allowed_prefixes=prefixes)

    @staticmethod
    def context_request(request_id, paths, baseline) -> ctx.ContextRequest:
        refs = tuple(ctx.ContextRef(path=p, kind=ctx.classify_repository_ref(p)) for p in paths)
        return ctx.ContextRequest(objective_id=OBJECTIVE, request_id=request_id, project_id=PROJECT,
                                  baseline_sha=baseline, allowed_prefixes=("src",), refs=refs, max_total_bytes=65_536)

    @staticmethod
    def approve_export(binding, request) -> ctx.ExternalProjectionPolicy:
        """Host review step: assemble the verified Git context with the real
        engine and approve exporting exactly that package to Gemini."""
        result = host.assemble_git_context(request, host.open_git_source(binding))
        return ctx.ExternalProjectionPolicy(
            allow_external=True, destination=tr.GEMINI_DESTINATION, package_digest=result.package.package_digest,
            allowed_kinds=(ctx.KIND_CODE, ctx.KIND_TEST), max_total_bytes=65_536,
        )

    def single_policy(self) -> wof.HostExecutionPolicy:
        return wof.HostExecutionPolicy(
            worktree=str(self.git_root), provider="fake", mode=WRITE, authorized_scope=("src/feature.py",),
            completion_policy=runner.COMPLETION_POLICY_RUNNER_ACCEPTANCE, acceptance_commands=ACCEPTANCE,
            timeout_seconds=900,
        )

    def node_policy(self, node, mode, scope) -> wof.HostExecutionPolicy:
        return wof.HostExecutionPolicy(
            worktree=str(self.worktrees[node]), provider="fake", mode=mode, authorized_scope=scope,
            completion_policy=runner.COMPLETION_POLICY_RUNNER_ACCEPTANCE, acceptance_commands=ACCEPTANCE,
            timeout_seconds=900,
        )

    def propose(self, integration, *, request_id, draft_id, refs, policy, answer, objective=None, binding=None,
                usage_metadata=USAGE_METADATA, auth_overrides=None, **overrides) -> tuple:
        """One separately approved inference: its own context request,
        export approval, budget, inference authorization and transport."""
        objective = objective or self.objective()
        binding = binding or self.binding(commit=objective.baseline_sha)
        request = self.context_request(f"ctx-{request_id}", refs, objective.baseline_sha)
        projection_policy = self.approve_export(binding, request)
        inference_request = g.InferenceRequest(
            request_id=request_id, operation=g.OP_GENERATE_WO_DRAFT, objective_id=OBJECTIVE,
            objective=objective.objective, baseline_sha=objective.baseline_sha, host_policy=policy,
            target=g.InferenceTarget(g.GEMINI_PROVIDER_ID, MODEL), draft_id=draft_id,
            created_at_utc="2026-12-02T08:00:00+00:00",
        )
        inference_policy = tr.governed_policy()
        budget = tr.synthetic_budget(reserved_output_tokens=inference_policy.max_output_tokens)
        authorization = tr.InferenceAuthorization(
            authorization_id=f"iauth-{request_id}", request_id=request_id, operation=g.OP_GENERATE_WO_DRAFT,
            model_id=MODEL, destination=tr.GEMINI_DESTINATION, package_digest=projection_policy.package_digest,
            budget_request_fingerprint=bg.request_fingerprint(budget),
            max_output_tokens=inference_policy.max_output_tokens, max_context_bytes=65_536,
            timeout_seconds=inference_policy.timeout_seconds, granted=True,
        )
        if auth_overrides:
            authorization = dataclasses.replace(authorization, **auth_overrides)
        transport, exchange = recorded_transport(answer, usage_metadata)
        kwargs = dict(authorization=authorization, projection_policy=projection_policy, budget=budget,
                      transport=transport)
        kwargs.update(overrides)
        outcome = integration.propose(objective, binding, request, inference_request, inference_policy, **kwargs)
        return outcome, exchange

    def single_proposal(self, integration, **kw) -> tuple:
        policy = self.single_policy()
        kw.setdefault("answer", model_answer(SINGLE_DRAFT))
        kw.setdefault("request_id", "inf-single")
        kw.setdefault("draft_id", "wo-single")
        kw.setdefault("refs", ("src/feature.py",))
        outcome, exchange = self.propose(integration, policy=policy, **kw)
        return outcome, exchange, policy

    def execution_request(self, integration, submission, admission, *, budget=None, occ=None,
                          **grant_kw) -> ex.ExecutionRequest:
        """The execution grant is built from the gateway's own `evaluate`
        (the host reviews that basis) unless overridden field by field."""
        budget = budget if budget is not None else budget_fixture.request()
        basis = integration.gateway.evaluate(submission, admission, budget)
        return ex.ExecutionRequest(submission, admission, budget, occ or occupancy(),
                                   execution_grant(basis, admission, **grant_kw))

    def single_request(self, integration, proposal, policy, *, draft=None, auth=None, admission=None,
                       **kw) -> ex.ExecutionRequest:
        draft = draft or proposal.draft
        submission = ex.SingleSubmission(draft, policy, auth or host_authorization(draft, policy))
        admission = admission or self.single_admission()
        return self.execution_request(integration, submission, admission, **kw)

    @staticmethod
    def single_admission(*, cpu=1) -> adm.AdmissionRequest:
        return adm.AdmissionRequest(SINGLE_IDENTITY, resources=(adm.ResourceDemand("cpu", cpu),),
                                    providers=(adm.ProviderDemand("fake", 1),),
                                    writes=(adm.WriteClaim("target", "src"),))

    @staticmethod
    def dag_admission() -> adm.AdmissionRequest:
        return adm.AdmissionRequest(DAG_IDENTITY, resources=(adm.ResourceDemand("cpu", 3),),
                                    providers=(adm.ProviderDemand("fake", 3),), writes=(adm.WriteClaim("wt-a", "src"),))

    @staticmethod
    def composition_grant(integration, objective, proposals, request, **kw) -> tuple:
        """The host reviews `grant_basis` and grants exactly that."""
        basis = integration.grant_basis(objective, proposals, request)
        now, ident = _now(), request.admission.identity
        fields = dict(
            grant_id="cgrant-1", objective_id=OBJECTIVE, objective_digest=basis.objective_digest or "0" * 64,
            baseline_sha=basis.baseline_sha or "0" * 40, proposal_digests=basis.proposal_digests,
            work_order_sha256=basis.work_order_sha256, plan_fingerprint=basis.plan_fingerprint,
            projection_fingerprint=basis.projection_fingerprint,
            submission_digest=basis.submission_digest or "0" * 64, execution_grant_id=request.grant.grant_id,
            campaign_id=ident.campaign_id, node_id=ident.node_id, attempt=ident.attempt,
            admission_fingerprint=basis.admission_fingerprint or "0" * 64,
            budget_fingerprint=basis.budget_fingerprint or "0" * 64, permitted_write_scope=basis.write_scope,
            granted_by=DIRECTION, source="HUMAN", granted_at_utc=(now - timedelta(seconds=5)).isoformat(),
            expires_at_utc=(now + timedelta(minutes=30)).isoformat(),
        )
        fields.update(kw)
        return wi.CompositionGrant(**fields), basis

    def ready_single(self, integration) -> tuple:
        """(objective, proposal, policy, execution request, grant)."""
        outcome, _, policy = self.single_proposal(integration)
        assert outcome.stage == wi.STAGE_PROPOSAL_ACCEPTED, outcome.reasons
        objective = self.objective()
        request = self.single_request(integration, outcome.proposal, policy)
        grant, _ = self.composition_grant(integration, objective, (outcome.proposal,), request)
        return objective, outcome.proposal, policy, request, grant

    # -- DAG ------------------------------------------------------------------

    def dag_proposals(self, integration) -> tuple:
        """One separately approved context export + inference per node."""
        proposals, policies = {}, {}
        for node, mode, scope, _ in DAG_NODES:
            policy = self.node_policy(node, mode, scope)
            ref = f"src/{node}.py"
            answer = model_answer(draft_fields(
                title=f"Node {node}", objective=f"Objective of node {node}.", refs=(ref,), mode=mode,
                write_scope=scope, planned=tuple(f"Modify {p}" for p in scope),
            ))
            outcome, _ = self.propose(integration, request_id=f"inf-{node}", draft_id=f"wo-{node}", refs=(ref,),
                                      policy=policy, answer=answer)
            assert outcome.stage == wi.STAGE_PROPOSAL_ACCEPTED, (node, outcome.reasons)
            proposals[node], policies[node] = outcome.proposal, policy
        return proposals, policies

    def dag_submission(self, proposals, policies) -> tuple:
        """Host-owned DAG: dependencies, bindings, demands and the Work Order
        files are the host's; the drafts are the proposals' own."""
        materials, pnodes, bindings = [], [], []
        for node, mode, scope, deps in DAG_NODES:
            proposal, policy = proposals[node], policies[node]
            path = self.wo_dir / f"{node}.md"
            path.write_bytes(wof.render_work_order(proposal.draft, policy).encode("utf-8"))
            materials.append(dc.NodeMaterial(node_id=node, draft=proposal.draft, policy=policy,
                                             authorization=host_authorization(proposal.draft, policy),
                                             work_order_path=str(path)))
            pnodes.append(dc.ProposalNode(node_id=node, objective=f"Node {node}", depends_on=deps,
                                          draft_ref=wof.draft_identity(proposal.draft), mode=mode, write_scope=scope,
                                          read_refs=proposal.draft.context_refs))
            bindings.append(dc.HostWorktreeBinding(node_id=node, worktree=str(self.worktrees[node]), project_id=PROJECT,
                                                   head_sha=self.baseline, owner=CAMPAIGN, link_state=cf.LINK_NONE))
        demands = tuple(dc.NodeDemand(node, resources=(adm.ResourceDemand("cpu", 1),),
                                      providers=(adm.ProviderDemand("fake"),)) for node, *_ in DAG_NODES)
        proposal = dc.DagProposal(proposal_id=DAG_ID, objective_id=OBJECTIVE, baseline_sha=self.baseline,
                                  nodes=tuple(pnodes))
        context = dc.HostPlanningContext(
            campaign_id=CAMPAIGN, current_baseline_sha=self.baseline, allowed_roots=(str(self.base),),
            bindings=tuple(bindings), inventory=self.inventory, demands=demands,
            usage=adm.StateView(outcome=adm.OBSERVED, reasons=(), generation=0, resources=(("cpu", 0, 4),),
                                providers=(("fake", 0, 3),)),
        )
        materials = tuple(materials)
        plan = dc.plan_dag(proposal, context)
        projection = dc.project_dag(proposal, context, materials, expected_plan_fingerprint=plan.fingerprint,
                                    self_worktree=self.stable, registered_providers=KNOWN)
        return ex.DagSubmission(proposal, context, materials, plan.fingerprint, projection.fingerprint), plan, projection

    # -- observation --------------------------------------------------------

    @staticmethod
    def attestation(pipeline_id) -> ex.QuiescenceAttestation:
        return ex.QuiescenceAttestation(pipeline_id=pipeline_id, attested_by="host-ops", source="HOST",
                                        observed_at_utc=_now().isoformat(), no_live_processes=True,
                                        leases_released=True)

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

    def worker_run_id(self, pipeline_id, worker_id):
        """The run id the native Runner recorded for the worker's last
        attempt (its own durable result.json)."""
        path = self.state_root / pipeline_id / "workers" / worker_id / "result.json"
        return json.loads(path.read_text(encoding="utf-8"))["attempts"][-1]["run_id"]

    def fabric_snapshot(self) -> dict:
        """Every file under the Fabric roots except OS lock files (whose
        diagnostic bytes change on every acquisition)."""
        snapshot = {}
        for root in (self.adm_root, self.gw_root, self.state_root, self.director_root, self.lease_root,
                     self.factory_root, self.wo_dir):
            if not root.exists():
                continue
            for dirpath, _, filenames in os.walk(root):
                for name in filenames:
                    if name == ex.LOCK_FILENAME:
                        continue
                    path = Path(dirpath) / name
                    snapshot[str(path.relative_to(self.base))] = hashlib.sha256(path.read_bytes()).hexdigest()
        return snapshot


class _Case(unittest.TestCase):
    DAG = False

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="wof05c-")
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(os.path.realpath(self._tmp.name))
        self.host = Host(self.base, dag=self.DAG)
        for patcher in tripwires():
            patcher.start()
            self.addCleanup(patcher.stop)

    def assertNothingHappened(self, before: dict):
        self.assertEqual(self.host.fabric_snapshot(), before)
        self.assertEqual(self.host.calls, [])
        self.assertEqual(self.host.director_runs(), [])
        self.assertEqual(self.host.active(), ())

    def assertZeroAuthority(self, result):
        self.assertFalse(result.authorizes_execution or result.exactly_once_guaranteed
                         or result.global_exclusion_claimed or result.globally_activated or result.promoted
                         or result.live_transport_used)

    def assertRefused(self, result, *codes):
        self.assertEqual(result.stage, wi.STAGE_REFUSED, result.reasons)
        for code in codes:
            self.assertIn(code, result.reasons)
        # Refused here: the gateway was never asked to act.
        self.assertIsNone(getattr(result, "gateway", None))


# ---------------------------------------------------------------------------
# Single Work Order
# ---------------------------------------------------------------------------

class SingleJourneyTest(_Case):
    def test_full_single_journey_from_git_context_to_native_evidence_and_usage(self):
        h = self.host
        svc = h.director()
        integration = h.integration(director=svc)
        before_tree = _git(h.git_root, "status", "--porcelain").stdout
        outcome, exchange, policy = h.single_proposal(integration)

        self.assertEqual(outcome.stage, wi.STAGE_PROPOSAL_ACCEPTED, outcome.reasons)
        proposal = outcome.proposal
        self.assertTrue(wi.proposal_intact(proposal))
        self.assertFalse(proposal.authorizes_execution or outcome.governed.authorizes_execution)
        # Exactly one recorded offline exchange, carrying the verified Git blob.
        self.assertEqual((len(exchange.requests), outcome.http_requests), (1, 1))
        self.assertFalse(outcome.governed.live_exchange)
        prompt = json.loads(exchange.requests[0].body)["contents"][0]["parts"][0]["text"]
        # The verified blob, byte for byte (terminal newline kept), between its markers.
        self.assertIn(f"src/feature.py>>>\n{FEATURE_SOURCE.decode('utf-8')}\n{g.DATA_DELIMITER}-END context[0]>>>",
                      prompt)
        self.assertEqual(proposal.exported_paths, ("src/feature.py",))
        self.assertEqual(proposal.projection_sha256, outcome.governed.projection_sha256)
        self.assertEqual((proposal.draft.provenance.source, proposal.draft.provenance.generator),
                         ("AI_INFERENCE", g.GEMINI_PROVIDER_ID))
        self.assertEqual((proposal.usage_status, proposal.billing_status), (g.USAGE_KNOWN, tr.BILLING_UNKNOWN_NOT_CLAIMED))
        self.assertEqual((h.active(), h.director_runs(), h.calls), ((), [], []))

        objective = h.objective()
        request = h.single_request(integration, proposal, policy)
        grant, basis = h.composition_grant(integration, objective, (proposal,), request)
        self.assertEqual(basis.reasons, ())
        self.assertEqual(basis.proposal_digests, (("wo-single", proposal.proposal_digest),))
        result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)

        self.assertEqual(result.stage, wi.STAGE_TERMINAL, result.reasons)
        self.assertEqual((result.gateway_outcome, result.route, result.worker_ids),
                         (ex.RUN_RETURNED, ex.ROUTE_SINGLE, ("w1",)))
        self.assertEqual(h.calls, ["w1"])
        self.assertEqual(h.director_runs(), [result.pipeline_id])
        # Native truth, unchanged, and the run id the synthetic execution produced.
        summary = result.gateway.native.summary
        self.assertEqual(summary, svc.result(result.pipeline_id))
        self.assertEqual(summary.worker_state, "SUCCESS")
        self.assertEqual(h.worker_run_id(result.pipeline_id, "w1"), h.run_ids["w1"])
        self.assertEqual(result.proposal_digests, (("wo-single", proposal.proposal_digest),))
        self.assertTrue(result.reservation_retained)
        self.assertEqual(h.active(), ((CAMPAIGN, "wo-single", 1),))
        self.assertZeroAuthority(result)

        eid = ex.execution_id_for(result.pipeline_id, "w1")
        intake = integration.accept_usage(SINGLE_IDENTITY, "w1", usage.unknown_receipt(eid, 1, "fake"))
        self.assertEqual((intake.outcome, intake.status, intake.quantities), (ex.ACCEPTED, ex.USAGE_UNKNOWN, ()))
        released = integration.release(SINGLE_IDENTITY, TOKEN, h.attestation(result.pipeline_id))
        self.assertEqual((released.gateway_outcome, released.stage), (ex.RELEASED, wi.STAGE_TERMINAL))
        self.assertEqual(h.active(), ())
        # Nothing was applied to the project worktree.
        self.assertEqual(_git(h.git_root, "status", "--porcelain").stdout, before_tree)


class PreviewAndInferenceBoundaryTest(_Case):
    def test_default_disabled_previews_without_export_reservation_or_submission(self):
        h = self.host
        self.assertFalse(wi.IntegrationConfig(h.gateway_config(), (str(h.adm_root),)).enabled)
        disabled = h.integration(enabled=False)
        refused, exchange, _ = h.single_proposal(disabled)
        self.assertRefused(refused, wi.INTEGRATION_DISABLED)
        self.assertIsNone(refused.proposal)
        self.assertEqual((len(exchange.requests), refused.http_requests), (0, 0))

        # A proposal accepted earlier stays previewable while disabled.
        objective, proposal, policy, request, grant = h.ready_single(h.integration())
        preview = disabled.preview_single(proposal, policy)
        self.assertFalse(preview.authorized or preview.submitted or preview.executed or preview.execution_permit)
        self.assertEqual(preview.identity.draft_digest, proposal.draft_digest)
        self.assertEqual(disabled.grant_basis(objective, (proposal,), request).proposal_digests,
                         grant.proposal_digests)
        before = h.fabric_snapshot()
        result = disabled.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        self.assertRefused(result, wi.INTEGRATION_DISABLED)
        self.assertNothingHappened(before)

    def test_inference_requires_a_matching_inference_authorization_and_export_approval(self):
        h = self.host
        integration = h.integration()
        cases = (
            (dict(authorization=None), "inference:AUTHORIZATION_MISSING"),
            (dict(auth_overrides=dict(request_id="inf-other")), "inference:AUTHORIZATION_REQUEST_MISMATCH"),
            (dict(auth_overrides=dict(granted=False)), "inference:AUTHORIZATION_NOT_GRANTED"),
            (dict(auth_overrides=dict(package_digest="0" * 64)), "inference:AUTHORIZATION_PACKAGE_MISMATCH"),
            (dict(auth_overrides=dict(model_id="gemini-other")), "inference:AUTHORIZATION_MODEL_MISMATCH"),
        )
        for overrides, code in cases:
            with self.subTest(code=code):
                outcome, exchange, _ = h.single_proposal(integration, **overrides)
                self.assertRefused(outcome, wi.INFERENCE_BLOCKED, code)
                self.assertEqual((len(exchange.requests), outcome.http_requests), (0, 0))
        outcome, exchange, _ = h.single_proposal(integration, projection_policy=None)
        self.assertRefused(outcome, wi.EXPORT_NOT_AUTHORIZED)
        self.assertEqual(len(exchange.requests), 0)
        outcome, exchange, _ = h.single_proposal(integration)
        self.assertEqual((outcome.stage, len(exchange.requests)), (wi.STAGE_PROPOSAL_ACCEPTED, 1))
        self.assertEqual((h.active(), h.calls, h.director_runs()), ((), [], []))

    def test_inference_success_never_authorizes_execution(self):
        h = self.host
        integration = h.integration()
        objective, proposal, policy, request, _ = h.ready_single(integration)
        self.assertFalse(proposal.authorizes_execution)
        before = h.fabric_snapshot()
        self.assertRefused(integration.dispatch(objective, h.binding(), (proposal,), None, request, TOKEN),
                           wi.GRANT_REQUIRED)
        self.assertRefused(integration.dispatch(objective, h.binding(), (proposal,), "approved", request, TOKEN),
                           wi.GRANT_INVALID)
        # Without a host Work Order authorization there is no native spec at all.
        basis = integration.gateway.evaluate(ex.SingleSubmission(proposal.draft, policy, None), request.admission,
                                             request.budget)
        self.assertIsNone(basis.submission_digest)
        self.assertIn(ex.WOF_AUTHORITY_REFUSED, basis.reasons)
        self.assertNothingHappened(before)

    def test_missing_host_fields_are_never_filled_from_model_output(self):
        h = self.host
        integration = h.integration()
        host_owned = dict(SINGLE_DRAFT, draft_id="wo-chosen-by-model")
        incomplete = {k: v for k, v in SINGLE_DRAFT.items() if k != "write_scope"}
        authority = dict(SINGLE_DRAFT, provider="fake")
        cases = (
            (model_answer(host_owned), "inference:" + g.OUTPUT_HOST_CONFLICT),
            (model_answer(incomplete), "inference:" + g.OUTPUT_SCHEMA_INVALID),
            (model_answer(authority), "inference:" + g.OUTPUT_AUTHORITY_REFUSED),
            (model_answer(None, ("Which parser should be validated?",)), "inference:" + g.DRAFT_NEEDS_CLARIFICATION),
        )
        for answer, code in cases:
            with self.subTest(code=code):
                outcome, exchange, _ = h.single_proposal(integration, answer=answer)
                self.assertRefused(outcome, wi.INFERENCE_NO_VALID_DRAFT, code)
                self.assertIsNone(outcome.proposal)
                self.assertEqual(len(exchange.requests), 1)
        self.assertEqual((h.active(), h.calls), ((), []))


class RefusalBeforeSideEffectTest(_Case):
    def test_stale_baseline_binding_and_changed_context_are_refused(self):
        h = self.host
        integration = h.integration()
        objective, proposal, _, request, grant = h.ready_single(integration)
        before = h.fabric_snapshot()
        moved = h.commit({"src/feature.py": b"def parse(value):\n    return value\n"})

        result = integration.dispatch(h.objective(baseline=moved), h.binding(commit=moved), (proposal,), grant,
                                      request, TOKEN)
        self.assertRefused(result, wi.BASELINE_STALE, wi.OBJECTIVE_MISMATCH)
        self.assertRefused(integration.dispatch(objective, h.binding(commit=moved), (proposal,), grant, request, TOKEN),
                           wi.BASELINE_STALE)
        self.assertRefused(integration.dispatch(objective, h.binding(prefixes=("src", "tests")), (proposal,), grant,
                                                request, TOKEN), wi.CONTEXT_STALE)
        # The repository became a promisor after the proposal: the fresh Git
        # verification fails closed instead of trusting the earlier result.
        _git(h.git_root, "config", "remote.origin.promisor", "true")
        result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        self.assertRefused(result, wi.CONTEXT_CHANGED, "context:" + host.PROMISOR_REPOSITORY)
        self.assertNothingHappened(before)

    def test_grant_digest_scope_budget_resources_and_authority_mismatches_are_refused(self):
        h = self.host
        integration = h.integration()
        objective, proposal, _, request, grant = h.ready_single(integration)
        now = _now()
        variants = (
            (dict(proposal_digests=(("wo-single", "0" * 64),)), wi.GRANT_PROPOSAL_MISMATCH),
            (dict(work_order_sha256=(("wo-single", "0" * 64),)), wi.GRANT_WORK_ORDER_MISMATCH),
            (dict(submission_digest="f" * 64), wi.GRANT_SUBMISSION_MISMATCH),
            (dict(execution_grant_id="grant-other"), wi.GRANT_EXECUTION_GRANT_MISMATCH),
            (dict(permitted_write_scope=("docs",)), wi.GRANT_SCOPE_EXCEEDED),
            (dict(budget_fingerprint="0" * 64), wi.GRANT_BUDGET_MISMATCH),
            (dict(admission_fingerprint="e" * 64), wi.GRANT_RESOURCES_MISMATCH),
            (dict(node_id="another-node"), wi.GRANT_IDENTITY_MISMATCH),
            (dict(baseline_sha="a" * 40), wi.GRANT_BASELINE_MISMATCH),
            (dict(objective_digest="b" * 64), wi.GRANT_OBJECTIVE_MISMATCH),
            (dict(source="AI_INFERENCE"), wi.GRANT_MODEL_AUTHORITY_REFUSED),
            (dict(granted_by=g.GEMINI_PROVIDER_ID), wi.GRANT_SELF_APPROVAL_REFUSED),
            (dict(granted_at_utc=(now - timedelta(hours=2)).isoformat(),
                  expires_at_utc=(now - timedelta(hours=1)).isoformat()), wi.GRANT_EXPIRED),
        )
        before = h.fabric_snapshot()
        for change, code in variants:
            with self.subTest(code=code):
                result = integration.dispatch(objective, h.binding(), (proposal,),
                                              dataclasses.replace(grant, **change), request, TOKEN)
                self.assertRefused(result, code)
        # More resources than granted, under the same grant.
        larger = dataclasses.replace(request, admission=h.single_admission(cpu=2))
        self.assertRefused(integration.dispatch(objective, h.binding(), (proposal,), grant, larger, TOKEN),
                           wi.GRANT_RESOURCES_MISMATCH)
        self.assertNothingHappened(before)
        # The exact grant is accepted: the refusals above were specific.
        result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        self.assertEqual(result.stage, wi.STAGE_TERMINAL, result.reasons)

    def test_changed_tampered_or_ambiguous_work_order_material_is_refused(self):
        h = self.host
        integration = h.integration()
        objective, proposal, policy, request, grant = h.ready_single(integration)
        extra, _ = h.propose(integration, request_id="inf-extra", draft_id="wo-extra", refs=("src/feature.py",),
                             policy=policy, answer=model_answer(SINGLE_DRAFT))
        self.assertEqual(extra.stage, wi.STAGE_PROPOSAL_ACCEPTED, extra.reasons)
        before = h.fabric_snapshot()

        revised = wof.revise_draft(proposal.draft, objective="Add strict input validation to src/feature.py.")
        changed = h.single_request(integration, proposal, policy, draft=revised)
        self.assertRefused(integration.dispatch(objective, h.binding(), (proposal,), grant, changed, TOKEN),
                           wi.DRAFT_NOT_FROM_PROPOSAL)
        for tampered in (dataclasses.replace(proposal, draft=revised),
                         dataclasses.replace(proposal, projection_sha256="0" * 64)):
            self.assertRefused(integration.dispatch(objective, h.binding(), (tampered,), grant, request, TOKEN),
                               wi.PROPOSAL_NOT_INTACT)
        other_policy = dataclasses.replace(policy, acceptance_commands=("python -m pytest -q scripts",))
        repoliced = h.single_request(integration, proposal, other_policy)
        self.assertRefused(integration.dispatch(objective, h.binding(), (proposal,), grant, repoliced, TOKEN),
                           wi.POLICY_NOT_PROPOSED)
        self.assertRefused(integration.dispatch(objective, h.binding(), (proposal, proposal), grant, request, TOKEN),
                           wi.PROPOSAL_DUPLICATE)
        self.assertRefused(integration.dispatch(objective, h.binding(), (proposal, extra.proposal), grant, request,
                                                TOKEN), wi.PROPOSAL_UNUSED)
        self.assertNothingHappened(before)

    def test_sensitive_context_and_objective_block_before_any_export(self):
        h = self.host
        integration = h.integration()
        secret = "sk-" + "q7" * 12
        head = h.commit({"src/settings.py": f'API_PREFIX = "{secret}"\n'.encode("utf-8")}, "settings")
        policy = h.single_policy()

        outcome, exchange = h.propose(integration, request_id="inf-secret", draft_id="wo-secret",
                                      refs=("src/settings.py",), policy=policy, answer=model_answer(SINGLE_DRAFT),
                                      objective=h.objective(baseline=head))
        self.assertRefused(outcome, wi.CONTEXT_NOT_READY, "context:" + ctx.REQUIRED_NOT_COMPLETE)
        self.assertEqual(outcome.context_status, ctx.PACKAGE_BLOCKED)
        self.assertEqual(len(exchange.requests), 0)

        outcome, exchange = h.propose(integration, request_id="inf-env", draft_id="wo-env", refs=("src/.env",),
                                      policy=policy, answer=model_answer(SINGLE_DRAFT))
        self.assertRefused(outcome, wi.CONTEXT_NOT_READY)
        self.assertEqual(len(exchange.requests), 0)

        outcome, exchange, _ = h.single_proposal(integration, objective=h.objective(text=f"Rotate key {secret} now."))
        self.assertRefused(outcome, wi.INFERENCE_BLOCKED, "inference:INPUT_SECRET_SHAPED")
        self.assertEqual((len(exchange.requests), outcome.http_requests), (0, 0))
        self.assertNotIn(secret, repr(outcome.reasons))
        self.assertEqual((h.active(), h.calls), ((), []))

    def test_incomplete_or_stale_occupancy_and_undeclared_participants_are_refused(self):
        h = self.host
        integration = h.integration()
        objective, proposal, policy, _, _ = h.ready_single(integration)
        before = h.fabric_snapshot()
        for occ, code in ((occupancy(complete=False), ex.OCCUPANCY_INCOMPLETE),
                          (occupancy(observed=_now() - timedelta(hours=2)), ex.OCCUPANCY_STALE)):
            with self.subTest(code=code):
                request = h.single_request(integration, proposal, policy, occ=occ)
                grant, _ = h.composition_grant(integration, objective, (proposal,), request)
                result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
                self.assertEqual((result.stage, result.gateway_outcome), (wi.STAGE_NOT_SUBMITTED, ex.REFUSED))
                self.assertIn("gateway:" + code, result.reasons)
                self.assertFalse(result.reservation_retained)
        undeclared = h.integration(participating=(str(h.base / "elsewhere"),))
        request = h.single_request(undeclared, proposal, policy)
        grant, _ = h.composition_grant(undeclared, objective, (proposal,), request)
        self.assertRefused(undeclared.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN),
                           wi.ADMISSION_ROOT_NOT_PARTICIPATING)
        self.assertNothingHappened(before)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def faulty_git(token: str, exc: BaseException):
    """The real hardened transport, except for Git calls carrying `token`."""
    def transport(argv, *, env, stdin, timeout, max_output):
        if token in argv:
            raise exc
        return host.subprocess_transport(argv, env=env, stdin=stdin, timeout=timeout, max_output=max_output)
    return transport


class WorktreeIdentityTest(_Case):
    def test_moved_head_under_the_original_binding_is_refused_then_the_attested_head_dispatches(self):
        h = self.host
        integration = h.integration()
        objective, proposal, _, request, grant = h.ready_single(integration)
        before = h.fabric_snapshot()
        h.commit({"src/other.py": b"OTHER = 1\n"}, "moved head")
        host.open_git_source(h.binding())  # the original binding still verifies
        result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        self.assertRefused(result, wi.WORKTREE_NOT_VERIFIED, "worktree:" + host.WORKTREE_HEAD_MISMATCH)
        self.assertNothingHappened(before)
        _git(h.git_root, "reset", "-q", "--hard", h.baseline)
        result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        self.assertEqual(result.stage, wi.STAGE_TERMINAL, result.reasons)
        self.assertEqual(h.calls, ["w1"])

    def test_unrelated_repository_or_subdirectory_at_the_same_commit_is_refused(self):
        h = self.host
        integration = h.integration()
        # Inside the declared project root (ownership is known to the
        # gateway), checked out at the SAME commit, but another repository.
        nested = h.git_root / "vendor-clone"
        _git(h.git_root, "clone", "-q", "--no-hardlinks", str(h.git_root), str(nested))
        self.assertEqual(_git(nested, "rev-parse", "HEAD").stdout.strip(), h.baseline)
        objective = h.objective()
        for name, worktree, code in (("clone", nested, host.WORKTREE_FOREIGN_REPOSITORY),
                                     ("subdir", h.git_root / "src", host.WORKTREE_ROOT_MISMATCH)):
            with self.subTest(name=name):
                policy = dataclasses.replace(h.single_policy(), worktree=str(worktree))
                outcome, _ = h.propose(integration, request_id=f"inf-{name}", draft_id="wo-single",
                                       refs=("src/feature.py",), policy=policy, answer=model_answer(SINGLE_DRAFT))
                self.assertEqual(outcome.stage, wi.STAGE_PROPOSAL_ACCEPTED, outcome.reasons)
                request = h.single_request(integration, outcome.proposal, policy)
                grant, _ = h.composition_grant(integration, objective, (outcome.proposal,), request)
                before = h.fabric_snapshot()
                result = integration.dispatch(objective, h.binding(), (outcome.proposal,), grant, request, TOKEN)
                self.assertRefused(result, wi.WORKTREE_NOT_VERIFIED, "worktree:" + code)
                self.assertNothingHappened(before)

    def test_probe_faults_refuse_with_typed_codes_and_the_correct_path_dispatches(self):
        h = self.host
        integration = h.integration()
        objective, proposal, _, request, grant = h.ready_single(integration)
        before = h.fabric_snapshot()
        for token, exc, code in (("--verify", subprocess.TimeoutExpired("git", 1), host.GIT_TIMEOUT),
                                 ("--git-common-dir", RuntimeError("SYNTHETIC-STDERR-LEAK"), host.GIT_FAILED)):
            with self.subTest(code=code):
                result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN,
                                              git_transport=faulty_git(token, exc))
                self.assertRefused(result, wi.WORKTREE_NOT_VERIFIED, "worktree:" + code)
                self.assertNotIn("SYNTHETIC", repr(result.reasons))
        self.assertNothingHappened(before)
        calls = []

        def recording(argv, **kwargs):
            calls.append(tuple(argv))
            return host.subprocess_transport(argv, **kwargs)

        result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN,
                                      git_transport=recording)
        self.assertEqual(result.stage, wi.STAGE_TERMINAL, result.reasons)
        self.assertEqual(h.calls, ["w1"])
        head_probes = [argv for argv in calls if "--verify" in argv]
        self.assertEqual([argv[:3] for argv in head_probes], [("git", "-C", str(h.git_root))])


class ProvenanceBindingTest(_Case):
    def test_provenance_swap_cannot_reuse_an_existing_proposal_or_grant(self):
        h = self.host
        integration = h.integration()
        objective, proposal, policy, request, grant = h.ready_single(integration)
        before = h.fabric_snapshot()
        provenance = proposal.draft.provenance
        laundered = dataclasses.replace(proposal.draft, provenance=wof.DraftProvenance(source="HUMAN"))
        # WOF-01A material identity deliberately ignores provenance ...
        self.assertEqual(wof.draft_digest(laundered), proposal.draft_digest)
        # ... so the proposal binds it separately.
        tampered = dataclasses.replace(proposal, draft=laundered)
        self.assertFalse(wi.proposal_intact(tampered))
        for granted in (grant, dataclasses.replace(grant, granted_by=g.GEMINI_PROVIDER_ID)):
            self.assertRefused(integration.dispatch(objective, h.binding(), (tampered,), granted, request, TOKEN),
                               wi.PROPOSAL_NOT_INTACT)
        redigested = dataclasses.replace(tampered, proposal_digest=wi.proposal_digest(tampered))
        self.assertTrue(wi.proposal_intact(redigested))
        self.assertNotEqual(redigested.proposal_digest, proposal.proposal_digest)
        laundered_request = h.single_request(integration, redigested, policy)
        self.assertRefused(integration.dispatch(objective, h.binding(), (redigested,), grant, laundered_request,
                                                TOKEN), wi.GRANT_PROPOSAL_MISMATCH)
        # The submitted draft alone differs in provenance.
        for variant in (wof.DraftProvenance(source="HUMAN"), None,
                        dataclasses.replace(provenance, generator_model="other-model"),
                        dataclasses.replace(provenance, created_at_utc="2026-12-02T09:30:00+00:00")):
            with self.subTest(variant=variant):
                changed = h.single_request(integration, proposal, policy,
                                           draft=dataclasses.replace(proposal.draft, provenance=variant))
                self.assertRefused(integration.dispatch(objective, h.binding(), (proposal,), grant, changed, TOKEN),
                                   wi.DRAFT_PROVENANCE_MISMATCH)
        self.assertNothingHappened(before)
        # The self-approval guard still reads the (now bound) generator.
        self.assertRefused(integration.dispatch(objective, h.binding(), (proposal,),
                                                dataclasses.replace(grant, granted_by=g.GEMINI_PROVIDER_ID), request,
                                                TOKEN), wi.GRANT_SELF_APPROVAL_REFUSED)
        result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        self.assertEqual(result.stage, wi.STAGE_TERMINAL, result.reasons)


class RealSourceContextTest(_Case):
    def test_crlf_and_tab_indented_git_blob_is_exported_unchanged_with_coherent_digests(self):
        h = self.host
        integration = h.integration()
        _git(h.git_root, "config", "core.autocrlf", "false")
        source = b"def parse(value):\r\n\tif not value:\r\n\t\treturn None\r\n\treturn value.strip()\r\n"
        head = h.commit({"src/crlf.py": source}, "crlf source")
        objective, binding = h.objective(baseline=head), h.binding(commit=head)
        answer = model_answer(dict(SINGLE_DRAFT, context_refs=["src/crlf.py"]))
        outcome, exchange = h.propose(integration, request_id="inf-crlf", draft_id="wo-crlf", refs=("src/crlf.py",),
                                      policy=h.single_policy(), answer=answer, objective=objective)
        self.assertEqual(outcome.stage, wi.STAGE_PROPOSAL_ACCEPTED, outcome.reasons)
        self.assertEqual(len(exchange.requests), 1)
        text = source.decode("utf-8")
        prompt = json.loads(exchange.requests[0].body)["contents"][0]["parts"][0]["text"]
        self.assertIn(f"src/crlf.py>>>\n{text}\n{g.DATA_DELIMITER}-END context[0]>>>", prompt)
        # Git object -> package -> projection -> proposal digests agree.
        request = h.context_request("ctx-inf-crlf", ("src/crlf.py",), head)
        result = host.assemble_git_context(request, host.open_git_source(binding))
        (entry,), (record,) = result.package.entries, result.records
        self.assertEqual((entry.source_sha256, entry.included_sha256, entry.text), (_sha(source), _sha(source), text))
        self.assertEqual((record.outcome, record.sha256, record.size), (host.READ_VERIFIED, _sha(source), len(source)))
        projection = host.project_git_context_for_external(result, h.approve_export(binding, request))
        proposal = outcome.proposal
        self.assertEqual((proposal.context_result_digest, proposal.package_digest, proposal.projection_sha256),
                         (result.result_digest, result.package.package_digest, projection.text_sha256))

    def test_bare_cr_or_form_feed_blob_is_refused_before_any_outbound_request(self):
        h = self.host
        integration = h.integration()
        _git(h.git_root, "config", "core.autocrlf", "false")
        for name, data in (("bare_cr", b"x = 1\ry = 2\n"), ("form_feed", b"x = 1\n\x0c\ny = 2\n")):
            with self.subTest(name=name):
                path = f"src/{name}.py"
                head = h.commit({path: data}, name)
                outcome, exchange = h.propose(
                    integration, request_id=f"inf-{name}".replace("_", "-"), draft_id="wo-raw", refs=(path,),
                    policy=h.single_policy(), answer=model_answer(dict(SINGLE_DRAFT, context_refs=[path])),
                    objective=h.objective(baseline=head),
                )
                # WOF-02A accepts the blob; the WOF-03A source-text rule refuses it.
                self.assertEqual(outcome.context_status, ctx.PACKAGE_READY)
                self.assertRefused(outcome, wi.INFERENCE_BLOCKED, "inference:CONTEXT_INVALID")
                self.assertEqual((len(exchange.requests), outcome.http_requests), (0, 0))
        self.assertEqual((h.active(), h.calls), ((), []))


class GatewayDelegationTest(_Case):
    def test_repeated_dispatch_never_resubmits(self):
        h = self.host
        integration = h.integration()
        objective, proposal, _, request, grant = h.ready_single(integration)
        first = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        again = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        fresh = h.integration().dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        self.assertEqual(first.gateway_outcome, ex.RUN_RETURNED)
        for repeated in (again, fresh):
            self.assertEqual((repeated.gateway_outcome, repeated.pipeline_id), (ex.ALREADY_SUBMITTED, first.pipeline_id))
            self.assertIn("gateway:" + ex.ALREADY_DISPATCHED, repeated.reasons)
            self.assertEqual(repeated.stage, wi.STAGE_TERMINAL)
        self.assertEqual(h.calls, ["w1"])
        self.assertEqual(h.director_runs(), [first.pipeline_id])

    def test_conflicting_participant_and_insufficient_capacity_wait_without_dispatch(self):
        h = self.host
        integration = h.integration()
        objective, proposal, policy, request, grant = h.ready_single(integration)
        lane = adm.AdmissionRequest(adm.ReservationIdentity("campaign-other", "lane-y", 1),
                                    resources=(adm.ResourceDemand("cpu", 1),),
                                    writes=(adm.WriteClaim("target", "src/feature.py"),))
        self.assertEqual(adm.reserve(h.adm_root, h.inventory, lane, OTHER_TOKEN).outcome, adm.RESERVED)
        result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        self.assertEqual((result.stage, result.gateway_outcome), (wi.STAGE_NOT_SUBMITTED, ex.WAITING))
        self.assertIn("gateway:admission:" + adm.WRITE_PATH_CONFLICT, result.reasons)
        self.assertEqual(h.active(), (("campaign-other", "lane-y", 1),))
        self.assertEqual((h.calls, h.director_runs()), ([], []))

        self.assertEqual(adm.release(h.adm_root, h.inventory, lane.identity, OTHER_TOKEN).outcome, adm.RELEASED)
        # Four cpu units plus the attested external lane exceed the inventory.
        big = h.single_request(integration, proposal, policy, admission=h.single_admission(cpu=4))
        big_grant, _ = h.composition_grant(integration, objective, (proposal,), big)
        result = integration.dispatch(objective, h.binding(), (proposal,), big_grant, big, TOKEN)
        self.assertEqual((result.stage, result.gateway_outcome), (wi.STAGE_NOT_SUBMITTED, ex.WAITING))
        self.assertIn("gateway:" + ex.EXTERNAL_CAPACITY_EXHAUSTED, result.reasons)
        self.assertEqual((h.active(), h.calls, h.director_runs()), ((), [], []))

    def test_uncertain_run_retains_reservation_blocks_release_and_resubmission(self):
        h = self.host
        svc = h.director()
        integration = h.integration(director=svc)
        objective, proposal, _, request, grant = h.ready_single(integration)
        real_run = svc.run

        def run_then_lose_transport(handle):
            real_run(handle)
            raise RuntimeError("transport lost after the run")

        with mock.patch.object(svc, "run", side_effect=run_then_lose_transport):
            result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        self.assertEqual((result.stage, result.gateway_outcome), (wi.STAGE_UNCERTAIN, ex.RECONCILIATION_REQUIRED))
        self.assertIn("gateway:" + ex.RUN_RAISED, result.reasons)
        self.assertTrue(result.reservation_retained)
        self.assertEqual(h.calls, ["w1"])

        held = integration.release(SINGLE_IDENTITY, TOKEN)
        self.assertEqual(held.gateway_outcome, ex.RETAINED)
        self.assertIn("gateway:" + ex.QUIESCENCE_REQUIRED, held.reasons)
        self.assertEqual(h.active(), ((CAMPAIGN, "wo-single", 1),))
        again = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        self.assertEqual(again.gateway_outcome, ex.ALREADY_SUBMITTED)
        self.assertEqual(h.calls, ["w1"])
        observed = integration.reconcile(SINGLE_IDENTITY)
        self.assertEqual((observed.stage, observed.pipeline_id), (wi.STAGE_TERMINAL, result.pipeline_id))
        released = integration.release(SINGLE_IDENTITY, TOKEN, h.attestation(result.pipeline_id))
        self.assertEqual(released.gateway_outcome, ex.RELEASED)
        self.assertEqual(h.active(), ())

    def test_usage_receipts_link_to_native_workers_and_unknown_is_not_zero(self):
        h = self.host
        integration = h.integration()
        objective, proposal, policy, request, grant = h.ready_single(integration)
        inference_receipt = proposal.usage_receipts[0]
        self.assertEqual((inference_receipt.execution_id, inference_receipt.provider_id), ("inf-single", "gemini"))
        self.assertEqual((inference_receipt.tokens.input_tokens, inference_receipt.tokens.output_tokens), (900, 250))
        blind, _ = h.propose(integration, request_id="inf-blind", draft_id="wo-blind", refs=("src/feature.py",),
                             policy=policy, answer=model_answer(SINGLE_DRAFT), usage_metadata=None)
        self.assertEqual(blind.stage, wi.STAGE_PROPOSAL_ACCEPTED, blind.reasons)
        self.assertEqual((blind.proposal.usage_status, blind.proposal.billing_status),
                         (g.USAGE_UNKNOWN, tr.BILLING_UNKNOWN_NOT_CLAIMED))
        self.assertTrue(blind.proposal.usage_receipts[0].tokens.all_unknown)

        result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        self.assertEqual(result.stage, wi.STAGE_TERMINAL, result.reasons)
        eid = ex.execution_id_for(result.pipeline_id, "w1")
        unknown = integration.accept_usage(SINGLE_IDENTITY, "w1", usage.unknown_receipt(eid, 1, "fake"))
        self.assertEqual((unknown.status, unknown.quantities), (ex.USAGE_UNKNOWN, ()))
        self.assertFalse(unknown.counts_as_zero or unknown.implies_success)
        tokens = usage.TokenCounts(input_tokens=100, output_tokens=20, cache_creation_input_tokens=0,
                                   cache_read_input_tokens=0, input_semantics=usage.INPUT_EXCLUDES_CACHE)
        known = usage.AttemptUsageReceipt(execution_id=eid, attempt=1, provider_id="fake",
                                          source=usage.SOURCE_HOST_NORMALIZED, tokens=tokens)
        self.assertEqual(integration.accept_usage(SINGLE_IDENTITY, "w1", known).status, ex.USAGE_KNOWN)
        # Inference usage is never booked against the execution worker.
        self.assertEqual(integration.accept_usage(SINGLE_IDENTITY, "w1", inference_receipt).reasons,
                         (ex.USAGE_BINDING_MISMATCH,))
        self.assertEqual(h.records()[(CAMPAIGN, "wo-single", 1)].phase, ex.PHASE_RUN_RETURNED)

    def test_reconciliation_is_read_only(self):
        h = self.host
        integration = h.integration()
        objective, proposal, _, request, grant = h.ready_single(integration)
        result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        before = h.fabric_snapshot()
        for _ in range(2):
            observed = integration.reconcile(SINGLE_IDENTITY)
            self.assertEqual((observed.stage, observed.gateway_outcome, observed.pipeline_id),
                             (wi.STAGE_TERMINAL, ex.OBSERVED, result.pipeline_id))
            self.assertTrue(observed.reservation_retained)
        unknown = integration.reconcile(adm.ReservationIdentity(CAMPAIGN, "never", 1))
        self.assertIn("gateway:" + ex.RECORD_UNKNOWN, unknown.reasons)
        self.assertEqual(h.fabric_snapshot(), before)
        self.assertEqual(h.calls, ["w1"])

    def test_rollback_disables_dispatch_but_keeps_history_reservations_and_reconciliation(self):
        h = self.host
        integration = h.integration()
        objective, proposal, _, request, grant = h.ready_single(integration)
        result = integration.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN)
        rolled = integration.rolled_back()
        self.assertFalse(rolled.config.enabled)
        before = h.fabric_snapshot()

        self.assertRefused(rolled.dispatch(objective, h.binding(), (proposal,), grant, request, TOKEN),
                           wi.INTEGRATION_DISABLED)
        self.assertRefused(rolled.release(SINGLE_IDENTITY, TOKEN, h.attestation(result.pipeline_id)),
                           wi.INTEGRATION_DISABLED)
        refused, exchange, _ = h.single_proposal(rolled, request_id="inf-after-rollback", draft_id="wo-after")
        self.assertRefused(refused, wi.INTEGRATION_DISABLED)
        self.assertEqual(len(exchange.requests), 0)
        observed = rolled.reconcile(SINGLE_IDENTITY)
        self.assertEqual((observed.stage, observed.pipeline_id), (wi.STAGE_TERMINAL, result.pipeline_id))
        self.assertEqual(h.fabric_snapshot(), before)
        self.assertEqual(h.active(), ((CAMPAIGN, "wo-single", 1),))
        self.assertEqual(h.records()[(CAMPAIGN, "wo-single", 1)].pipeline_id, result.pipeline_id)
        self.assertEqual(h.calls, ["w1"])
        # The enabled host can still release under the gateway's own rules.
        released = integration.release(SINGLE_IDENTITY, TOKEN, h.attestation(result.pipeline_id))
        self.assertEqual(released.gateway_outcome, ex.RELEASED)


# ---------------------------------------------------------------------------
# DAG
# ---------------------------------------------------------------------------

class DagJourneyTest(_Case):
    DAG = True

    def prepared(self, integration) -> tuple:
        h = self.host
        proposals, policies = h.dag_proposals(integration)
        submission, plan, projection = h.dag_submission(proposals, policies)
        request = h.execution_request(integration, submission, h.dag_admission())
        objective = h.objective()
        ordered = tuple(proposals[node] for node, *_ in DAG_NODES)
        grant, basis = h.composition_grant(integration, objective, ordered, request)
        return objective, ordered, request, grant, basis, plan, projection

    def test_full_dag_journey_orders_dependencies_and_runs_the_independent_node(self):
        h = self.host
        svc = h.director()
        integration = h.integration(director=svc)
        objective, proposals, request, grant, basis, plan, projection = self.prepared(integration)
        trees = {node: _git(path, "status", "--porcelain").stdout for node, path in h.worktrees.items()}
        self.assertEqual((plan.route, plan.safety_status), (dc.ROUTE_DAG, dc.SAFETY_CLEAR))
        self.assertEqual(projection.status, dc.PROJECTION_COMPILED)
        self.assertEqual(set(plan.independent_pairs), {("a", "c"), ("b", "c")})
        # The edge a -> b orders execution only; it implies no code transfer.
        self.assertEqual([(f.code, f.node_id) for f in plan.advisories], [("DEPENDENCY_ORDER_ONLY", "b")])
        self.assertEqual(len(basis.proposal_digests), 3)
        self.assertEqual((basis.plan_fingerprint, basis.write_scope), (plan.fingerprint, ("src/a.py",)))
        self.assertEqual(len({p.inference_authorization_id for p in proposals}), 3)

        result = integration.dispatch(objective, h.binding(), proposals, grant, request, TOKEN)
        self.assertEqual(result.stage, wi.STAGE_TERMINAL, result.reasons)
        self.assertEqual((result.route, result.worker_ids), (ex.ROUTE_DAG, ("a", "b", "c")))
        self.assertEqual(sorted(h.calls), ["a", "b", "c"])
        self.assertLess(h.calls.index("a"), h.calls.index("b"))
        summary = result.gateway.native.summary
        self.assertEqual(summary, svc.result_blueprint(result.pipeline_id))
        self.assertEqual(summary.blueprint_pipeline_id, DAG_ID)
        for node in ("a", "b", "c"):
            self.assertEqual(h.worker_run_id(result.pipeline_id, node), h.run_ids[node])
        for node, path in h.worktrees.items():
            self.assertEqual((path / "src" / "a.py").read_bytes().replace(b"\r\n", b"\n"), NODE_SOURCES["a"])
            self.assertEqual(_git(path, "status", "--porcelain").stdout, trees[node])
        released = integration.release(DAG_IDENTITY, TOKEN, h.attestation(result.pipeline_id))
        self.assertEqual(released.gateway_outcome, ex.RELEASED)
        self.assertEqual(h.active(), ())

    def test_native_dag_partial_failure_is_reported_and_never_upgraded(self):
        h = self.host
        h.failing.add("a")
        integration = h.integration()
        objective, proposals, request, grant, *_ = self.prepared(integration)
        result = integration.dispatch(objective, h.binding(), proposals, grant, request, TOKEN)
        self.assertEqual((result.stage, result.gateway_outcome), (wi.STAGE_TERMINAL, ex.RUN_RETURNED))
        self.assertIn("a", h.calls)
        self.assertNotIn("b", h.calls)
        summary = result.gateway.native.summary
        self.assertNotEqual(result.native_status, "SUCCESS")
        self.assertEqual(result.native_status, summary.pipeline_status)
        self.assertNotEqual(summary.aggregate_status, "SUCCESS")
        self.assertNotEqual(summary.workers[0].worker_state, "SUCCESS")
        self.assertZeroAuthority(result)
        self.assertTrue(result.reservation_retained)
        self.assertEqual(h.active(), ((CAMPAIGN, DAG_ID, 1),))
        # The independent node really ran and succeeded (native record); the
        # dependent node was never dispatched; nothing was upgraded.
        workers = {w.worker_id: w for w in summary.workers}
        self.assertEqual(h.calls.count("c"), 1)
        self.assertEqual(workers["c"].worker_state, "SUCCESS")
        self.assertEqual(h.worker_run_id(result.pipeline_id, "c"), h.run_ids["c"])
        self.assertEqual(workers["b"].worker_state, "CANCELLED")
        self.assertNotIn("b", h.run_ids)
        self.assertNotEqual(workers["a"].worker_state, "SUCCESS")

    def test_changed_plan_or_projection_is_refused_without_new_native_submission(self):
        h = self.host
        integration = h.integration()
        objective, proposals, request, grant, *_ = self.prepared(integration)
        before = h.fabric_snapshot()
        for change in (dict(plan_fingerprint="0" * 64), dict(projection_fingerprint="0" * 64)):
            with self.subTest(change=sorted(change)):
                self.assertRefused(integration.dispatch(objective, h.binding(), proposals,
                                                        dataclasses.replace(grant, **change), request, TOKEN),
                                   wi.GRANT_PLAN_MISMATCH)
                replanned = dataclasses.replace(request, submission=dataclasses.replace(request.submission, **change))
                self.assertRefused(integration.dispatch(objective, h.binding(), proposals, grant, replanned, TOKEN),
                                   wi.GRANT_PLAN_MISMATCH)
        self.assertNothingHappened(before)

    def test_attested_binding_must_name_the_node_policy_worktree_project_and_bound_commit(self):
        # Altering an attested binding also changes the plan fingerprint (the
        # grant refuses first), so the composition check is exercised directly.
        h = self.host
        proposals, policies = h.dag_proposals(h.integration())
        submission, *_ = h.dag_submission(proposals, policies)
        check = wi.WofIntegration._worktree_reasons
        self.assertEqual(check(h.binding(), submission, None), [])
        bindings = submission.context.bindings
        for change in (dict(head_sha="0" * 40), dict(worktree=str(h.worktrees["c"])), dict(project_id="proj-other")):
            with self.subTest(change=sorted(change)):
                altered = (dataclasses.replace(bindings[0], **change),) + bindings[1:]
                forged = dataclasses.replace(submission,
                                             context=dataclasses.replace(submission.context, bindings=altered))
                self.assertEqual(check(h.binding(), forged, None), [wi.WORKTREE_ATTESTATION_MISMATCH])

    def test_one_node_head_moved_under_the_original_binding_is_refused_before_submission(self):
        h = self.host
        integration = h.integration()
        objective, proposals, request, grant, *_ = self.prepared(integration)
        before = h.fabric_snapshot()
        # Only node b's worktree moves; the context binding and the attested
        # HostWorktreeBinding (head_sha = baseline) are still the originals.
        _commit(h.worktrees["b"], {"src/b.py": b"def node_b(value):\n    return None\n"}, "moved b")
        host.open_git_source(h.binding())  # the original binding still verifies
        result = integration.dispatch(objective, h.binding(), proposals, grant, request, TOKEN)
        self.assertRefused(result, wi.WORKTREE_NOT_VERIFIED, "worktree:" + host.WORKTREE_HEAD_MISMATCH)
        self.assertNothingHappened(before)
        # Back at the attested head, the same grant dispatches all three nodes.
        _git(h.worktrees["b"], "reset", "-q", "--hard", h.baseline)
        result = integration.dispatch(objective, h.binding(), proposals, grant, request, TOKEN)
        self.assertEqual(result.stage, wi.STAGE_TERMINAL, result.reasons)
        self.assertEqual(sorted(h.calls), ["a", "b", "c"])


# ---------------------------------------------------------------------------
# Static guarantees
# ---------------------------------------------------------------------------

class StaticGuaranteesTest(unittest.TestCase):
    def test_no_live_transport_provider_registration_wiring_or_settable_authority(self):
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertFalse(imported & {"subprocess", "socket", "http", "ssl", "urllib", "requests", "multiprocessing"})
        source = MODULE_PATH.read_text(encoding="utf-8")
        for forbidden in ("StdlibHttpsExchange", "LIVE_HTTPS_ENABLED", "os.environ", "register("):
            self.assertNotIn(forbidden, source)
        self.assertIs(tr.LIVE_HTTPS_ENABLED, False)
        self.assertIs(g.LIVE_TRANSPORT_AVAILABLE, False)
        self.assertNotIn(g.GEMINI_PROVIDER_ID, rprov.registered_provider_ids())
        wired = [p for p in (REPO_ROOT / "scripts").rglob("*.py")
                 if p.resolve() != MODULE_PATH and "tests" not in p.parts
                 and "fabric_wof_integration" in p.read_text(encoding="utf-8", errors="replace")]
        self.assertEqual(wired, [])
        self.assertFalse(wi.IntegrationConfig(None, ()).enabled)
        with self.assertRaises(TypeError):
            wi.CompositionResult("DISPATCH", wi.STAGE_TERMINAL, authorizes_execution=True)
        result = wi.CompositionResult("DISPATCH", wi.STAGE_TERMINAL)
        with self.assertRaises(AttributeError):
            result.promoted = True


if __name__ == "__main__":
    unittest.main()
