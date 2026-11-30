"""FAB-WOF-05A1 offline acceptance: isolated all-or-nothing reservation.

Every test runs against a fresh temporary state root. Cross-process tests
start independent interpreters (`sys.executable -c`, the spawn model, so the
same code path runs on Windows and POSIX) that meet at a file barrier before
contending, and every wait is bounded."""

import ast
import dataclasses
import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from scripts.ai import claude_queue as queue
from scripts.ai import fabric_scheduler_conflicts as cf
from scripts.ai import fabric_wof_admission as fwa

REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "scripts" / "ai" / "fabric_wof_admission.py"

BARRIER_TIMEOUT_SECONDS = 60
CHILD_TIMEOUT_SECONDS = 120
CHILD_LOCK_TIMEOUT_SECONDS = 30

# Lexical fixture project roots: never created, never touched.
if os.name == "nt":
    PROJECT_BASE = "C:\\wof05a1-fixture-never-created"
    PROJECT_ALPHA = PROJECT_BASE + "\\alpha"
    PROJECT_BETA = PROJECT_BASE + "\\beta"
else:
    PROJECT_BASE = "/wof05a1-fixture-never-created"
    PROJECT_ALPHA = PROJECT_BASE + "/alpha"
    PROJECT_BETA = PROJECT_BASE + "/beta"

INVENTORY_SPEC = {
    "resources": [["cpu", 4], ["gpu", 1], ["slots", 2]],
    "providers": [["claude", 2], ["codex", 1]],
    "projects": [["alpha", PROJECT_ALPHA], ["beta", PROJECT_BETA]],
}


def _inventory(spec=None, link_state=cf.LINK_NONE):
    spec = spec or INVENTORY_SPEC
    return fwa.AdmissionInventory(
        resources=tuple(fwa.ResourceCapacity(i, c) for i, c in spec["resources"]),
        providers=tuple(fwa.ProviderQuota(i, s) for i, s in spec["providers"]),
        projects=tuple(fwa.ProjectRoot(i, r, link_state) for i, r in spec["projects"]),
    )


def _request(node="n1", attempt=1, campaign="camp", resources=(), providers=(), writes=()):
    return fwa.AdmissionRequest(
        fwa.ReservationIdentity(campaign, node, attempt),
        resources=tuple(fwa.ResourceDemand(i, a) for i, a in resources),
        providers=tuple(fwa.ProviderDemand(i, s) for i, s in providers),
        writes=tuple(fwa.WriteClaim(p, w) for p, w in writes),
    )


def _canonical_digest(payload: dict) -> str:
    body = {k: v for k, v in payload.items() if k != "digest"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


_CHILD_SOURCE = r"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from scripts.ai import claude_queue as queue
from scripts.ai import fabric_scheduler_conflicts as cf
from scripts.ai import fabric_wof_admission as fwa

with open(sys.argv[2], encoding="utf-8") as fh:
    spec = json.load(fh)


def emit(payload):
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def barrier():
    barrier_dir = Path(spec["barrier_dir"])
    (barrier_dir / ("ready-" + spec["name"])).write_text("ready", encoding="utf-8")
    deadline = time.monotonic() + spec["barrier_timeout"]
    while not (barrier_dir / "go").exists():
        if time.monotonic() > deadline:
            emit({"barrier": "timeout"})
            sys.exit(3)
        time.sleep(0.005)


inv_spec = spec["inventory"]
inventory = fwa.AdmissionInventory(
    resources=tuple(fwa.ResourceCapacity(i, c) for i, c in inv_spec["resources"]),
    providers=tuple(fwa.ProviderQuota(i, s) for i, s in inv_spec["providers"]),
    projects=tuple(fwa.ProjectRoot(i, r, cf.LINK_NONE) for i, r in inv_spec["projects"]),
)
mode = spec["mode"]
if mode == "hold_lock":
    lock = queue.QueueLock(Path(spec["root"]))
    lock.acquire(blocking=False)
    barrier()
    lock.release()
    emit({"held": True})
    sys.exit(0)
if mode == "inspect":
    barrier()
    emit(fwa.inspect_state(spec["root"], inventory).to_dict())
    sys.exit(0)
campaign, node, attempt = spec["identity"]
request = fwa.AdmissionRequest(
    fwa.ReservationIdentity(campaign, node, attempt),
    resources=tuple(fwa.ResourceDemand(i, a) for i, a in spec["resources"]),
    providers=tuple(fwa.ProviderDemand(i, s) for i, s in spec["providers"]),
    writes=tuple(fwa.WriteClaim(p, w) for p, w in spec["writes"]),
)
if mode == "crash_before_replace":
    # Hard death between the durable temp write and the commit replace:
    # no cleanup handler runs, exactly like a killed process.
    os.replace = lambda *args, **kwargs: os._exit(17)
barrier()
result = fwa.reserve(spec["root"], inventory, request, spec["token"], lock_timeout_seconds=spec["lock_timeout"])
emit(result.to_dict())
if mode == "exit_after_reserve":
    os._exit(0)
"""


def _kill(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.kill()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
    for stream in (proc.stdout, proc.stderr):
        if stream is not None:
            stream.close()


class _StateRootCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="wof05a1-")
        self.base = Path(self._tmp.name).resolve()
        self.root = self.base / "state"
        self.root.mkdir()
        self.work = self.base / "work"
        self.work.mkdir()
        self.inv = _inventory()

    def tearDown(self):
        self._tmp.cleanup()

    def init(self, inv=None):
        result = fwa.initialize_state(self.root, inv or self.inv)
        self.assertEqual((result.outcome, result.reasons, result.generation), (fwa.INITIALIZED, (), 0))
        return result

    def state_path(self) -> Path:
        return self.root / fwa.STATE_FILENAME

    def state_bytes(self) -> bytes:
        return self.state_path().read_bytes()

    def view(self, inv=None):
        return fwa.inspect_state(self.root, inv or self.inv)

    def reserve(self, request, token, **kwargs):
        return fwa.reserve(self.root, self.inv, request, token, **kwargs)

    def release(self, identity, token, **kwargs):
        return fwa.release(self.root, self.inv, identity, token, **kwargs)

    def assertOutcome(self, result, outcome, reasons=()):
        self.assertEqual((result.outcome, result.reasons), (outcome, tuple(reasons)), result)

    def tmp_leftovers(self) -> list:
        return sorted(p.name for p in self.root.iterdir() if p.name.startswith(fwa.TMP_PREFIX))

    # -- independent processes ---------------------------------------------

    def start_children(self, specs):
        barrier = Path(tempfile.mkdtemp(prefix="barrier-", dir=str(self.work)))
        procs = {}
        for spec in specs:
            payload = {
                "root": str(self.root), "inventory": INVENTORY_SPEC, "barrier_dir": str(barrier),
                "barrier_timeout": BARRIER_TIMEOUT_SECONDS, "lock_timeout": CHILD_LOCK_TIMEOUT_SECONDS,
                "resources": [], "providers": [], "writes": [], "mode": "reserve", "identity": None, "token": None,
            }
            payload.update(spec)
            spec_path = barrier / f"spec-{spec['name']}.json"
            spec_path.write_text(json.dumps(payload), encoding="utf-8")
            proc = subprocess.Popen(
                [sys.executable, "-c", _CHILD_SOURCE, str(REPO_ROOT), str(spec_path)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=str(self.work),
            )
            self.addCleanup(_kill, proc)
            procs[spec["name"]] = proc
        deadline = time.monotonic() + BARRIER_TIMEOUT_SECONDS
        while not all((barrier / f"ready-{name}").exists() for name in procs):
            for name, proc in procs.items():
                if proc.poll() is not None and not (barrier / f"ready-{name}").exists():
                    _, err = proc.communicate(timeout=10)
                    self.fail(f"child {name} exited before the barrier (rc={proc.returncode}): {err}")
            if time.monotonic() > deadline:
                self.fail("children did not reach the barrier in time")
            time.sleep(0.02)
        return barrier, procs

    @staticmethod
    def open_barrier(barrier: Path) -> None:
        (barrier / "go").write_text("go", encoding="utf-8")

    def collect(self, procs) -> dict:
        results = {}
        for name, proc in procs.items():
            out, err = proc.communicate(timeout=CHILD_TIMEOUT_SECONDS)
            lines = [line for line in out.splitlines() if line.strip()]
            results[name] = (proc.returncode, json.loads(lines[-1]) if lines else None, err)
        return results

    def run_children(self, specs) -> dict:
        barrier, procs = self.start_children(specs)
        self.open_barrier(barrier)
        results = self.collect(procs)
        for name, (code, payload, err) in results.items():
            self.assertEqual(code, 0, f"child {name} failed: {err}")
            self.assertIsNotNone(payload, f"child {name} emitted nothing: {err}")
        return {name: payload for name, (_, payload, _) in results.items()}


# ---------------------------------------------------------------------------
# Contract validation (fail closed, nothing written)
# ---------------------------------------------------------------------------

class InventoryValidationTest(_StateRootCase):
    def _refused(self, inventory, reason):
        result = fwa.initialize_state(self.root, inventory)
        self.assertEqual(result.outcome, fwa.REFUSED)
        self.assertIn(reason, result.reasons)
        self.assertEqual(os.listdir(self.root), [], "a refused initialize must not write anything")

    def test_limits_must_be_positive_bounded_ints(self):
        for capacity in (0, -1, True, 1.0, fwa.MAX_CAPACITY + 1, None):
            spec = dict(INVENTORY_SPEC, resources=[["cpu", capacity]])
            self._refused(_inventory(spec), fwa.RESOURCE_CAPACITY_INVALID)
        for slots in (0, -2, False, fwa.MAX_PROVIDER_SLOTS + 1):
            spec = dict(INVENTORY_SPEC, providers=[["claude", slots]])
            self._refused(_inventory(spec), fwa.PROVIDER_SLOTS_INVALID)

    def test_ids_and_duplicates(self):
        self._refused(_inventory(dict(INVENTORY_SPEC, resources=[["cpu", 1], ["CPU", 1]])), fwa.RESOURCE_DUPLICATE)
        self._refused(_inventory(dict(INVENTORY_SPEC, resources=[["bad id", 1]])), fwa.RESOURCE_ID_INVALID)
        self._refused(_inventory(dict(INVENTORY_SPEC, providers=[["Claude", 1]])), fwa.PROVIDER_ID_INVALID)
        self._refused(_inventory(dict(INVENTORY_SPEC, providers=[["claude", 1], ["claude", 2]])),
                      fwa.PROVIDER_DUPLICATE)
        self._refused(_inventory(dict(INVENTORY_SPEC, projects=[["alpha", PROJECT_ALPHA], ["ALPHA", PROJECT_BETA]])),
                      fwa.PROJECT_DUPLICATE)

    def test_projects_must_be_clean_unlinked_and_disjoint(self):
        self._refused(_inventory(link_state=cf.LINK_UNKNOWN), fwa.PROJECT_ROOT_LINK_UNVERIFIED)
        self._refused(_inventory(link_state=cf.LINK_PRESENT), fwa.PROJECT_ROOT_LINK_UNVERIFIED)
        nested = PROJECT_ALPHA + ("\\sub" if os.name == "nt" else "/sub")
        self._refused(_inventory(dict(INVENTORY_SPEC, projects=[["alpha", PROJECT_ALPHA], ["inner", nested]])),
                      fwa.PROJECT_ROOTS_OVERLAP)
        self._refused(_inventory(dict(INVENTORY_SPEC, projects=[["alpha", PROJECT_ALPHA], ["twin", PROJECT_ALPHA]])),
                      fwa.PROJECT_ROOTS_OVERLAP)
        traversal = PROJECT_BASE + ("\\x\\..\\alpha" if os.name == "nt" else "/x/../alpha")
        self._refused(_inventory(dict(INVENTORY_SPEC, projects=[["alpha", traversal]])), fwa.PROJECT_ROOT_INVALID)
        self._refused(_inventory(dict(INVENTORY_SPEC, projects=[["alpha", "relative/alpha"]])),
                      fwa.PROJECT_ROOT_INVALID)
        self._refused(_inventory(dict(INVENTORY_SPEC, projects=[["w", "C:\\wof\\a"], ["p", "/wof/b"]])),
                      fwa.PROJECT_ROOTS_MIXED_FLAVOR)

    def test_inventory_shape(self):
        self._refused(INVENTORY_SPEC, fwa.INVENTORY_NOT_TYPED)
        self._refused(fwa.AdmissionInventory(), fwa.INVENTORY_EMPTY)
        self._refused(fwa.AdmissionInventory(resources=[fwa.ResourceCapacity("cpu", 1)]), fwa.INVENTORY_MALFORMED)
        self._refused(fwa.AdmissionInventory(resources=(("cpu", 1),)), fwa.INVENTORY_MALFORMED)

    def test_state_root_must_be_explicit_existing_canonical_and_outside_projects(self):
        cases = [
            None, "", "state", str(self.base / "missing"), str(self.root) + os.sep + ".." + os.sep + "state",
            str(self.root) + os.sep + "." + os.sep,
        ]
        file_root = self.base / "plain-file"
        file_root.write_text("x", encoding="utf-8")
        cases.append(str(file_root))
        for root in cases:
            result = fwa.initialize_state(root, self.inv)
            self.assertEqual((result.outcome, result.reasons), (fwa.REFUSED, (fwa.STATE_ROOT_INVALID,)), root)
        containing = _inventory(dict(INVENTORY_SPEC, projects=[["host", str(self.base)]]))
        result = fwa.initialize_state(self.root, containing)
        self.assertEqual((result.outcome, result.reasons), (fwa.REFUSED, (fwa.STATE_ROOT_INSIDE_PROJECT,)))
        self.assertEqual(os.listdir(self.root), [])
        self.assertFalse((self.base / "missing").exists(), "an invalid root must never be created")


class RequestValidationTest(_StateRootCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.before = self.state_bytes()
        self.token = fwa.new_owner_token()

    def _refused(self, request, *reasons, token=None, **kwargs):
        result = self.reserve(request, token or self.token, **kwargs)
        self.assertEqual(result.outcome, fwa.REFUSED, result)
        for reason in reasons:
            self.assertIn(reason, result.reasons)
        self.assertFalse(result.reserved)
        self.assertEqual(self.state_bytes(), self.before, "a refused request must not write")

    def test_identity_and_shape(self):
        self._refused("not-a-request", fwa.REQUEST_NOT_TYPED)
        self._refused(_request(node="bad node", resources=[("cpu", 1)]), fwa.NODE_ID_INVALID)
        self._refused(_request(campaign="", resources=[("cpu", 1)]), fwa.CAMPAIGN_ID_INVALID)
        for attempt in (0, -1, True, 1.5, fwa.MAX_ATTEMPT + 1):
            self._refused(_request(attempt=attempt, resources=[("cpu", 1)]), fwa.ATTEMPT_INVALID)
        self._refused(fwa.AdmissionRequest(("camp", "n1", 1), resources=(fwa.ResourceDemand("cpu", 1),)),
                      fwa.IDENTITY_NOT_TYPED)
        self._refused(_request(), fwa.DEMANDS_EMPTY)
        self._refused(fwa.AdmissionRequest(fwa.ReservationIdentity("camp", "n1", 1), resources=[]),
                      fwa.DEMANDS_MALFORMED)
        self._refused(dataclasses.replace(_request(resources=[("cpu", 1)]), schema_version=2),
                      fwa.SCHEMA_VERSION_UNSUPPORTED)

    def test_demands(self):
        self._refused(_request(resources=[("ram", 1)]), fwa.RESOURCE_UNDECLARED)
        self._refused(_request(resources=[("cpu", 0)]), fwa.RESOURCE_AMOUNT_INVALID)
        self._refused(_request(resources=[("cpu", True)]), fwa.RESOURCE_AMOUNT_INVALID)
        self._refused(_request(resources=[("cpu", 5)]), fwa.DEMAND_EXCEEDS_CAPACITY)
        self._refused(_request(resources=[("cpu", 1), ("cpu", 1)]), fwa.RESOURCE_DEMAND_DUPLICATE)
        self._refused(_request(providers=[("gemini", 1)]), fwa.PROVIDER_UNDECLARED)
        self._refused(_request(providers=[("claude", 0)]), fwa.PROVIDER_DEMAND_INVALID)
        self._refused(_request(providers=[("codex", 2)]), fwa.DEMAND_EXCEEDS_CAPACITY)
        self._refused(_request(providers=[("claude", 1), ("claude", 1)]), fwa.PROVIDER_DEMAND_DUPLICATE)

    def test_write_paths_must_be_canonical_project_relative(self):
        cases = {
            "../outside": fwa.WRITE_PATH_TRAVERSAL,
            "src/../../outside": fwa.WRITE_PATH_TRAVERSAL,
            "/src": fwa.WRITE_PATH_NOT_CANONICAL,
            "src\\app": fwa.WRITE_PATH_NOT_CANONICAL,
            "src//app": fwa.WRITE_PATH_NOT_CANONICAL,
            "src/./app": fwa.WRITE_PATH_NOT_CANONICAL,
            "src/": fwa.WRITE_PATH_NOT_CANONICAL,
            "./src": fwa.WRITE_PATH_NOT_CANONICAL,
            "src/caf\u00e9": fwa.WRITE_PATH_AMBIGUOUS,
            "src/a\x01b": fwa.WRITE_PATH_INVALID,
            "": fwa.WRITE_PATH_INVALID,
            "x" * (cf.MAX_PATH_CHARS + 1): fwa.WRITE_PATH_INVALID,
        }
        for path, reason in cases.items():
            self._refused(_request(writes=[("alpha", path)]), reason)
        self._refused(_request(writes=[("gamma", "src")]), fwa.WRITE_PROJECT_UNDECLARED)
        self._refused(fwa.AdmissionRequest(fwa.ReservationIdentity("camp", "n1", 1), writes=(("alpha", "src"),)),
                      fwa.DEMANDS_MALFORMED)

    def test_ancestor_collisions_within_one_request(self):
        self._refused(_request(writes=[("alpha", "src"), ("alpha", "src/app")]), fwa.WRITE_CLAIMS_OVERLAP)
        self._refused(_request(writes=[("alpha", "."), ("alpha", "docs")]), fwa.WRITE_CLAIMS_OVERLAP)
        self._refused(_request(writes=[("alpha", "src"), ("alpha", "src")]), fwa.WRITE_CLAIMS_OVERLAP)

    def test_owner_token_and_lock_timeout(self):
        request = _request(resources=[("cpu", 1)])
        for token in ("short", "A" * 64, "g" * 64, None, 123, fwa.new_owner_token() + "0"):
            self._refused(request, fwa.OWNER_TOKEN_INVALID, token=token or "x")
        for timeout in (0, -1, fwa.MAX_LOCK_TIMEOUT_SECONDS + 1, float("nan"), float("inf"), True, "5"):
            self._refused(request, fwa.LOCK_TIMEOUT_INVALID, lock_timeout_seconds=timeout)


# ---------------------------------------------------------------------------
# Availability, saturation, all-or-nothing
# ---------------------------------------------------------------------------

class AvailabilityTest(_StateRootCase):
    def setUp(self):
        super().setUp()
        self.init()

    def test_reserve_within_capacity_is_data_not_authorization(self):
        result = self.reserve(_request(resources=[("cpu", 2)], providers=[("claude", 1)], writes=[("alpha", "src")]),
                              fwa.new_owner_token())
        self.assertOutcome(result, fwa.RESERVED)
        self.assertTrue(result.reserved)
        self.assertEqual((result.campaign_id, result.node_id, result.attempt, result.generation), ("camp", "n1", 1, 1))
        for flag in ("authorizes_execution", "director_authorization", "write_authorized", "dispatch_allowed",
                     "provider_process_allowed", "certified"):
            self.assertIs(getattr(result, flag), False, flag)
        self.assertIs(result.experimental, True)
        view = self.view()
        self.assertEqual(view.outcome, fwa.OBSERVED)
        self.assertEqual(dict((i, u) for i, u, _ in view.resources), {"cpu": 2, "gpu": 0, "slots": 0})
        self.assertEqual(dict((i, u) for i, u, _ in view.providers), {"claude": 1, "codex": 0})
        self.assertEqual(view.active, (("camp", "n1", 1),))

    def test_saturation_waits_without_writing(self):
        self.assertOutcome(self.reserve(_request("n1", resources=[("cpu", 3)]), fwa.new_owner_token()), fwa.RESERVED)
        before = self.state_bytes()
        waiting = self.reserve(_request("n2", resources=[("cpu", 2)]), fwa.new_owner_token())
        self.assertOutcome(waiting, fwa.WAITING, [fwa.RESOURCE_SATURATED])
        self.assertFalse(waiting.reserved)
        self.assertEqual(self.state_bytes(), before)
        self.assertOutcome(self.reserve(_request("n3", resources=[("cpu", 1)]), fwa.new_owner_token()), fwa.RESERVED)
        self.assertEqual(self.view().resources[0], ("cpu", 4, 4))

    def test_provider_quota_saturation(self):
        for node in ("n1", "n2"):
            self.assertOutcome(self.reserve(_request(node, providers=[("claude", 1)]), fwa.new_owner_token()),
                               fwa.RESERVED)
        self.assertOutcome(self.reserve(_request("n3", providers=[("claude", 1)]), fwa.new_owner_token()),
                           fwa.WAITING, [fwa.PROVIDER_QUOTA_SATURATED])
        self.assertOutcome(self.reserve(_request("n4", providers=[("codex", 1)]), fwa.new_owner_token()), fwa.RESERVED)

    def test_multi_resource_request_never_reserves_partially(self):
        self.assertOutcome(self.reserve(_request("x", resources=[("cpu", 1), ("gpu", 1)], providers=[("codex", 1)],
                                                 writes=[("alpha", "src")]), fwa.new_owner_token()), fwa.RESERVED)
        before = self.state_bytes()
        loser = self.reserve(_request("y", resources=[("cpu", 1), ("gpu", 1)], providers=[("codex", 1)],
                                      writes=[("alpha", "src/app"), ("beta", "docs")]), fwa.new_owner_token())
        self.assertOutcome(loser, fwa.WAITING,
                           [fwa.RESOURCE_SATURATED, fwa.PROVIDER_QUOTA_SATURATED, fwa.WRITE_PATH_CONFLICT])
        self.assertEqual(self.state_bytes(), before)
        view = self.view()
        self.assertEqual(dict((i, u) for i, u, _ in view.resources), {"cpu": 1, "gpu": 1, "slots": 0},
                         "the free cpu unit of the losing request must not have been taken")
        self.assertEqual(view.active, (("camp", "x", 1),))
        # The parts that were free stay available to a request that fits.
        self.assertOutcome(self.reserve(_request("z", resources=[("cpu", 3)], writes=[("beta", "docs")]),
                                        fwa.new_owner_token()), fwa.RESERVED)

    def test_release_returns_capacity(self):
        token = fwa.new_owner_token()
        request = _request("n1", resources=[("gpu", 1)])
        self.assertOutcome(self.reserve(request, token), fwa.RESERVED)
        self.assertOutcome(self.reserve(_request("n2", resources=[("gpu", 1)]), fwa.new_owner_token()),
                           fwa.WAITING, [fwa.RESOURCE_SATURATED])
        self.assertOutcome(self.release(request.identity, token), fwa.RELEASED)
        self.assertOutcome(self.reserve(_request("n2", resources=[("gpu", 1)]), fwa.new_owner_token()), fwa.RESERVED)


# ---------------------------------------------------------------------------
# Identity, idempotency, ownership
# ---------------------------------------------------------------------------

class IdentityTest(_StateRootCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.token = fwa.new_owner_token()
        self.request = _request(resources=[("cpu", 1)], writes=[("alpha", "src")])
        self.assertOutcome(self.reserve(self.request, self.token), fwa.RESERVED)
        self.before = self.state_bytes()

    def test_repeat_does_not_duplicate(self):
        for _ in range(3):
            result = self.reserve(self.request, self.token)
            self.assertOutcome(result, fwa.ALREADY_RESERVED)
            self.assertTrue(result.reserved)
            self.assertEqual(result.generation, 1)
        self.assertEqual(self.state_bytes(), self.before)
        self.assertEqual(self.view().resources[0], ("cpu", 1, 4))

    def test_same_identity_with_other_content_or_owner_is_refused(self):
        other = _request(resources=[("cpu", 2)], writes=[("alpha", "src")])
        self.assertOutcome(self.reserve(other, self.token), fwa.REFUSED, [fwa.IDENTITY_CONTENT_MISMATCH])
        self.assertOutcome(self.reserve(self.request, fwa.new_owner_token()), fwa.REFUSED,
                           [fwa.IDENTITY_OWNER_MISMATCH])
        self.assertOutcome(self.reserve(other, fwa.new_owner_token()), fwa.REFUSED,
                           [fwa.IDENTITY_CONTENT_MISMATCH, fwa.IDENTITY_OWNER_MISMATCH])
        self.assertEqual(self.state_bytes(), self.before)

    def test_one_active_attempt_per_node_and_released_identity_not_reused(self):
        retry = _request(attempt=2, resources=[("cpu", 1)], writes=[("alpha", "lib")])
        self.assertOutcome(self.reserve(retry, fwa.new_owner_token()), fwa.REFUSED, [fwa.NODE_ATTEMPT_ACTIVE])
        self.assertOutcome(self.release(self.request.identity, self.token), fwa.RELEASED)
        self.assertOutcome(self.reserve(self.request, self.token), fwa.REFUSED, [fwa.IDENTITY_RELEASED])
        self.assertOutcome(self.reserve(retry, fwa.new_owner_token()), fwa.RESERVED)


class ReleaseTest(_StateRootCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.token = fwa.new_owner_token()
        self.request = _request(resources=[("slots", 2)])
        self.assertOutcome(self.reserve(self.request, self.token), fwa.RESERVED)

    def test_unauthorized_release_is_refused_and_changes_nothing(self):
        before = self.state_bytes()
        self.assertOutcome(self.release(self.request.identity, fwa.new_owner_token()), fwa.REFUSED,
                           [fwa.OWNER_NOT_AUTHORIZED])
        self.assertOutcome(self.release(self.request.identity, "not-a-token"), fwa.REFUSED, [fwa.OWNER_TOKEN_INVALID])
        self.assertOutcome(self.release(fwa.ReservationIdentity("camp", "n1", 2), self.token), fwa.REFUSED,
                           [fwa.RESERVATION_UNKNOWN])
        self.assertOutcome(self.release(("camp", "n1", 1), self.token), fwa.REFUSED, [fwa.IDENTITY_NOT_TYPED])
        self.assertEqual(self.state_bytes(), before)
        self.assertEqual(self.view().active, (("camp", "n1", 1),))

    def test_owner_release_is_idempotent(self):
        released = self.release(self.request.identity, self.token)
        self.assertOutcome(released, fwa.RELEASED)
        self.assertEqual(released.generation, 2)
        after = self.state_bytes()
        again = self.release(self.request.identity, self.token)
        self.assertOutcome(again, fwa.ALREADY_RELEASED)
        self.assertEqual(again.generation, 2)
        self.assertEqual(self.state_bytes(), after)
        self.assertOutcome(self.release(self.request.identity, fwa.new_owner_token()), fwa.REFUSED,
                           [fwa.OWNER_NOT_AUTHORIZED])
        view = self.view()
        self.assertEqual((view.active, view.released), ((), (("camp", "n1", 1),)))
        self.assertEqual(view.resources[2], ("slots", 0, 2))


# ---------------------------------------------------------------------------
# Write ownership
# ---------------------------------------------------------------------------

class WriteOwnershipTest(_StateRootCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.assertOutcome(self.reserve(_request("owner", writes=[("alpha", "src")]), fwa.new_owner_token()),
                           fwa.RESERVED)

    def test_equal_ancestor_and_descendant_conflict(self):
        for index, path in enumerate(("src", "src/app", "src/app/deep.py", ".")):
            self.assertOutcome(self.reserve(_request(f"c{index}", writes=[("alpha", path)]), fwa.new_owner_token()),
                               fwa.WAITING, [fwa.WRITE_PATH_CONFLICT])

    def test_siblings_prefixes_and_other_projects_do_not_conflict(self):
        for index, (project, path) in enumerate((("alpha", "src2"), ("alpha", "docs/src"), ("beta", "src"))):
            self.assertOutcome(self.reserve(_request(f"ok{index}", writes=[(project, path)]), fwa.new_owner_token()),
                               fwa.RESERVED)

    def test_case_aliases_follow_the_platform_key(self):
        result = self.reserve(_request("case", writes=[("alpha", "SRC/App")]), fwa.new_owner_token())
        if os.name == "nt":
            self.assertOutcome(result, fwa.WAITING, [fwa.WRITE_PATH_CONFLICT])
        else:
            self.assertOutcome(result, fwa.RESERVED)

    def test_project_paths_are_never_touched(self):
        self.assertFalse(os.path.exists(PROJECT_BASE))


# ---------------------------------------------------------------------------
# Durable state: corruption, reopening, interruption
# ---------------------------------------------------------------------------

class StateIntegrityTest(_StateRootCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.token = fwa.new_owner_token()
        self.request = _request(resources=[("cpu", 3)])
        self.assertOutcome(self.reserve(self.request, self.token), fwa.RESERVED)

    def _assert_all_fail_closed(self, reason):
        before = self.state_bytes() if self.state_path().exists() else None
        self.assertOutcome(self.view(), fwa.FAILED_CLOSED, [reason])
        self.assertOutcome(self.reserve(_request("n2", resources=[("cpu", 1)]), fwa.new_owner_token()),
                           fwa.FAILED_CLOSED, [reason])
        self.assertOutcome(self.release(self.request.identity, self.token), fwa.FAILED_CLOSED, [reason])
        if before is not None:
            self.assertEqual(self.state_bytes(), before, "fail-closed operations must never repair or rewrite")

    def _rewrite(self, mutate, *, fix_digest: bool):
        payload = json.loads(self.state_bytes().decode("utf-8"))
        mutate(payload)
        if fix_digest:
            payload["digest"] = _canonical_digest(payload)
        self.state_path().write_text(json.dumps(payload), encoding="utf-8")

    def test_reopen_reads_committed_state_without_tokens(self):
        view = self.view()
        self.assertEqual((view.outcome, view.generation, view.active), (fwa.OBSERVED, 1, (("camp", "n1", 1),)))
        raw = self.state_bytes()
        self.assertNotIn(self.token.encode("ascii"), raw, "the owner token must never be persisted")
        payload = json.loads(raw.decode("utf-8"))
        self.assertEqual(payload["digest"], _canonical_digest(payload))
        self.assertEqual(set(payload["records"][0]), {
            "campaign_id", "node_id", "attempt", "status", "content_fingerprint", "owner_digest", "resources",
            "providers", "writes", "reserved_generation", "released_generation",
        }, "no expiry/heartbeat field exists that could be read as permission to write")
        self.assertOutcome(self.reserve(self.request, self.token), fwa.ALREADY_RESERVED)

    def test_truncated_or_garbage_state(self):
        raw = self.state_bytes()
        for broken in (raw[: len(raw) // 2], b"", b"\xff\xfe\x00", b"[]", b"null"):
            self.state_path().write_bytes(broken)
            self._assert_all_fail_closed(fwa.STATE_CORRUPT)

    def test_digest_mismatch(self):
        def bump(payload):
            payload["records"][0]["resources"] = [["cpu", 1]]
        self._rewrite(bump, fix_digest=False)
        self._assert_all_fail_closed(fwa.STATE_CORRUPT)

    def test_consistent_digest_but_inconsistent_content(self):
        def bad_fingerprint(payload):
            payload["records"][0]["resources"] = [["cpu", 1]]
        self._rewrite(bad_fingerprint, fix_digest=True)
        self._assert_all_fail_closed(fwa.STATE_CORRUPT)

    def test_over_capacity_and_control(self):
        original = self.state_bytes()

        def clone(payload):
            twin = dict(payload["records"][0], node_id="n2")
            payload["records"].append(twin)
        self._rewrite(clone, fix_digest=True)  # 3 + 3 cpu > 4
        self._assert_all_fail_closed(fwa.STATE_CORRUPT)
        # Control: the same edit within capacity loads, so the refusal above
        # comes from the capacity invariant, not from the digest recipe.
        self.state_path().write_bytes(original)
        token = fwa.new_owner_token()
        self.assertOutcome(self.release(self.request.identity, self.token), fwa.RELEASED)
        self.assertOutcome(self.reserve(_request("n3", resources=[("cpu", 2)]), token), fwa.RESERVED)

        def clone_small(payload):
            twin = dict(payload["records"][-1], node_id="n4")
            payload["records"].append(twin)
        self._rewrite(clone_small, fix_digest=True)
        self.assertEqual(self.view().active, (("camp", "n3", 1), ("camp", "n4", 1)))

    def test_overlapping_active_writes_in_state(self):
        token = fwa.new_owner_token()
        self.assertOutcome(self.reserve(_request("w1", writes=[("alpha", "src")]), token), fwa.RESERVED)

        def clone(payload):
            twin = dict(payload["records"][-1], node_id="w2")
            payload["records"].append(twin)
        self._rewrite(clone, fix_digest=True)
        self._assert_all_fail_closed(fwa.STATE_CORRUPT)

    def test_duplicate_keys_and_non_finite_numbers(self):
        text = self.state_bytes().decode("utf-8")
        self.state_path().write_text(text.replace('"generation":', '"generation":1,"generation":', 1),
                                     encoding="utf-8")
        self._assert_all_fail_closed(fwa.STATE_CORRUPT)
        payload = json.loads(text)
        self.state_path().write_text(text.replace(f'"generation":{payload["generation"]}', '"generation":NaN', 1),
                                     encoding="utf-8")
        self._assert_all_fail_closed(fwa.STATE_CORRUPT)

    def test_inventory_is_bound_to_the_root(self):
        other = _inventory(dict(INVENTORY_SPEC, resources=[["cpu", 8], ["gpu", 1], ["slots", 2]]))
        before = self.state_bytes()
        self.assertOutcome(fwa.inspect_state(self.root, other), fwa.FAILED_CLOSED, [fwa.INVENTORY_MISMATCH])
        self.assertOutcome(fwa.reserve(self.root, other, _request("n2", resources=[("cpu", 5)]),
                                       fwa.new_owner_token()), fwa.FAILED_CLOSED, [fwa.INVENTORY_MISMATCH])
        self.assertOutcome(fwa.initialize_state(self.root, other), fwa.FAILED_CLOSED, [fwa.INVENTORY_MISMATCH])
        again = fwa.initialize_state(self.root, self.inv)
        self.assertEqual((again.outcome, again.generation), (fwa.ALREADY_INITIALIZED, 1))
        self.assertEqual(self.state_bytes(), before)

    def test_missing_state_has_no_default_and_creates_nothing(self):
        empty = self.base / "empty-root"
        empty.mkdir()
        token = fwa.new_owner_token()
        self.assertOutcome(fwa.reserve(empty, self.inv, _request(resources=[("cpu", 1)]), token),
                           fwa.FAILED_CLOSED, [fwa.STATE_MISSING])
        self.assertOutcome(fwa.release(empty, self.inv, fwa.ReservationIdentity("camp", "n1", 1), token),
                           fwa.FAILED_CLOSED, [fwa.STATE_MISSING])
        self.assertOutcome(fwa.inspect_state(empty, self.inv), fwa.FAILED_CLOSED, [fwa.STATE_MISSING])
        self.assertEqual(os.listdir(empty), [])
        self.state_path().unlink()
        self._assert_all_fail_closed(fwa.STATE_MISSING)

    def test_root_must_stay_dedicated(self):
        (self.root / "notes.txt").write_text("foreign", encoding="utf-8")
        self._assert_all_fail_closed(fwa.STATE_ROOT_NOT_DEDICATED)
        (self.root / "notes.txt").unlink()
        (self.root / "nested").mkdir()
        self._assert_all_fail_closed(fwa.STATE_ROOT_NOT_DEDICATED)
        shared = self.base / "shared"
        shared.mkdir()
        (shared / "item.json").write_text("{}", encoding="utf-8")
        self.assertOutcome(fwa.initialize_state(shared, self.inv), fwa.FAILED_CLOSED, [fwa.STATE_ROOT_NOT_DEDICATED])
        self.assertEqual(os.listdir(shared), ["item.json"], "no lock file may be created in a foreign root")

    def test_leftover_temp_file_fails_closed_until_operator_removes_it(self):
        leftover = self.root / (fwa.TMP_PREFIX + "manual.tmp")
        leftover.write_bytes(b"{partial")
        self._assert_all_fail_closed(fwa.STATE_INTERRUPTED_WRITE)
        self.assertOutcome(fwa.initialize_state(self.root, self.inv), fwa.FAILED_CLOSED,
                           [fwa.STATE_INTERRUPTED_WRITE])
        self.assertTrue(leftover.exists(), "the leftover must never be removed automatically")
        leftover.unlink()
        self.assertEqual(self.view().active, (("camp", "n1", 1),))

    def test_failed_commit_leaves_previous_state(self):
        before = self.state_bytes()
        with mock.patch.object(fwa.os, "replace", side_effect=OSError(5, "simulated I/O error")):
            result = self.reserve(_request("n2", resources=[("cpu", 1)]), fwa.new_owner_token())
        self.assertOutcome(result, fwa.FAILED_CLOSED, [fwa.COMMIT_FAILED])
        self.assertFalse(result.reserved)
        self.assertEqual(self.state_bytes(), before)
        self.assertEqual(self.tmp_leftovers(), [])
        self.assertOutcome(self.reserve(_request("n2", resources=[("cpu", 1)]), fwa.new_owner_token()),
                           fwa.RESERVED)


# ---------------------------------------------------------------------------
# Interprocess lock
# ---------------------------------------------------------------------------

class LockTest(_StateRootCase):
    def setUp(self):
        super().setUp()
        self.init()

    def test_lock_held_by_another_process_fails_closed_within_bound(self):
        before = self.state_bytes()
        barrier, procs = self.start_children([{"name": "holder", "mode": "hold_lock"}])
        started = time.monotonic()
        result = self.reserve(_request(resources=[("cpu", 1)]), fwa.new_owner_token(), lock_timeout_seconds=0.5)
        elapsed = time.monotonic() - started
        self.assertOutcome(result, fwa.FAILED_CLOSED, [fwa.LOCK_UNAVAILABLE])
        self.assertGreaterEqual(elapsed, 0.45)
        self.assertLess(elapsed, 10)
        self.assertOutcome(fwa.inspect_state(self.root, self.inv, lock_timeout_seconds=0.2), fwa.FAILED_CLOSED,
                           [fwa.LOCK_UNAVAILABLE])
        self.assertEqual(self.state_bytes(), before)
        self.open_barrier(barrier)
        code, payload, err = self.collect(procs)["holder"]
        self.assertEqual((code, payload), (0, {"held": True}), err)
        self.assertOutcome(self.reserve(_request(resources=[("cpu", 1)]), fwa.new_owner_token()), fwa.RESERVED)

    def test_second_handle_in_the_same_process_is_excluded_by_the_os_lock(self):
        holder = queue.QueueLock(self.root)
        holder.acquire(blocking=False)
        try:
            self.assertOutcome(self.reserve(_request(resources=[("cpu", 1)]), fwa.new_owner_token(),
                                            lock_timeout_seconds=0.2), fwa.FAILED_CLOSED, [fwa.LOCK_UNAVAILABLE])
        finally:
            holder.release()

    def test_lock_io_error_is_uncertain(self):
        before = self.state_bytes()
        with mock.patch.object(queue.QueueLock, "acquire", side_effect=PermissionError(13, "denied")):
            self.assertOutcome(self.reserve(_request(resources=[("cpu", 1)]), fwa.new_owner_token()),
                               fwa.FAILED_CLOSED, [fwa.LOCK_UNCERTAIN])
        self.assertEqual(self.state_bytes(), before)


# ---------------------------------------------------------------------------
# Contending independent processes
# ---------------------------------------------------------------------------

class CrossProcessContentionTest(_StateRootCase):
    def setUp(self):
        super().setUp()
        self.init()

    def test_capacity_is_never_oversubscribed(self):
        specs = [{"name": f"p{i}", "identity": ["camp", f"n{i}", 1], "token": fwa.new_owner_token(),
                  "resources": [["slots", 1]]} for i in range(6)]
        results = self.run_children(specs)
        outcomes = sorted(r["outcome"] for r in results.values())
        self.assertEqual(outcomes, [fwa.RESERVED] * 2 + [fwa.WAITING] * 4)
        for payload in results.values():
            if payload["outcome"] == fwa.WAITING:
                self.assertEqual(payload["reasons"], [fwa.RESOURCE_SATURATED])
        view = self.view()
        self.assertEqual((view.generation, len(view.active), view.resources[2]), (2, 2, ("slots", 2, 2)))
        winners = {(r["campaign_id"], r["node_id"], r["attempt"]) for r in results.values()
                   if r["outcome"] == fwa.RESERVED}
        self.assertEqual(set(view.active), winners)

    def test_multi_resource_contention_is_all_or_nothing(self):
        specs = [
            {"name": "x", "identity": ["camp", "x", 1], "token": fwa.new_owner_token(),
             "resources": [["gpu", 1]], "providers": [["codex", 1]]},
            {"name": "y", "identity": ["camp", "y", 1], "token": fwa.new_owner_token(), "resources": [["gpu", 1]]},
            {"name": "z", "identity": ["camp", "z", 1], "token": fwa.new_owner_token(), "providers": [["codex", 1]]},
        ]
        results = self.run_children(specs)
        winners = {name for name, r in results.items() if r["outcome"] == fwa.RESERVED}
        self.assertIn(winners, ({"x"}, {"y", "z"}))
        for name, payload in results.items():
            self.assertIn(payload["outcome"], (fwa.RESERVED, fwa.WAITING), name)
        view = self.view()
        self.assertEqual(view.resources[1], ("gpu", 1, 1))
        self.assertEqual(view.providers[1], ("codex", 1, 1))
        self.assertEqual({a[1] for a in view.active}, winners)

    def test_overlapping_writes_admit_exactly_one(self):
        specs = [
            {"name": "src", "identity": ["camp", "src", 1], "token": fwa.new_owner_token(),
             "writes": [["alpha", "src"]]},
            {"name": "app", "identity": ["camp", "app", 1], "token": fwa.new_owner_token(),
             "writes": [["alpha", "src/app"]]},
            {"name": "docs", "identity": ["camp", "docs", 1], "token": fwa.new_owner_token(),
             "writes": [["alpha", "docs"]]},
        ]
        results = self.run_children(specs)
        self.assertEqual(results["docs"]["outcome"], fwa.RESERVED)
        pair = sorted((results["src"]["outcome"], results["app"]["outcome"]))
        self.assertEqual(pair, [fwa.RESERVED, fwa.WAITING])
        loser = results["src"] if results["src"]["outcome"] == fwa.WAITING else results["app"]
        self.assertEqual(loser["reasons"], [fwa.WRITE_PATH_CONFLICT])
        self.assertEqual(len(self.view().active), 2)

    def test_concurrent_repeats_of_one_request_reserve_once(self):
        token = fwa.new_owner_token()
        specs = [{"name": f"r{i}", "identity": ["camp", "same", 1], "token": token, "resources": [["cpu", 2]],
                  "writes": [["beta", "out"]]} for i in range(4)]
        results = self.run_children(specs)
        outcomes = sorted(r["outcome"] for r in results.values())
        self.assertEqual(outcomes, [fwa.ALREADY_RESERVED] * 3 + [fwa.RESERVED])
        view = self.view()
        self.assertEqual((view.generation, view.active, view.resources[0]), (1, (("camp", "same", 1),),
                                                                            ("cpu", 2, 4)))

    def test_concurrent_identity_collision_is_refused(self):
        token = fwa.new_owner_token()
        specs = [
            {"name": "a", "identity": ["camp", "dup", 1], "token": token, "resources": [["cpu", 1]]},
            {"name": "b", "identity": ["camp", "dup", 1], "token": token, "resources": [["cpu", 2]]},
        ]
        results = self.run_children(specs)
        outcomes = sorted((r["outcome"], tuple(r["reasons"])) for r in results.values())
        self.assertEqual(outcomes, [(fwa.REFUSED, (fwa.IDENTITY_CONTENT_MISMATCH,)), (fwa.RESERVED, ())])
        self.assertEqual(len(self.view().active), 1)

    def test_reopen_from_another_process(self):
        self.assertOutcome(self.reserve(_request("n1", resources=[("cpu", 1)]), fwa.new_owner_token()), fwa.RESERVED)
        payload = self.run_children([{"name": "reader", "mode": "inspect"}])["reader"]
        self.assertEqual((payload["outcome"], payload["generation"], payload["active"]),
                         (fwa.OBSERVED, 1, [["camp", "n1", 1]]))
        self.assertIs(payload["authorizes_execution"], False)


class InterruptionTest(_StateRootCase):
    def setUp(self):
        super().setUp()
        self.init()

    def test_death_before_commit_leaves_previous_state_and_fails_closed(self):
        token = fwa.new_owner_token()
        survivor = _request("survivor", resources=[("cpu", 1)])
        self.assertOutcome(self.reserve(survivor, token), fwa.RESERVED)
        before = self.state_bytes()
        barrier, procs = self.start_children([{"name": "victim", "mode": "crash_before_replace",
                                               "identity": ["camp", "victim", 1], "token": fwa.new_owner_token(),
                                               "resources": [["cpu", 1]]}])
        self.open_barrier(barrier)
        code, payload, err = self.collect(procs)["victim"]
        self.assertEqual((code, payload), (17, None), err)
        self.assertEqual(self.state_bytes(), before, "an interrupted commit must not alter committed state")
        leftovers = self.tmp_leftovers()
        self.assertEqual(len(leftovers), 1)
        self.assertOutcome(self.view(), fwa.FAILED_CLOSED, [fwa.STATE_INTERRUPTED_WRITE])
        self.assertOutcome(self.reserve(_request("other", resources=[("cpu", 1)]), fwa.new_owner_token()),
                           fwa.FAILED_CLOSED, [fwa.STATE_INTERRUPTED_WRITE])
        self.assertOutcome(self.release(survivor.identity, token), fwa.FAILED_CLOSED, [fwa.STATE_INTERRUPTED_WRITE])
        self.assertEqual(self.tmp_leftovers(), leftovers, "nothing may clean up the evidence automatically")
        self.assertEqual(self.state_bytes(), before)
        # Explicit operator action, outside this module:
        (self.root / leftovers[0]).unlink()
        view = self.view()
        self.assertEqual((view.outcome, view.active), (fwa.OBSERVED, (("camp", "survivor", 1),)))

    def test_dead_owner_keeps_its_reservation(self):
        token = fwa.new_owner_token()
        results = self.run_children([{"name": "ghost", "mode": "exit_after_reserve", "identity": ["camp", "ghost", 1],
                                      "token": token, "resources": [["slots", 2]], "writes": [["alpha", "src"]]}])
        self.assertEqual(results["ghost"]["outcome"], fwa.RESERVED)
        # The owner process is gone; its OS lock is gone; its reservation is not.
        self.assertEqual(self.view().active, (("camp", "ghost", 1),))
        self.assertOutcome(self.reserve(_request("next", resources=[("slots", 1)]), fwa.new_owner_token()),
                           fwa.WAITING, [fwa.RESOURCE_SATURATED])
        self.assertOutcome(self.reserve(_request("writer", writes=[("alpha", "src/app")]), fwa.new_owner_token()),
                           fwa.WAITING, [fwa.WRITE_PATH_CONFLICT])
        identity = fwa.ReservationIdentity("camp", "ghost", 1)
        self.assertOutcome(self.release(identity, fwa.new_owner_token()), fwa.REFUSED, [fwa.OWNER_NOT_AUTHORIZED])
        self.assertEqual(self.view().active, (("camp", "ghost", 1),))
        self.assertOutcome(self.release(identity, token), fwa.RELEASED)
        self.assertOutcome(self.reserve(_request("next", resources=[("slots", 1)]), fwa.new_owner_token()),
                           fwa.RESERVED)


# ---------------------------------------------------------------------------
# Isolation and zero authority
# ---------------------------------------------------------------------------

def _tree(base: Path, exclude: Path) -> dict:
    snapshot = {}
    for dirpath, dirnames, filenames in os.walk(base):
        current = Path(dirpath)
        if current == exclude or exclude in current.parents:
            dirnames[:] = []
            continue
        for name in dirnames + filenames:
            path = current / name
            if path == exclude:
                continue
            stat_result = path.stat()
            snapshot[str(path.relative_to(base))] = (path.is_dir(), stat_result.st_size, stat_result.st_mtime_ns)
    return snapshot


class IsolationTest(_StateRootCase):
    def _lifecycle(self):
        self.init()
        token = fwa.new_owner_token()
        request = _request(resources=[("cpu", 1)], providers=[("claude", 1)], writes=[("alpha", "src")])
        self.assertOutcome(self.reserve(request, token), fwa.RESERVED)
        self.assertOutcome(self.reserve(request, token), fwa.ALREADY_RESERVED)
        self.assertOutcome(self.reserve(_request("w", writes=[("alpha", "src/x")]), fwa.new_owner_token()),
                           fwa.WAITING, [fwa.WRITE_PATH_CONFLICT])
        self.assertOutcome(self.reserve(_request("bad", writes=[("alpha", "../x")]), fwa.new_owner_token()),
                           fwa.REFUSED, [fwa.WRITE_PATH_TRAVERSAL])
        self.assertOutcome(self.release(request.identity, token), fwa.RELEASED)
        self.assertEqual(self.view().outcome, fwa.OBSERVED)
        return token

    def test_writes_only_inside_the_authorized_root(self):
        project_existed = os.path.exists(PROJECT_BASE)
        cwd_before = sorted(os.listdir(os.getcwd()))
        before = _tree(self.base, self.root)
        self._lifecycle()
        self.assertEqual(_tree(self.base, self.root), before)
        self.assertEqual(sorted(os.listdir(self.root)), sorted([fwa.STATE_FILENAME, fwa.LOCK_FILENAME]))
        self.assertEqual(os.path.exists(PROJECT_BASE), project_existed)
        self.assertEqual(sorted(os.listdir(os.getcwd())), cwd_before)

    def test_no_execution_service_is_called(self):
        def forbidden(*args, **kwargs):
            raise AssertionError("execution/network service called")
        patches = [
            mock.patch.object(subprocess, "Popen", side_effect=forbidden),
            mock.patch.object(subprocess, "run", side_effect=forbidden),
            mock.patch.object(os, "system", side_effect=forbidden),
            mock.patch.object(socket, "socket", side_effect=forbidden),
            mock.patch.object(socket, "create_connection", side_effect=forbidden),
        ]
        if hasattr(os, "startfile"):
            patches.append(mock.patch.object(os, "startfile", side_effect=forbidden))
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)
        self._lifecycle()

    def test_module_imports_and_names(self):
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        imported, names = set(), set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                if node.module == "scripts.ai":
                    imported |= {f"scripts.ai.{alias.name}" for alias in node.names}
                else:
                    imported.add(node.module)
            elif isinstance(node, ast.Name):
                names.add(node.id)
            elif isinstance(node, ast.Attribute):
                names.add(node.attr)
        allowed = {
            "__future__", "hashlib", "hmac", "json", "math", "os", "re", "secrets", "stat", "tempfile", "time",
            "dataclasses", "pathlib", "typing", "scripts.ai.claude_queue", "scripts.ai.fabric_scheduler_conflicts",
            "scripts.ai.fabric_scheduler_contract", "claude_queue", "fabric_scheduler_conflicts",
            "fabric_scheduler_contract",
        }
        self.assertLessEqual(imported, allowed)
        forbidden = {
            "subprocess", "socket", "Popen", "system", "startfile", "fork", "execv", "spawnv", "urllib", "http",
            "requests", "threading", "multiprocessing", "claude_runner", "runner_pipeline", "runner_providers",
            "fabric_director", "DirLease", "environ", "getenv",
        }
        self.assertEqual(names & forbidden, set())
        # The proven primitives are the ones actually used.
        self.assertLessEqual({"QueueLock", "QueueLockError", "target_key", "encloses", "overlaps"}, names)

    def test_results_cannot_claim_authority_or_leak_inputs(self):
        self.init()
        token = fwa.new_owner_token()
        result = self.reserve(_request(writes=[("alpha", "secret-dir")]), token)
        self.assertOutcome(result, fwa.RESERVED)
        payload = result.to_dict()
        text = json.dumps(payload)
        self.assertNotIn(token, text)
        self.assertNotIn("secret-dir", text)
        self.assertEqual(payload["marker"], fwa.ADMISSION_MARKER)
        for flag in ("certified", "authorizes_execution", "director_authorization", "write_authorized",
                     "dispatch_allowed", "provider_process_allowed"):
            self.assertIs(payload[flag], False, flag)
            with self.assertRaises(TypeError):
                dataclasses.replace(result, **{flag: True})
        view_text = json.dumps(self.view().to_dict())
        self.assertNotIn(token, view_text)
        self.assertNotIn("secret-dir", view_text)


if __name__ == "__main__":
    unittest.main()
