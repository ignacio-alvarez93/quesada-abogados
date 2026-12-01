"""FAB-WOF-04A: DAG Composer over WOF drafts and the native DAG blueprint.

Every repository here is an ephemeral `git init` (the Runner tests'
`_make_repo`) plus real `git worktree add` worktrees under a temporary
directory; every Work Order file is rendered by `fabric_wof_contract` and
written by the TEST (host role) outside every worktree. Native refusals are
asserted by their native codes, and compiled plans are cross-checked with
`runner_pipeline.parse_manifest` itself. The only patches are tripwires that
fail if anything would execute, submit, reserve or write. Nothing is skipped.
"""

import ast
import builtins
import contextlib
import dataclasses
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from scripts.ai import claude_runner as runner
from scripts.ai import fabric_dag_blueprint as bp
from scripts.ai import fabric_director as fd
from scripts.ai import fabric_scheduler_conflicts as cf
from scripts.ai import fabric_wof_admission as adm
from scripts.ai import fabric_wof_contract as wof
from scripts.ai import fabric_wof_dag_composer as dc
from scripts.ai import runner_git
from scripts.ai import runner_pipeline as rp
from scripts.ai import runner_providers as rprov
from scripts.tests.test_runner_pipeline import KNOWN, _git, _make_repo

MODULE_PATH = Path(dc.__file__)
WRITE = rprov.MODE_WRITE
READ_ONLY = rprov.MODE_READ_ONLY
CAMPAIGN = "campaign-dag02"
OBJECTIVE = "obj-wof-04a"
PROPOSAL_ID = "dag-wof-04a"
ACCEPTANCE = ("python -m pytest -q",)
MUTATING_GIT_SUBCOMMANDS = {
    "add", "am", "branch", "checkout", "cherry-pick", "clean", "commit", "fetch", "gc", "init", "merge", "mv",
    "prune", "pull", "push", "rebase", "reset", "restore", "revert", "rm", "stash", "switch", "tag",
    "update-ref", "worktree",
}
# The only process the native compiler starts: `runner_pipeline.git_toplevel`
# -> `runner_git.run` -> `git -C <dir> <hardening> rev-parse --show-toplevel`
# (filter-free, so no preflight query), once per worker worktree and once for
# `default_self_worktree()` (this directory).
NATIVE_GIT_QUERY = ("rev-parse", "--show-toplevel")
NATIVE_SELF_QUERY_DIR = Path(rp.__file__).resolve().parent
OS_PROCESS_LAUNCHERS = tuple(name for name in (
    "system", "popen", "startfile", "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp",
    "spawnvpe", "posix_spawn", "posix_spawnp", "execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp",
    "execvpe", "fork", "forkpty",
) if hasattr(os, name))
_DEFAULT = object()


def native_git_query_guard(allowed_dirs, boom):
    """Returns check(cmd, kwargs): admits exactly the argv `runner_git` builds
    for NATIVE_GIT_QUERY on a directory in `allowed_dirs` (no shell, no
    executable/env/cwd override) and raises `boom` for anything else."""
    allowed = {Path(d).resolve() for d in allowed_dirs}

    def check(cmd, kwargs):
        if not isinstance(cmd, (list, tuple)) or kwargs.get("shell"):
            raise boom
        if any(kwargs.get(key) is not None for key in ("executable", "env", "cwd")):
            raise boom
        argv = [str(a) for a in cmd]
        if len(argv) < 3 or argv != runner_git.git_command(argv[2], list(NATIVE_GIT_QUERY)):
            raise boom
        if Path(argv[2]).resolve() not in allowed:
            raise boom
        return argv

    return check


@dataclasses.dataclass
class N:
    node_id: str
    worktree: str = "wt-a"
    mode: str = WRITE
    write_scope: tuple = ()
    read_refs: tuple = ()
    depends_on: tuple = ()
    requires: bool = False
    checkpoint: bool = True
    policy_scope: tuple = None


def codes(findings) -> set:
    return {f.code for f in findings}


def node_codes(findings, node_id) -> set:
    return {f.code for f in findings if f.node_id == node_id}


def _tree_snapshot(root: Path) -> dict:
    snapshot = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            path = Path(dirpath) / name
            stat = path.stat()
            snapshot[str(path.relative_to(root))] = (stat.st_size, stat.st_mtime_ns)
    return snapshot


class ComposerTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="wof04a-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        self.repo = _make_repo(self.root, "repo")
        self.baseline = _git(self.repo, "rev-parse", "HEAD").stdout.strip()
        self.trees = {"main": str(self.repo)}
        for name in ("wt-a", "wt-b"):
            path = self.root / name
            _git(self.repo, "worktree", "add", "-q", "-b", f"wof04a-{name}", str(path))
            self.trees[name] = str(path)
        self.wo_dir = self.root / "work-orders"
        self.wo_dir.mkdir()

    # -- host fixtures -----------------------------------------------------

    def draft_for(self, n: N) -> wof.WorkOrderDraft:
        write = n.mode == WRITE
        return wof.WorkOrderDraft(
            objective_id=OBJECTIVE, draft_id=f"wo-{n.node_id}", version=1, parent_digest=None,
            baseline_sha=self.baseline, title=f"Nodo {n.node_id}", objective=f"Objetivo del nodo {n.node_id}.",
            context_refs=n.read_refs, planned_changes=tuple(f"Modificar {p}" for p in n.write_scope),
            invariants=("No tocar archivos fuera del scope",), prohibitions=("No ejecutar comandos",),
            acceptance_criteria=("Las pruebas pasan",), evidence_required=("Diff acotado",), mode=n.mode,
            write_scope=n.write_scope,
            git_policy=wof.GIT_POLICY_RUNNER_CHECKPOINT_ON_SUCCESS if write and n.checkpoint
            else wof.GIT_POLICY_NO_GIT_MUTATION,
            provenance=wof.DraftProvenance(source="AI_INFERENCE", generator="inference-provider-a"),
        )

    def worktree_of(self, n: N) -> str:
        return self.trees.get(n.worktree, n.worktree)

    def policy_for(self, n: N) -> wof.HostExecutionPolicy:
        if n.mode == WRITE:
            return wof.HostExecutionPolicy(
                worktree=self.worktree_of(n), provider="fake", mode=WRITE,
                authorized_scope=n.policy_scope if n.policy_scope is not None else n.write_scope,
                completion_policy=runner.COMPLETION_POLICY_RUNNER_ACCEPTANCE, acceptance_commands=ACCEPTANCE,
                checkpoint_policy=runner.CHECKPOINT_POLICY_ON_SUCCESS if n.checkpoint else None, timeout_seconds=900,
            )
        return wof.HostExecutionPolicy(
            worktree=self.worktree_of(n), provider="fake", mode=READ_ONLY, authorized_scope=(),
            completion_policy=runner.COMPLETION_POLICY_RUNNER_ACCEPTANCE, acceptance_commands=ACCEPTANCE,
            timeout_seconds=600,
        )

    @staticmethod
    def auth_for(draft, policy, **overrides) -> wof.HostAuthorization:
        base = dict(
            authorization_id=f"auth-{draft.draft_id}", objective_id=draft.objective_id, draft_id=draft.draft_id,
            draft_version=draft.version, draft_digest=wof.draft_digest(draft), policy_digest=wof.policy_digest(policy),
            baseline_sha=draft.baseline_sha, granted_by="technical-direction",
            granted_at_utc="2026-11-30T18:00:00+00:00",
        )
        base.update(overrides)
        return wof.HostAuthorization(**base)

    @staticmethod
    def observed_usage(cpu_used=0, fake_used=0) -> adm.StateView:
        return adm.StateView(
            outcome=adm.OBSERVED, reasons=(), generation=1, resources=(("cpu", cpu_used, 8),),
            providers=(("fake", fake_used, 4),),
        )

    def build(self, nodes, *, transfers=(), authorize=True, owner=CAMPAIGN, link_state=cf.LINK_NONE,
              inventory=_DEFAULT, demands=_DEFAULT, usage=_DEFAULT, current_baseline=None, head=None):
        drafts, policies, materials, pnodes, bindings = {}, {}, [], [], []
        for n in nodes:
            draft, policy = self.draft_for(n), self.policy_for(n)
            drafts[n.node_id], policies[n.node_id] = draft, policy
            path = self.wo_dir / f"{n.node_id}.md"
            try:
                path.write_bytes(wof.render_work_order(draft, policy).encode("utf-8"))
            except wof.WofError:
                pass  # an unauthorizable draft has no Work Order to materialize
            authorized = authorize if isinstance(authorize, bool) else n.node_id in authorize
            materials.append(dc.NodeMaterial(
                node_id=n.node_id, draft=draft, policy=policy,
                authorization=self.auth_for(draft, policy) if authorized else None, work_order_path=str(path),
            ))
            pnodes.append(dc.ProposalNode(
                node_id=n.node_id, objective=f"Objetivo {n.node_id}", depends_on=tuple(n.depends_on),
                draft_ref=wof.draft_identity(draft), mode=n.mode, write_scope=n.write_scope, read_refs=n.read_refs,
                requires_upstream_artifacts=n.requires,
            ))
            bindings.append(dc.HostWorktreeBinding(
                node_id=n.node_id, worktree=self.worktree_of(n), project_id="proj", head_sha=head or self.baseline,
                owner=owner, link_state=link_state,
            ))
        if inventory is _DEFAULT:
            inventory = adm.AdmissionInventory(
                resources=(adm.ResourceCapacity("cpu", 8),), providers=(adm.ProviderQuota("fake", 4),),
            )
        if demands is _DEFAULT:
            demands = tuple(
                dc.NodeDemand(n.node_id, resources=(adm.ResourceDemand("cpu", 1),), providers=(adm.ProviderDemand("fake"),))
                for n in nodes
            )
        proposal = dc.DagProposal(
            proposal_id=PROPOSAL_ID, objective_id=OBJECTIVE, baseline_sha=self.baseline, nodes=tuple(pnodes),
        )
        context = dc.HostPlanningContext(
            campaign_id=CAMPAIGN, current_baseline_sha=current_baseline or self.baseline,
            allowed_roots=(str(self.root),), bindings=tuple(bindings), transfers=tuple(transfers),
            inventory=inventory, demands=demands, usage=self.observed_usage() if usage is _DEFAULT else usage,
        )
        return types.SimpleNamespace(
            proposal=proposal, context=context, materials=tuple(materials), drafts=drafts, policies=policies,
        )

    def project(self, bundle, *, plan=None, materials=None, **kwargs):
        plan = plan or dc.plan_dag(bundle.proposal, bundle.context)
        return plan, dc.project_dag(
            bundle.proposal, bundle.context, bundle.materials if materials is None else materials,
            expected_plan_fingerprint=plan.fingerprint, registered_providers=KNOWN, **kwargs,
        )

    def assert_not_compiled(self, projection):
        self.assertIsNone(projection.compilation)
        self.assertIsNone(projection.blueprint_plan)
        self.assertIsNone(projection.single_spec)
        self.assertFalse(projection.submitted or projection.executed or projection.execution_permit)

    def parallel_nodes(self):
        return [
            N("a", "wt-a", write_scope=("src/a.py",)),
            N("b", "wt-b", write_scope=("src/b.py",)),
            N("c", "main", mode=READ_ONLY, read_refs=("README.md",), depends_on=("a", "b")),
        ]


# ---------------------------------------------------------------------------
# Valid DAGs compiled natively
# ---------------------------------------------------------------------------

class NativeCompilationTests(ComposerTestBase):
    def test_parallel_dag_plans_and_compiles_through_native_parser(self):
        bundle = self.build(self.parallel_nodes())
        plan, projection = self.project(bundle)

        self.assertEqual((plan.plan_status, plan.route, plan.safety_status), (dc.PLAN_VALID, dc.ROUTE_DAG, dc.SAFETY_CLEAR))
        self.assertEqual(plan.independent_pairs, (("a", "b"),))
        self.assertEqual({n.node_id: n.ancestors for n in plan.nodes}, {"a": (), "b": (), "c": ("a", "b")})
        self.assertEqual(node_codes(plan.advisories, "c"), {"DEPENDENCY_ORDER_ONLY"})
        self.assertEqual(plan.capacity_status, dc.CAPACITY_NO_SATURATION_OBSERVED)
        self.assertFalse(plan.capacity_admitted or plan.authorizes_execution or plan.executed)
        self.assertTrue(dc.verify_dag_plan(plan))

        self.assertEqual(projection.status, dc.PROJECTION_COMPILED, projection.reasons)
        native = projection.blueprint_plan
        self.assertTrue(bp.verify_plan(native))
        self.assertFalse(native.executed or native.approved or native.execution_permit)
        self.assertEqual([(n.id, n.depends_on) for n in native.nodes], [("a", ()), ("b", ()), ("c", ("a", "b"))])
        self.assertEqual({n.dependency_policy for n in native.nodes}, {dc.NATIVE_DEPENDENCY_POLICY})
        self.assertEqual({n.allow_shell for n in native.nodes}, {False})

        # The same manifest JSON, parsed by the native parser directly.
        data = json.loads(native.manifest_json)
        reparsed = rp.parse_manifest(data, Path("unused"), self_worktree=None, registered_providers=KNOWN)
        self.assertEqual(reparsed.sha256, native.manifest_sha256)
        workers = {w.id: w for w in reparsed.workers}
        self.assertEqual(workers["a"].authorize_path, ["src/a.py"])
        self.assertEqual(workers["a"].checkpoint_policy, runner.CHECKPOINT_POLICY_ON_SUCCESS)
        self.assertEqual(workers["c"].mode, READ_ONLY)
        self.assertEqual(workers["c"].authorize_path, [])
        for worker in workers.values():
            self.assertEqual(worker.acceptance_commands, list(ACCEPTANCE))
            self.assertEqual(worker.completion_policy, runner.COMPLETION_POLICY_RUNNER_ACCEPTANCE)
            self.assertEqual(worker.worktree, bundle.policies[worker.id].worktree)
        for entry in data["workers"]:
            self.assertFalse(set(entry) & set(dc.UNSUPPORTED_V1_NODE_FIELDS) | {"dependency_policy", "priority"} & set(entry))

        for nid, material in zip("abc", bundle.materials):
            pin = hashlib.sha256(Path(material.work_order_path).read_bytes()).hexdigest()
            self.assertEqual(projection.compilation.manifest.work_order_sha256[nid], pin)
        lineage = dict(projection.lineage)
        self.assertEqual(json.loads(lineage["a"])["wof_authorization_id"], "auth-wo-a")
        self.assertEqual(json.loads(lineage["b"])["wof_draft_digest"], bundle.proposal.nodes[1].draft_ref.draft_digest)

    def test_dependency_chain_in_one_worktree_with_checkpoint_transfer_compiles(self):
        nodes = [
            N("a", write_scope=("src/a.py",)),
            N("b", write_scope=("src/b.py",), depends_on=("a",), requires=True),
            N("c", write_scope=("tests/test_b.py",), depends_on=("b",), requires=True),
        ]
        transfers = (
            dc.ArtifactTransfer("a", "b", dc.TRANSFER_SAME_WORKTREE_CHECKPOINT),
            dc.ArtifactTransfer("b", "c", dc.TRANSFER_SAME_WORKTREE_CHECKPOINT),
        )
        plan, projection = self.project(self.build(nodes, transfers=transfers))
        self.assertEqual(plan.safety_status, dc.SAFETY_CLEAR, plan.safety_findings)
        self.assertEqual(plan.independent_pairs, ())
        self.assertEqual(plan.nodes[2].ancestors, ("a", "b"))
        self.assertEqual(projection.status, dc.PROJECTION_COMPILED, projection.reasons)
        self.assertEqual([n.depends_on for n in projection.blueprint_plan.nodes], [(), ("a",), ("b",)])

    def test_native_maximum_of_64_nodes_compiles(self):
        self.assertEqual(dc.MAX_DAG_NODES, bp.MAX_BLUEPRINT_NODES)
        self.assertEqual(dc.MAX_DAG_NODES, 64)
        nodes = [N(f"n{i:02d}", "main", mode=READ_ONLY, read_refs=("README.md",)) for i in range(64)]
        plan, projection = self.project(self.build(nodes))
        self.assertEqual((plan.plan_status, plan.safety_status), (dc.PLAN_VALID, dc.SAFETY_CLEAR))
        self.assertEqual(projection.status, dc.PROJECTION_COMPILED, projection.reasons)
        self.assertEqual(len(projection.compilation.manifest.workers), 64)

    def test_more_than_native_maximum_is_refused_before_compilation(self):
        nodes = [N(f"n{i:02d}", "main", mode=READ_ONLY, read_refs=("README.md",)) for i in range(65)]
        bundle = self.build(nodes)
        plan = dc.plan_dag(bundle.proposal, bundle.context)
        self.assertEqual(codes(plan.plan_errors), {"TOO_MANY_NODES"})
        self.assertEqual(plan.route, dc.ROUTE_NONE)
        with mock.patch.object(bp, "compile_blueprint", side_effect=AssertionError("must not compile")):
            _, projection = self.project(bundle, plan=plan)
        self.assertEqual(projection.status, dc.PROJECTION_REFUSED)
        self.assertIn("PLAN_INVALID", codes(projection.reasons))
        self.assert_not_compiled(projection)

    def test_nonexistent_worktree_is_refused_natively_for_the_requested_path(self):
        missing = str(self.root / "missing-worktree")
        nodes = [N("a", write_scope=("src/a.py",)), N("b", missing, write_scope=("src/b.py",))]
        plan, projection = self.project(self.build(nodes))
        self.assertEqual(plan.safety_status, dc.SAFETY_CLEAR)  # lexical analysis cannot know; native parser does
        self.assertEqual(projection.status, dc.PROJECTION_NATIVE_REFUSED)
        native = [e for e in projection.native_errors if e.code == "INVALID_WORKTREE"]
        self.assertEqual([e.worker for e in native], ["b"])
        self.assertIn(missing, native[0].message)
        self.assert_not_compiled(projection)

    def test_work_order_inside_a_write_worktree_is_refused_natively(self):
        bundle = self.build([N("a", write_scope=("src/a.py",)), N("b", "wt-b", write_scope=("src/b.py",))])
        inside = Path(self.trees["wt-a"]) / "wo-b.md"
        inside.write_bytes(Path(bundle.materials[1].work_order_path).read_bytes())
        materials = (bundle.materials[0], dataclasses.replace(bundle.materials[1], work_order_path=str(inside)))
        _, projection = self.project(bundle, materials=materials)
        self.assertEqual(projection.status, dc.PROJECTION_NATIVE_REFUSED)
        self.assertIn("WORK_ORDER_INSIDE_WRITE_WORKTREE", {e.code for e in projection.native_errors})


# ---------------------------------------------------------------------------
# Graph structure
# ---------------------------------------------------------------------------

class StructureTests(ComposerTestBase):
    def refused_without_compiling(self, bundle, expected_code):
        plan = dc.plan_dag(bundle.proposal, bundle.context)
        self.assertEqual(plan.plan_status, dc.PLAN_INVALID)
        self.assertIn(expected_code, codes(plan.plan_errors))
        self.assertEqual((plan.route, plan.nodes, plan.safety_status), (dc.ROUTE_NONE, (), dc.SAFETY_NOT_EVALUATED))
        with mock.patch.object(bp, "compile_blueprint", side_effect=AssertionError("must not compile")):
            _, projection = self.project(bundle, plan=plan)
        self.assertEqual(projection.status, dc.PROJECTION_REFUSED)
        self.assertIn(expected_code, codes(projection.reasons))
        self.assert_not_compiled(projection)
        return plan

    def test_cycle_is_refused(self):
        bundle = self.build([
            N("a", write_scope=("src/a.py",), depends_on=("c",)),
            N("b", "wt-b", write_scope=("src/b.py",), depends_on=("a",)),
            N("c", "main", mode=READ_ONLY, depends_on=("b",)),
        ])
        plan = self.refused_without_compiling(bundle, "DEPENDENCY_CYCLE")
        self.assertIn("a, b, c", [f for f in plan.plan_errors if f.code == "DEPENDENCY_CYCLE"][0].message)

    def test_self_dependency_is_refused(self):
        bundle = self.build([N("a", write_scope=("src/a.py",), depends_on=("a",)), N("b", "wt-b", write_scope=("src/b.py",))])
        self.refused_without_compiling(bundle, "SELF_DEPENDENCY")

    def test_duplicate_node_ids_are_refused(self):
        bundle = self.build([N("a", write_scope=("src/a.py",)), N("b", "wt-b", write_scope=("src/b.py",))])
        dup = dataclasses.replace(bundle.proposal.nodes[1], node_id="a")
        bundle.proposal = dataclasses.replace(bundle.proposal, nodes=(bundle.proposal.nodes[0], dup))
        self.refused_without_compiling(bundle, "DUPLICATE_NODE_ID")

    def test_duplicate_draft_reference_is_refused(self):
        bundle = self.build([N("a", write_scope=("src/a.py",)), N("b", "wt-b", write_scope=("src/b.py",))])
        twin = dataclasses.replace(bundle.proposal.nodes[1], draft_ref=bundle.proposal.nodes[0].draft_ref)
        bundle.proposal = dataclasses.replace(bundle.proposal, nodes=(bundle.proposal.nodes[0], twin))
        self.refused_without_compiling(bundle, "DUPLICATE_DRAFT_REF")

    def test_unknown_dependency_is_refused(self):
        bundle = self.build([N("a", write_scope=("src/a.py",)), N("b", "wt-b", write_scope=("src/b.py",), depends_on=("ghost",))])
        self.refused_without_compiling(bundle, "UNKNOWN_DEPENDENCY")

    def test_list_sequences_and_artifacts_without_dependency_are_refused(self):
        bundle = self.build([N("a", write_scope=("src/a.py",), requires=True), N("b", "wt-b", write_scope=("src/b.py",))])
        self.refused_without_compiling(bundle, "ARTIFACTS_WITHOUT_DEPENDENCY")
        listed = dataclasses.replace(bundle.proposal.nodes[1], depends_on=["a"])
        bundle.proposal = dataclasses.replace(bundle.proposal, nodes=(bundle.proposal.nodes[0], listed))
        self.assertIn("NOT_IMMUTABLE", codes(dc.plan_dag(bundle.proposal).plan_errors))

    def test_empty_proposal_and_wrong_type_are_refused(self):
        bundle = self.build([N("a", write_scope=("src/a.py",))])
        empty = dataclasses.replace(bundle.proposal, nodes=())
        self.assertEqual(codes(dc.plan_dag(empty).plan_errors), {"NO_NODES"})
        self.assertEqual(codes(dc.plan_dag({"nodes": []}).plan_errors), {"PROPOSAL_INVALID_TYPE"})


# ---------------------------------------------------------------------------
# Single Work Order route
# ---------------------------------------------------------------------------

class SingleWorkOrderTests(ComposerTestBase):
    def test_single_node_routes_to_single_work_order_contract_not_a_dag(self):
        bundle = self.build([N("solo", write_scope=("src/app.py",))])
        with mock.patch.object(bp, "compile_blueprint", side_effect=AssertionError("single WO is not a DAG")):
            plan, projection = self.project(bundle)
        self.assertEqual((plan.route, plan.plan_status, plan.safety_status),
                         (dc.ROUTE_SINGLE_WORK_ORDER, dc.PLAN_VALID, dc.SAFETY_CLEAR))
        self.assertEqual(projection.status, dc.PROJECTION_SINGLE_WORK_ORDER_SPEC, projection.reasons)
        material = bundle.materials[0]
        expected = wof.project_authorized_spec(material.draft, material.policy, material.authorization)
        self.assertIs(type(projection.single_spec), fd.DirectorWorkOrderSpec)
        self.assertEqual(dataclasses.asdict(projection.single_spec), dataclasses.asdict(expected))
        self.assertIsNone(projection.compilation)
        self.assertIsNone(projection.blueprint_plan)
        self.assertFalse(projection.submitted or projection.executed or projection.execution_permit)

    def test_unauthorized_single_node_is_preview_only(self):
        bundle = self.build([N("solo", write_scope=("src/app.py",))], authorize=False)
        _, projection = self.project(bundle)
        self.assertEqual(projection.status, dc.PROJECTION_PREVIEW_ONLY)
        self.assertEqual(codes(projection.reasons), {"AUTHORIZATION_MISSING"})
        material = bundle.materials[0]
        self.assertEqual(dict(projection.previews)["solo"], wof.preview_work_order(material.draft, material.policy))
        self.assert_not_compiled(projection)


# ---------------------------------------------------------------------------
# Conflicts and isolation
# ---------------------------------------------------------------------------

class ConflictTests(ComposerTestBase):
    def blocked(self, nodes, **kwargs):
        bundle = self.build(nodes, **kwargs)
        plan = dc.plan_dag(bundle.proposal, bundle.context)
        self.assertEqual(plan.plan_status, dc.PLAN_VALID)
        self.assertEqual(plan.safety_status, dc.SAFETY_BLOCKED)
        with mock.patch.object(bp, "compile_blueprint", side_effect=AssertionError("must not compile")):
            _, projection = self.project(bundle, plan=plan)
        self.assertEqual(projection.status, dc.PROJECTION_REFUSED)
        self.assertIn("SAFETY_BLOCKED", codes(projection.reasons))
        self.assert_not_compiled(projection)
        return plan

    def test_concurrent_writers_in_one_worktree_conflict(self):
        plan = self.blocked([N("a", write_scope=("src/a.py",)), N("b", write_scope=("src/b.py",))])
        finding = [f for f in plan.safety_findings if f.code == "CONCURRENT_CONFLICT"]
        self.assertEqual(len(finding), 1)
        self.assertIn(cf.WORKTREE_WRITE_WRITE, finding[0].message)

    def test_writers_in_one_worktree_ordered_by_dependency_do_not_conflict(self):
        bundle = self.build([N("a", write_scope=("src/a.py",)), N("b", write_scope=("src/b.py",), depends_on=("a",))])
        self.assertEqual(dc.plan_dag(bundle.proposal, bundle.context).safety_status, dc.SAFETY_CLEAR)

    def test_concurrent_read_of_a_mutable_surface_conflicts_until_ordered(self):
        writer = N("w", write_scope=("src/app.py",))
        plan = self.blocked([writer, N("r", mode=READ_ONLY, read_refs=("src/app.py",))])
        message = [f for f in plan.safety_findings if f.code == "CONCURRENT_CONFLICT"][0].message
        self.assertIn(cf.PATH_OVERLAP_READ_WRITE, message)
        ordered = self.build([writer, N("r", mode=READ_ONLY, read_refs=("src/app.py",), depends_on=("w",))])
        self.assertEqual(dc.plan_dag(ordered.proposal, ordered.context).safety_status, dc.SAFETY_CLEAR)

    def test_ancestor_paths_of_one_project_in_different_worktrees_overlap_even_when_ordered(self):
        for depends in ((), ("a",)):
            plan = self.blocked([
                N("a", "wt-a", write_scope=("src",)), N("b", "wt-b", write_scope=("src/app.py",), depends_on=depends),
            ])
            self.assertEqual(codes(plan.safety_findings), {"PROJECT_WRITE_OVERLAP"})

    def test_glob_scope_is_keyed_by_its_literal_prefix(self):
        plan = self.blocked([
            N("a", "wt-a", write_scope=("src/*.py",)), N("b", "wt-b", write_scope=("src/app.py",)),
        ])
        self.assertIn("PROJECT_WRITE_OVERLAP", codes(plan.safety_findings))

    def test_unverified_links_make_isolation_unproven(self):
        plan = self.blocked(self.parallel_nodes(), link_state=cf.LINK_UNKNOWN)
        self.assertEqual({f.node_id for f in plan.safety_findings if f.code == "ISOLATION_UNPROVEN"}, {"a", "b", "c"})

    def test_paths_outside_allowed_roots_are_not_identified(self):
        bundle = self.build(self.parallel_nodes())
        bundle.context = dataclasses.replace(bundle.context, allowed_roots=(str(self.root / "elsewhere"),))
        plan = dc.plan_dag(bundle.proposal, bundle.context)
        self.assertEqual(plan.safety_status, dc.SAFETY_BLOCKED)
        self.assertIn(cf.PATH_OUTSIDE_ALLOWED_ROOTS,
                      " ".join(f.message for f in plan.safety_findings if f.code == "ISOLATION_UNPROVEN"))


# ---------------------------------------------------------------------------
# Artifact availability across dependencies
# ---------------------------------------------------------------------------

class ArtifactTransferTests(ComposerTestBase):
    def cross(self, transfers=()):
        nodes = [N("a", "wt-a", write_scope=("src/a.py",)),
                 N("b", "wt-b", write_scope=("src/b.py",), depends_on=("a",), requires=True)]
        return self.build(nodes, transfers=transfers)

    def test_cross_worktree_dependency_without_transfer_blocks_the_executable_plan(self):
        bundle = self.cross()
        plan, projection = self.project(bundle)
        self.assertEqual(plan.plan_status, dc.PLAN_VALID)  # the recommendation stands
        self.assertEqual(node_codes(plan.safety_findings, "b"), {"ARTIFACT_TRANSFER_UNPROVEN"})
        self.assertEqual(projection.status, dc.PROJECTION_REFUSED)
        self.assert_not_compiled(projection)

    def test_host_integration_has_no_native_step_and_blocks(self):
        plan = dc.plan_dag(*(lambda b: (b.proposal, b.context))(
            self.cross((dc.ArtifactTransfer("a", "b", dc.TRANSFER_HOST_INTEGRATION),))))
        self.assertEqual(codes(plan.safety_findings), {"EXECUTABLE_REQUIRES_HOST_INTEGRATION"})

    def test_same_worktree_mechanism_across_worktrees_is_invalid(self):
        bundle = self.cross((dc.ArtifactTransfer("a", "b", dc.TRANSFER_SAME_WORKTREE_CHECKPOINT),))
        self.assertEqual(codes(dc.plan_dag(bundle.proposal, bundle.context).safety_findings), {"TRANSFER_MECHANISM_INVALID"})

    def test_transfer_must_follow_a_declared_edge(self):
        bundle = self.cross((dc.ArtifactTransfer("b", "a", dc.TRANSFER_HOST_INTEGRATION),))
        self.assertIn("TRANSFER_EDGE_UNKNOWN", codes(dc.plan_dag(bundle.proposal, bundle.context).safety_findings))

    def test_same_worktree_transfer_requires_upstream_checkpoint(self):
        nodes = [N("a", write_scope=("src/a.py",), checkpoint=False),
                 N("b", write_scope=("src/b.py",), depends_on=("a",), requires=True)]
        bundle = self.build(nodes, transfers=(dc.ArtifactTransfer("a", "b", dc.TRANSFER_SAME_WORKTREE_CHECKPOINT),))
        plan, projection = self.project(bundle)
        self.assertEqual(plan.safety_status, dc.SAFETY_CLEAR)
        self.assertEqual(projection.status, dc.PROJECTION_REFUSED)
        self.assertEqual(codes(projection.reasons), {"TRANSFER_REQUIRES_CHECKPOINT"})
        self.assert_not_compiled(projection)


# ---------------------------------------------------------------------------
# Baseline, material changes and stale references
# ---------------------------------------------------------------------------

class MaterialChangeTests(ComposerTestBase):
    def test_changed_proposal_after_review_is_stale(self):
        bundle = self.build(self.parallel_nodes())
        reviewed = dc.plan_dag(bundle.proposal, bundle.context)
        edited = dataclasses.replace(bundle.proposal.nodes[0], objective="Objetivo cambiado")
        bundle.proposal = dataclasses.replace(bundle.proposal, nodes=(edited,) + bundle.proposal.nodes[1:])
        projection = dc.project_dag(bundle.proposal, bundle.context, bundle.materials,
                                    expected_plan_fingerprint=reviewed.fingerprint, registered_providers=KNOWN)
        self.assertEqual(codes(projection.reasons), {"PLAN_STALE"})
        self.assert_not_compiled(projection)

    def test_changed_host_binding_after_review_is_stale(self):
        bundle = self.build(self.parallel_nodes())
        reviewed = dc.plan_dag(bundle.proposal, bundle.context)
        moved = dataclasses.replace(bundle.context.bindings[0], worktree=self.trees["wt-b"])
        bundle.context = dataclasses.replace(bundle.context, bindings=(moved,) + bundle.context.bindings[1:])
        projection = dc.project_dag(bundle.proposal, bundle.context, bundle.materials,
                                    expected_plan_fingerprint=reviewed.fingerprint, registered_providers=KNOWN)
        self.assertEqual(codes(projection.reasons), {"PLAN_STALE"})

    def test_revised_draft_no_longer_matches_the_reference(self):
        bundle = self.build(self.parallel_nodes())
        old = bundle.materials[0]
        revised = wof.revise_draft(old.draft, title="Nodo a revisado")
        Path(old.work_order_path).write_bytes(wof.render_work_order(revised, old.policy).encode("utf-8"))
        material = dataclasses.replace(old, draft=revised, authorization=self.auth_for(revised, old.policy))
        _, projection = self.project(bundle, materials=(material,) + bundle.materials[1:])
        self.assertEqual(projection.status, dc.PROJECTION_REFUSED)
        self.assertEqual(node_codes(projection.reasons, "a"), {"DRAFT_REF_STALE"})
        self.assert_not_compiled(projection)

    def test_moved_baseline_and_worktree_head_block_safety(self):
        (self.repo / "next.txt").write_text("next\n", encoding="utf-8")
        _git(self.repo, "add", "next.txt")
        _git(self.repo, "commit", "-q", "-m", "next")
        moved = _git(self.repo, "rev-parse", "HEAD").stdout.strip()
        plan = dc.plan_dag(*(lambda b: (b.proposal, b.context))(self.build(self.parallel_nodes(), current_baseline=moved)))
        self.assertEqual(codes(plan.safety_findings), {"BASELINE_CHANGED"})
        plan = dc.plan_dag(*(lambda b: (b.proposal, b.context))(self.build(self.parallel_nodes(), head=moved)))
        self.assertEqual(codes(plan.safety_findings), {"WORKTREE_NOT_AT_BASELINE"})

    def test_draft_reference_on_another_baseline_is_invalid(self):
        bundle = self.build(self.parallel_nodes())
        other = dataclasses.replace(bundle.proposal.nodes[0].draft_ref, baseline_sha="f" * 40)
        node = dataclasses.replace(bundle.proposal.nodes[0], draft_ref=other)
        bundle.proposal = dataclasses.replace(bundle.proposal, nodes=(node,) + bundle.proposal.nodes[1:])
        self.assertIn("NODE_BASELINE_MISMATCH", codes(dc.plan_dag(bundle.proposal, bundle.context).plan_errors))

    def test_work_order_file_must_hold_the_authorized_bytes(self):
        bundle = self.build(self.parallel_nodes())
        path = Path(bundle.materials[1].work_order_path)
        path.write_bytes(path.read_bytes() + b"- Instruccion inyectada\n")
        missing = dataclasses.replace(bundle.materials[2], work_order_path=str(self.wo_dir / "absent.md"))
        _, projection = self.project(bundle, materials=bundle.materials[:2] + (missing,))
        self.assertEqual(projection.status, dc.PROJECTION_REFUSED)
        self.assertEqual(node_codes(projection.reasons, "b"), {"WORK_ORDER_FILE_MISMATCH"})
        self.assertEqual(node_codes(projection.reasons, "c"), {"WORK_ORDER_FILE_MISSING"})
        self.assert_not_compiled(projection)


# ---------------------------------------------------------------------------
# Capacity (consultative) and ownership
# ---------------------------------------------------------------------------

class CapacityOwnershipTests(ComposerTestBase):
    def test_unknown_inventory_is_never_admitted_capacity(self):
        bundle = self.build(self.parallel_nodes(), inventory=None)
        plan, projection = self.project(bundle)
        self.assertEqual(plan.capacity_status, dc.CAPACITY_UNKNOWN)
        self.assertEqual(codes(plan.capacity_findings), {"CAPACITY_INVENTORY_UNKNOWN"})
        self.assertFalse(plan.capacity_admitted)
        # Consultative only: compilation is not admission and says so.
        self.assertEqual(projection.status, dc.PROJECTION_COMPILED)
        self.assertFalse(projection.capacity_admitted)

    def test_missing_demands_and_unobserved_usage_are_unknown(self):
        bundle = self.build(self.parallel_nodes(), demands=(), usage=None)
        plan = dc.plan_dag(bundle.proposal, bundle.context)
        self.assertEqual(plan.capacity_status, dc.CAPACITY_UNKNOWN)
        self.assertEqual(codes(plan.capacity_findings), {"NODE_DEMAND_UNKNOWN", "USAGE_UNOBSERVED"})
        self.assertEqual({f.node_id for f in plan.capacity_findings if f.code == "NODE_DEMAND_UNKNOWN"}, {"a", "b", "c"})

    def test_saturated_or_exceeded_capacity_is_reported(self):
        bundle = self.build(self.parallel_nodes(), usage=self.observed_usage(cpu_used=8, fake_used=4))
        plan = dc.plan_dag(bundle.proposal, bundle.context)
        self.assertEqual(plan.capacity_status, dc.CAPACITY_SATURATED)
        self.assertEqual(codes(plan.capacity_findings), {"RESOURCE_SATURATED", "PROVIDER_QUOTA_SATURATED"})
        demands = (dc.NodeDemand("a", resources=(adm.ResourceDemand("cpu", 9),)),
                   dc.NodeDemand("b", resources=(adm.ResourceDemand("gpu", 1),)),
                   dc.NodeDemand("c", providers=(adm.ProviderDemand("fake"),)))
        bundle = self.build(self.parallel_nodes(), demands=demands)
        plan = dc.plan_dag(bundle.proposal, bundle.context)
        self.assertEqual(node_codes(plan.capacity_findings, "a"), {"DEMAND_EXCEEDS_CAPACITY"})
        self.assertEqual(node_codes(plan.capacity_findings, "b"), {"RESOURCE_UNDECLARED"})
        self.assertEqual(plan.capacity_status, dc.CAPACITY_SATURATED)

    def test_unknown_or_foreign_ownership_blocks_safety(self):
        for owner, code in ((None, "WORKTREE_OWNERSHIP_UNKNOWN"), ("other-campaign", "WORKTREE_OWNERSHIP_FOREIGN")):
            bundle = self.build(self.parallel_nodes(), owner=owner)
            plan, projection = self.project(bundle)
            self.assertEqual(codes(plan.safety_findings), {code})
            self.assertEqual(projection.status, dc.PROJECTION_REFUSED)
            self.assert_not_compiled(projection)

    def test_missing_binding_blocks_safety(self):
        bundle = self.build(self.parallel_nodes())
        bundle.context = dataclasses.replace(bundle.context, bindings=bundle.context.bindings[:2])
        plan = dc.plan_dag(bundle.proposal, bundle.context)
        self.assertIn("BINDING_MISSING", node_codes(plan.safety_findings, "c"))
        self.assertIn("CONFLICT_ANALYSIS_UNAVAILABLE", codes(plan.safety_findings))

    def test_no_host_context_cannot_be_projected(self):
        bundle = self.build(self.parallel_nodes())
        plan = dc.plan_dag(bundle.proposal)
        self.assertEqual((plan.safety_status, plan.capacity_status), (dc.SAFETY_NOT_EVALUATED, dc.CAPACITY_NOT_EVALUATED))
        projection = dc.project_dag(bundle.proposal, None, bundle.materials,
                                    expected_plan_fingerprint=plan.fingerprint, registered_providers=KNOWN)
        self.assertEqual(codes(projection.reasons), {"HOST_CONTEXT_MISSING"})
        self.assert_not_compiled(projection)


# ---------------------------------------------------------------------------
# Authorization readiness
# ---------------------------------------------------------------------------

class AuthorizationTests(ComposerTestBase):
    def test_missing_authorization_is_preview_only_without_native_spec(self):
        bundle = self.build(self.parallel_nodes(), authorize={"a", "c"})
        with mock.patch.object(bp, "compile_blueprint", side_effect=AssertionError("must not compile")):
            plan, projection = self.project(bundle)
        self.assertEqual(plan.safety_status, dc.SAFETY_CLEAR)
        self.assertEqual(projection.status, dc.PROJECTION_PREVIEW_ONLY)
        self.assertEqual([(f.code, f.node_id) for f in projection.reasons], [("AUTHORIZATION_MISSING", "b")])
        self.assertEqual([nid for nid, _ in projection.previews], ["a", "b", "c"])
        for _, preview in projection.previews:
            self.assertFalse(preview.authorized or preview.execution_permit)
        self.assert_not_compiled(projection)

    def test_stale_or_foreign_authorization_is_preview_only(self):
        bundle = self.build(self.parallel_nodes())
        a = bundle.materials[0]
        other_policy = dataclasses.replace(a.policy, timeout_seconds=60)
        cases = (
            (self.auth_for(a.draft, other_policy), "AUTHORIZATION_STALE"),
            (self.auth_for(a.draft, a.policy, draft_version=2), "AUTHORIZATION_STALE"),
            (self.auth_for(a.draft, a.policy, draft_id="wo-other"), "AUTHORIZATION_FOREIGN_DRAFT"),
        )
        for authorization, code in cases:
            material = dataclasses.replace(a, authorization=authorization)
            _, projection = self.project(bundle, materials=(material,) + bundle.materials[1:])
            self.assertEqual(projection.status, dc.PROJECTION_PREVIEW_ONLY)
            self.assertIn(code, node_codes(projection.reasons, "a"))
            self.assert_not_compiled(projection)

    def test_policy_on_another_worktree_is_refused(self):
        bundle = self.build(self.parallel_nodes())
        a = bundle.materials[0]
        policy = dataclasses.replace(a.policy, worktree=self.trees["wt-b"])
        material = dataclasses.replace(a, policy=policy, authorization=self.auth_for(a.draft, policy))
        _, projection = self.project(bundle, materials=(material,) + bundle.materials[1:])
        self.assertEqual(node_codes(projection.reasons, "a"), {"POLICY_WORKTREE_MISMATCH"})
        self.assert_not_compiled(projection)


# ---------------------------------------------------------------------------
# Escalation and native V1 limits
# ---------------------------------------------------------------------------

class EscalationTests(ComposerTestBase):
    def mapping(self, bundle) -> dict:
        return {
            "proposal_id": bundle.proposal.proposal_id, "objective_id": bundle.proposal.objective_id,
            "baseline_sha": bundle.proposal.baseline_sha,
            "nodes": [
                {"node_id": n.node_id, "objective": n.objective, "depends_on": list(n.depends_on),
                 "draft_ref": dataclasses.asdict(n.draft_ref), "mode": n.mode, "write_scope": list(n.write_scope),
                 "read_refs": list(n.read_refs), "requires_upstream_artifacts": n.requires_upstream_artifacts}
                for n in bundle.proposal.nodes
            ],
        }

    def test_mapping_round_trip_is_exact(self):
        bundle = self.build(self.parallel_nodes())
        data = json.loads(json.dumps(self.mapping(bundle)))
        self.assertEqual(dc.proposal_from_mapping(data), bundle.proposal)

    def test_authority_claims_in_a_proposal_are_refused(self):
        bundle = self.build(self.parallel_nodes())
        for key, value in (("dependency_policy", "completed"), ("acceptance_commands", []), ("allow_shell", True),
                           ("worktree", self.trees["wt-b"]), ("provider", "claude"), ("priority", 99),
                           ("authorize_path", ["**"]), ("max_attempts", 20)):
            data = self.mapping(bundle)
            data["nodes"][0][key] = value
            with self.assertRaises(dc.ComposerError) as ctx:
                dc.proposal_from_mapping(data)
            self.assertEqual(codes(ctx.exception.findings), {"AUTHORITY_FIELD_REFUSED"}, key)
        data = self.mapping(bundle)
        data["max_workers"] = 16
        with self.assertRaises(dc.ComposerError) as ctx:
            dc.proposal_from_mapping(data)
        self.assertEqual(codes(ctx.exception.findings), {"AUTHORITY_FIELD_REFUSED"})

    def test_native_v1_unsupported_fields_are_refused_not_translated(self):
        bundle = self.build(self.parallel_nodes())
        for key, value in (("fallback_providers", ["codex"]), ("metadata", {"k": "v"}),
                           ("resume_from", "C:/prior"), ("dependencies", ["a"])):
            data = self.mapping(bundle)
            data["nodes"][2][key] = value
            with self.assertRaises(dc.ComposerError) as ctx:
                dc.proposal_from_mapping(data)
            self.assertEqual(codes(ctx.exception.findings), {"UNSUPPORTED_V1_FIELD"}, key)

    def test_spec_fields_the_blueprint_cannot_carry_are_refused(self):
        bundle = self.build(self.parallel_nodes())
        a = bundle.materials[0]
        spec = wof.project_authorized_spec(a.draft, a.policy, a.authorization)
        node = dc.blueprint_node_from_spec("a", spec, a.work_order_path, ())
        self.assertIs(type(node), bp.BlueprintNode)
        self.assertIsNone(node.dependency_policy)
        for change, code in ((dict(metadata={**spec.metadata, "secret_token": "x"}), "SPEC_METADATA_UNSUPPORTED"),
                             (dict(allow_shell=True), "SPEC_SHELL_REFUSED")):
            with self.assertRaises(dc.ComposerError) as ctx:
                dc.blueprint_node_from_spec("a", dataclasses.replace(spec, **change), a.work_order_path, ())
            self.assertEqual(codes(ctx.exception.findings), {code})
        self.assertTrue(set(spec.metadata) <= dc.LINEAGE_METADATA_KEYS)

    def test_draft_scope_wider_than_host_policy_is_refused(self):
        nodes = [N("a", write_scope=("src/a.py", "src/extra.py"), policy_scope=("src/a.py",)),
                 N("b", "wt-b", write_scope=("src/b.py",))]
        _, projection = self.project(self.build(nodes))
        self.assertEqual(projection.status, dc.PROJECTION_REFUSED)
        self.assertIn("SCOPE_NOT_AUTHORIZED", node_codes(projection.reasons, "a"))
        self.assert_not_compiled(projection)

    def test_proposal_scope_differing_from_the_draft_is_refused(self):
        bundle = self.build(self.parallel_nodes())
        narrowed = dataclasses.replace(bundle.proposal.nodes[0], write_scope=("src/other.py",))
        bundle.proposal = dataclasses.replace(bundle.proposal, nodes=(narrowed,) + bundle.proposal.nodes[1:])
        _, projection = self.project(bundle)
        self.assertEqual(node_codes(projection.reasons, "a"), {"DRAFT_PROPOSAL_MISMATCH"})


# ---------------------------------------------------------------------------
# Determinism, integrity, no side effects
# ---------------------------------------------------------------------------

class DeterminismAndSideEffectTests(ComposerTestBase):
    def test_plans_and_projections_are_deterministic(self):
        first, second = self.build(self.parallel_nodes()), self.build(self.parallel_nodes())
        self.assertIsNot(first.proposal, second.proposal)
        plan_1, proj_1 = self.project(first)
        plan_2, proj_2 = self.project(second)
        self.assertEqual(plan_1, plan_2)
        self.assertEqual(plan_1.fingerprint, plan_2.fingerprint)
        self.assertEqual(proj_1.fingerprint, proj_2.fingerprint)
        self.assertEqual(proj_1.blueprint_plan, proj_2.blueprint_plan)
        self.assertEqual(proj_1.fingerprint, dc.projection_fingerprint(proj_1))
        reordered = dataclasses.replace(first.proposal, nodes=tuple(reversed(first.proposal.nodes)))
        self.assertNotEqual(dc.plan_dag(reordered, first.context).fingerprint, plan_1.fingerprint)

    def test_tampered_plan_does_not_verify(self):
        bundle = self.build(self.parallel_nodes(), owner=None)
        plan = dc.plan_dag(bundle.proposal, bundle.context)
        self.assertTrue(dc.verify_dag_plan(plan))
        self.assertFalse(dc.verify_dag_plan(dataclasses.replace(plan, safety_status=dc.SAFETY_CLEAR)))
        forged = dataclasses.replace(plan, safety_status=dc.SAFETY_CLEAR, safety_findings=())
        forged = dataclasses.replace(forged, fingerprint=dc.plan_fingerprint(forged))
        # A self-consistent forgery is still useless: projection re-plans from scratch.
        projection = dc.project_dag(bundle.proposal, bundle.context, bundle.materials,
                                    expected_plan_fingerprint=forged.fingerprint, registered_providers=KNOWN)
        self.assertEqual(codes(projection.reasons), {"PLAN_STALE"})
        self.assertFalse(dc.verify_dag_plan(object()))

    @contextlib.contextmanager
    def side_effect_tripwires(self, boom, *, launch=None):
        """Every execute/submit/reserve/write entry point raises `boom`. The
        one process allowed is the native read-only git query, validated both
        in `subprocess.run` and in `subprocess.Popen` (which the real `run`,
        `check_output`, `call`... resolve at call time), so nothing reaches
        `launch` (default: the real Popen) without passing the guard. Yields
        the admitted git argv list."""
        check = native_git_query_guard((*self.trees.values(), NATIVE_SELF_QUERY_DIR), boom)
        real_run, real_open, real_popen = subprocess.run, builtins.open, subprocess.Popen
        launch = launch or real_popen
        git_calls = []

        def spy_run(cmd, *args, **kwargs):
            git_calls.append(check(cmd, kwargs))
            return real_run(cmd, *args, **kwargs)

        def guarded_popen(cmd, *args, **kwargs):
            if args:
                raise boom
            check(cmd, kwargs)
            return launch(cmd, **kwargs)

        def guarded_open(file, mode="r", *args, **kwargs):
            if any(ch in mode for ch in "wax+"):
                raise boom
            return real_open(file, mode, *args, **kwargs)

        patches = [
            mock.patch.object(rp.PipelineRunner, "__init__", side_effect=boom),
            mock.patch.object(rp.PipelineRunner, "run", side_effect=boom),
            mock.patch.object(runner, "execute_work_order", side_effect=boom),
            mock.patch.object(runner, "create_checkpoint", side_effect=boom),
            mock.patch.object(fd.FabricDirectorService, "submit", side_effect=boom),
            mock.patch.object(fd.FabricDirectorService, "run", side_effect=boom),
            mock.patch.object(fd.FabricDirectorService, "submit_blueprint", side_effect=boom),
            mock.patch.object(fd.FabricDirectorService, "run_blueprint", side_effect=boom),
            mock.patch.object(adm, "initialize_state", side_effect=boom),
            mock.patch.object(adm, "reserve", side_effect=boom),
            mock.patch.object(adm, "release", side_effect=boom),
            mock.patch.object(adm, "inspect_state", side_effect=boom),
            mock.patch("subprocess.run", side_effect=spy_run),
            mock.patch.object(subprocess, "Popen", new=guarded_popen),
            mock.patch("builtins.open", side_effect=guarded_open),
            mock.patch("io.open", side_effect=guarded_open),
            mock.patch.object(Path, "write_text", side_effect=boom),
            mock.patch.object(Path, "write_bytes", side_effect=boom),
            mock.patch.object(Path, "mkdir", side_effect=boom),
            mock.patch.object(Path, "unlink", side_effect=boom),
            mock.patch.object(os, "replace", side_effect=boom),
            mock.patch.object(os, "makedirs", side_effect=boom),
        ] + [mock.patch.object(os, name, side_effect=boom) for name in OS_PROCESS_LAUNCHERS]
        with contextlib.ExitStack() as stack:
            for patcher in patches:
                stack.enter_context(patcher)
            yield git_calls

    def test_nothing_executes_submits_reserves_or_writes(self):
        bundle = self.build(self.parallel_nodes())
        boom = AssertionError("the composer must not execute, submit, reserve or write")
        before = _tree_snapshot(self.root)
        with self.side_effect_tripwires(boom) as git_calls:
            plan, projection = self.project(bundle)
        self.assertEqual(projection.status, dc.PROJECTION_COMPILED, projection.reasons)
        # Only the native parser's own read-only worktree inspection ran: one
        # query per worker worktree plus default_self_worktree().
        queried = {Path(argv[2]).resolve() for argv in git_calls}
        self.assertEqual(queried, {Path(p).resolve() for p in self.trees.values()} | {NATIVE_SELF_QUERY_DIR})
        self.assertTrue(all(argv[-2:] == list(NATIVE_GIT_QUERY) for argv in git_calls))
        self.assertEqual(_tree_snapshot(self.root), before)
        self.assertFalse(projection.durable_state_written or plan.durable_state_written)
        self.assertEqual(projection.deferred_to_later_phases, dc.DEFERRED_TO_LATER_PHASES)

    def test_git_guard_admits_only_the_native_query_and_refuses_the_rest_before_launch(self):
        boom = AssertionError("forbidden process")

        class Launched(Exception):
            pass

        launched = []

        def fake_launch(cmd, **kwargs):
            launched.append([str(a) for a in cmd])
            raise Launched()

        tree = self.trees["wt-a"]
        legit = runner_git.git_command(tree, list(NATIVE_GIT_QUERY))
        forbidden = [runner_git.git_command(tree, [sub]) for sub in sorted(
            MUTATING_GIT_SUBCOMMANDS | {"clone", "config", "ls-remote", "remote", "status", "submodule"})]
        forbidden += [
            runner_git.git_command(tree, ["push", "origin", "HEAD"]),
            runner_git.git_command(tree, ["rev-parse", "--absolute-git-dir"]),
            runner_git.git_command(tree, ["-c", "core.fsmonitor=true", *NATIVE_GIT_QUERY]),
            runner_git.git_command(self.root, list(NATIVE_GIT_QUERY)),  # not an allowed directory
            legit + ["HEAD"],
            ["git", "-C", tree, *NATIVE_GIT_QUERY],  # hardening stripped
            ["gitx", *legit[1:]],
            [sys.executable, "-c", "pass"],
        ]
        before = _tree_snapshot(self.root)
        with self.side_effect_tripwires(boom, launch=fake_launch):
            for argv in forbidden:
                for call in (subprocess.run, subprocess.Popen, subprocess.check_output):
                    with self.assertRaises(AssertionError) as ctx:
                        call(argv)
                    self.assertIs(ctx.exception, boom, argv)
            for kwargs in ({"shell": True}, {"executable": sys.executable}, {"env": {}}, {"cwd": tree}):
                with self.assertRaises(AssertionError) as ctx:
                    subprocess.run(legit, **kwargs)
                self.assertIs(ctx.exception, boom, kwargs)
            with self.assertRaises(AssertionError) as ctx:
                subprocess.run(" ".join(legit))
            self.assertIs(ctx.exception, boom)
            for name in OS_PROCESS_LAUNCHERS:
                with self.assertRaises(AssertionError) as ctx:
                    getattr(os, name)("git")
                self.assertIs(ctx.exception, boom, name)
            self.assertEqual(launched, [])  # every refusal happened before any launch
            with self.assertRaises(Launched):
                subprocess.run(legit, capture_output=True, text=True)
            self.assertEqual(launched, [legit])
        # The admitted query really runs through the native path.
        with self.side_effect_tripwires(boom) as git_calls:
            self.assertEqual(rp.git_toplevel(tree), Path(tree).resolve())
            with self.assertRaises(AssertionError) as ctx:
                rp.git_toplevel(self.root)
            self.assertIs(ctx.exception, boom)
        self.assertEqual(git_calls, [legit])
        self.assertEqual(_tree_snapshot(self.root), before)

    def test_module_surface_is_planning_and_native_compilation_only(self):
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported |= {f"{node.module}.{a.name}" if node.module == "scripts.ai" else node.module for a in node.names}
        for forbidden in ("subprocess", "shutil", "os", "socket", "urllib", "threading", "tempfile", "runner_git",
                          "claude_queue", "runner_factory_ledger"):
            self.assertFalse(any(name == forbidden or name.endswith("." + forbidden) for name in imported), forbidden)
        attrs = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                attrs.setdefault(node.value.id, set()).add(node.attr)
        self.assertEqual(attrs["pipeline"], {"ManifestError"})
        self.assertTrue(attrs["adm"] <= {"AdmissionInventory", "ResourceCapacity", "ProviderQuota", "ResourceDemand",
                                         "ProviderDemand", "StateView", "OBSERVED"})
        self.assertTrue(attrs["director"] <= {"DirectorWorkOrderSpec"})
        self.assertIn("compile_blueprint", attrs["bp"])
        every_attr = set().union(*attrs.values()) | {
            node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
        }
        for name in ("submit", "submit_blueprint", "run_blueprint", "reserve", "release", "initialize_state",
                     "write_text", "write_bytes", "mkdir", "unlink", "PipelineRunner", "execute_work_order"):
            self.assertNotIn(name, every_attr)


if __name__ == "__main__":
    unittest.main()
