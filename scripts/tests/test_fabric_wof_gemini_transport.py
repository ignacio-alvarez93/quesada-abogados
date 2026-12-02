"""FAB-WOF-03B: governed Gemini Developer API transport and transport-level
benchmark.

Every HTTP answer comes from `RecordedExchange` (hand-written envelopes) or
an in-test fake connection; the network is patched to fail in every test and
`LIVE_HTTPS_ENABLED` stays False except where a test patches it together
with a fake connection factory. Inference runs through the REAL WOF-03A
engine, context through the REAL WOF-02A assembler/projection, budgets
through the REAL FCP-10B-02 evaluator and usage through the REAL WOF-07A
receipts; none is mocked. The API key is synthetic. Nothing is skipped.
"""

import ast
import copy
import dataclasses
import hashlib
import http.client
import json
import os
import pickle
import re
import socket
import ssl
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from scripts.ai import fabric_resource_quota_budget as bg
from scripts.ai import fabric_resource_quota_contract as qc
from scripts.ai import fabric_wof_context as ctx
from scripts.ai import fabric_wof_contract as wof
from scripts.ai import fabric_wof_gemini as g
from scripts.ai import fabric_wof_gemini_transport as t
from scripts.ai import fabric_wof_usage as wu
from scripts.ai import runner_providers as rprov

MODULE_PATH = Path(t.__file__)
BASELINE = "fcce54de4c2f1a1cbccc30f32be8abcfa37280aa"
WORKTREE = str(Path(tempfile.gettempdir()).resolve() / "wof-03b-synthetic-worktree-never-touched")
# Synthetic host labels and key for tests only; not real values.
MODEL = "gemini-test-model-a"
KEY = "fake-gemini-key-for-tests-0001"
OBJECTIVE_ID = "obj-wof-03b"
EXCERPT = g.ContextItem("src/feature.py", g.CONTEXT_SOURCE_EXCERPT, "def parse(value):\n    return value")
FULL_USAGE = {"promptTokenCount": 1200, "candidatesTokenCount": 350}


def gen_request(**overrides) -> g.InferenceRequest:
    base = dict(
        request_id="req-0001", operation=g.OP_GENERATE_WO_DRAFT, objective_id=OBJECTIVE_ID,
        objective="Añadir un validador de fechas ISO en src/feature.py con pruebas.", baseline_sha=BASELINE,
        host_policy=g.synthetic_host_policy(WORKTREE), target=g.InferenceTarget(g.GEMINI_PROVIDER_ID, MODEL),
        draft_id="wo-0001", created_at_utc="2026-12-01T08:00:00+00:00",
    )
    base.update(overrides)
    return g.InferenceRequest(**base)


def review_draft() -> wof.WorkOrderDraft:
    content = {k: tuple(v) if isinstance(v, list) else v for k, v in g.synthetic_draft_content().items()}
    return wof.WorkOrderDraft(
        objective_id=OBJECTIVE_ID, draft_id="wo-0001", version=1, parent_digest=None, baseline_sha=BASELINE,
        provenance=wof.DraftProvenance(source="HUMAN"), **content,
    )


def review_request() -> g.InferenceRequest:
    return g.InferenceRequest(
        request_id="req-0002", operation=g.OP_REVIEW_WO_DRAFT, objective_id=OBJECTIVE_ID,
        objective="Revisar el borrador del validador de fechas.", baseline_sha=BASELINE,
        host_policy=g.synthetic_host_policy(WORKTREE), target=g.InferenceTarget(g.GEMINI_PROVIDER_ID, MODEL),
        review_draft=review_draft(),
    )


def answer(payload=None) -> str:
    return g.json_body(payload if payload is not None else g.generation_payload(g.synthetic_draft_content()))


def ok(text=None, *, usage=FULL_USAGE, finish=t.FINISH_STOP, elapsed_ms=None) -> t.HttpResult:
    body = t.generate_content_envelope((answer() if text is None else text,), finish_reason=finish,
                                       usage_metadata=usage)
    return t.HttpResult(status=200, body=body, elapsed_ms=elapsed_ms)


def raw(body: bytes) -> t.HttpResult:
    return t.HttpResult(status=200, body=body)


def inputs(request=None, *, items=(EXCERPT,), policy=None, reserved=None) -> dict:
    request = request or gen_request()
    policy = policy or t.governed_policy()
    package, projection_policy = t.synthetic_context_package(
        objective_id=request.objective_id, request_id=request.request_id, baseline_sha=request.baseline_sha,
        items=items,
    )
    budget = t.synthetic_budget(reserved_output_tokens=reserved or 4096)
    # An authorization needs explicit limits: fall back to the governed ones.
    auth_policy = policy if policy.max_output_tokens and policy.timeout_seconds else t.governed_policy()
    authorization = t.synthetic_authorization(request, auth_policy, package, budget)
    return dict(request=request, policy=policy, authorization=authorization, package=package,
                projection_policy=projection_policy, budget=budget)


def run(script=None, *, base=None, transport=None, clock=None, **overrides):
    fields = dict(base or inputs())
    fields.update(overrides)
    exchange = t.RecordedExchange(script if script is not None else (ok(),))
    if transport is None:
        transport = t.GeminiApiTransport(exchange, t.ApiCredential(KEY))
    request, policy = fields.pop("request"), fields.pop("policy")
    outcome = t.run_governed_inference(request, policy, transport=transport, clock=clock, **fields)
    return outcome, exchange, transport


def codes(outcome) -> set:
    return {f.code for f in outcome.findings}


def call(**overrides) -> g.TransportCall:
    prompt = overrides.pop("prompt_text", "hola")
    if "prompt_sha256" not in overrides:
        overrides["prompt_sha256"] = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    base = dict(
        provider_id=g.GEMINI_PROVIDER_ID, model_id=MODEL, operation=g.OP_GENERATE_WO_DRAFT, prompt_text=prompt,
        response_schema_json="{}", timeout_seconds=30, max_output_tokens=100, max_response_bytes=1000, attempt=1,
    )
    base.update(overrides)
    return g.TransportCall(**base)


class NoNetworkTestCase(unittest.TestCase):
    """Any real socket, DNS, HTTP connection or URL open fails the test."""

    def setUp(self):
        for target, name in ((socket, "socket"), (socket, "create_connection"), (socket, "getaddrinfo"),
                             (http.client, "HTTPSConnection"), (http.client, "HTTPConnection"),
                             (urllib.request, "urlopen")):
            patcher = mock.patch.object(target, name, side_effect=AssertionError("network"))
            patcher.start()
            self.addCleanup(patcher.stop)

    def assertBlocked(self, outcome, exchange, transport, *expected):
        self.assertEqual(outcome.status, t.STATUS_BLOCKED)
        self.assertEqual(outcome.decision.category, t.DECISION_BLOCKED)
        self.assertEqual(outcome.http_requests, 0)
        self.assertEqual(outcome.billing_status, t.BILLING_NOT_APPLICABLE)
        self.assertEqual(exchange.requests, [])
        if type(transport) is t.GeminiApiTransport:
            self.assertEqual(transport.complete_calls, 0)
        for code in expected:
            self.assertIn(code, codes(outcome))


# ---------------------------------------------------------------------------
# End to end through the real engine and the exported context
# ---------------------------------------------------------------------------

class GovernedFlowTests(NoNetworkTestCase):
    def test_generation_completes_with_one_recorded_request(self):
        outcome, exchange, transport = run()
        self.assertEqual(outcome.status, t.STATUS_SENT)
        self.assertEqual(outcome.decision.category, t.DECISION_COMPLETED)
        self.assertFalse(outcome.decision.host_may_retry)
        self.assertEqual((outcome.http_requests, len(exchange.requests), transport.complete_calls), (1, 1, 1))
        inference = outcome.inference
        self.assertEqual((inference.inference_status, inference.output_status, inference.draft_status),
                         (g.INFERENCE_COMPLETED, g.OUTPUT_SCHEMA_VALID, g.DRAFT_VALID))
        self.assertIsInstance(inference.draft, wof.WorkOrderDraft)
        self.assertEqual(inference.draft.provenance.generator, g.GEMINI_PROVIDER_ID)
        self.assertEqual(inference.draft.provenance.generator_model, MODEL)
        self.assertEqual(inference.attempts, 1)
        self.assertEqual(inference.timeout_enforcement, g.TIMEOUT_NOT_GUARANTEED)
        self.assertEqual(outcome.findings, ())
        self.assertEqual(outcome.billing_status, t.BILLING_UNKNOWN_NOT_CLAIMED)
        self.assertFalse(outcome.live_exchange)

    def test_recorded_http_request_is_the_fixed_endpoint_without_key_in_url_body_or_repr(self):
        outcome, exchange, _ = run()
        request = exchange.requests[0]
        self.assertIsNone(t.http_request_refusal(request))
        self.assertEqual((request.method, request.host, request.port),
                         ("POST", "generativelanguage.googleapis.com", 443))
        self.assertEqual(request.path, f"/v1beta/models/{MODEL}:generateContent")
        self.assertEqual(request.timeout_seconds, 120)
        self.assertEqual(request.max_response_bytes, t.envelope_cap(16_384))
        self.assertNotIn(t.API_KEY_HEADER, dict(request.headers))
        self.assertEqual(dict(request.wire_headers())[t.API_KEY_HEADER], KEY)
        for text in (request.path, repr(request), str(request.headers)):
            self.assertNotIn(KEY, text)
        self.assertNotIn(KEY.encode(), request.body)
        body = json.loads(request.body.decode("utf-8"))
        self.assertEqual(set(body), {"contents", "generationConfig"})
        self.assertEqual(body["generationConfig"],
                         {"candidateCount": 1, "maxOutputTokens": 4096, "responseMimeType": "application/json"})
        self.assertEqual(len(body["contents"]), 1)
        self.assertEqual(body["contents"][0]["role"], "user")
        prompt = body["contents"][0]["parts"][0]["text"]
        self.assertEqual(hashlib.sha256(prompt.encode("utf-8")).hexdigest(), outcome.inference.prompt_sha256)
        # The exported context reached the prompt through the verified projection.
        self.assertIn("def parse(value):", prompt)
        self.assertIn("SOURCE_EXCERPT src/feature.py", prompt)
        self.assertEqual(request.body_sha256, hashlib.sha256(request.body).hexdigest())

    def test_review_completes_with_a_valid_candidate_revision(self):
        base = inputs(review_request())
        draft = base["request"].review_draft
        payload = g.review_payload(
            wof.draft_digest(draft), g.REVIEW_NEEDS_CHANGES,
            findings=({"severity": "MINOR", "field": "invariants", "message": "Falta un invariante"},),
            proposed_changes={"invariants": ["No cambiar APIs públicas existentes", "Compatibilidad con 3.10"]},
        )
        outcome, exchange, _ = run((ok(g.json_body(payload)),), base=base)
        self.assertEqual(outcome.decision.category, t.DECISION_COMPLETED)
        self.assertEqual(outcome.inference.draft_status, g.DRAFT_VALID)
        self.assertFalse(outcome.inference.review.certified)
        self.assertFalse(outcome.inference.review.applied)
        self.assertEqual(len(exchange.requests), 1)

    def test_known_usage_is_a_host_normalized_receipt_with_include_cache_semantics(self):
        usage = {"promptTokenCount": 1200, "candidatesTokenCount": 350, "cachedContentTokenCount": 100,
                 "totalTokenCount": 1650}
        outcome, _, _ = run((ok(usage=usage),))
        self.assertEqual(outcome.usage_status, g.USAGE_KNOWN)
        receipt = outcome.inference.usage_receipts[0]
        self.assertEqual(receipt.source, wu.SOURCE_HOST_NORMALIZED)
        self.assertEqual((receipt.tokens.input_tokens, receipt.tokens.output_tokens,
                          receipt.tokens.cache_read_input_tokens, receipt.tokens.input_semantics),
                         (1200, 350, 100, wu.INPUT_INCLUDES_CACHE))
        self.assertIsNone(receipt.total_cost)
        self.assertEqual(outcome.usage_gaps, ((),))

    def test_measured_exchange_latency_is_reported_only_when_the_exchange_measured_it(self):
        outcome, _, _ = run((ok(elapsed_ms=420),))
        self.assertEqual(outcome.inference.declared_latency_ms, (420,))
        outcome, _, _ = run((ok(),))
        self.assertEqual(outcome.inference.declared_latency_ms, (None,))


# ---------------------------------------------------------------------------
# Preflight: nothing is sent without authority, export, budget and limits
# ---------------------------------------------------------------------------

class AuthorizationTests(NoNetworkTestCase):
    def test_missing_authorization_blocks_before_transport(self):
        self.assertBlocked(*run(authorization=None), "AUTHORIZATION_MISSING")

    def test_nothing_is_sent_by_default(self):
        exchange = t.RecordedExchange((ok(),))
        transport = t.GeminiApiTransport(exchange, t.ApiCredential(KEY))
        outcome = t.run_governed_inference(gen_request(), t.governed_policy(), transport=transport)
        self.assertBlocked(outcome, exchange, transport, "AUTHORIZATION_MISSING", "EXPORT_NOT_AUTHORIZED",
                           "BUDGET_NOT_READY")

    def test_not_granted_or_foreign_bindings_block(self):
        base = inputs()
        auth = base["authorization"]
        cases = (
            (dict(granted=False), "AUTHORIZATION_NOT_GRANTED"),
            (dict(granted="yes"), "AUTHORIZATION_NOT_GRANTED"),
            (dict(request_id="req-other"), "AUTHORIZATION_REQUEST_MISMATCH"),
            (dict(operation=g.OP_REVIEW_WO_DRAFT), "AUTHORIZATION_REQUEST_MISMATCH"),
            (dict(model_id="gemini-test-model-b"), "AUTHORIZATION_MODEL_MISMATCH"),
            (dict(destination="other-destination"), "AUTHORIZATION_DESTINATION_MISMATCH"),
            (dict(package_digest="0" * 64), "AUTHORIZATION_PACKAGE_MISMATCH"),
            (dict(budget_request_fingerprint="0" * 64), "AUTHORIZATION_BUDGET_MISMATCH"),
            (dict(max_output_tokens=100), "POLICY_EXCEEDS_AUTHORIZATION"),
            (dict(timeout_seconds=30), "POLICY_EXCEEDS_AUTHORIZATION"),
            (dict(max_context_bytes=5), "CONTEXT_EXCEEDS_AUTHORIZATION"),
            (dict(max_output_tokens=0), "AUTHORIZATION_INVALID"),
            (dict(authorization_id="bad id"), "AUTHORIZATION_INVALID"),
            (dict(schema="other"), "AUTHORIZATION_INVALID"),
        )
        for change, code in cases:
            with self.subTest(change=change):
                self.assertBlocked(*run(base=base, authorization=dataclasses.replace(auth, **change)), code)

    def test_model_ids_that_are_not_path_safe_are_refused(self):
        for model in ("models/gemini-x", "gemini-x:generateContent", "../gemini", "gemini x", "Gemini-X",
                      "gemini-x?key=1", "gemini%2Fx"):
            with self.subTest(model=model):
                request = gen_request(target=g.InferenceTarget(g.GEMINI_PROVIDER_ID, model))
                base = inputs(request)
                base["authorization"] = dataclasses.replace(base["authorization"], model_id=model)
                self.assertBlocked(*run(base=base), "MODEL_NOT_ALLOWED")

    def test_target_of_another_provider_is_refused(self):
        request = gen_request(target=g.InferenceTarget("claude", MODEL))
        self.assertBlocked(*run(base=inputs(request)), "TARGET_INVALID")


class ExportTests(NoNetworkTestCase):
    def test_missing_or_closed_export_policy_blocks(self):
        base = inputs()
        self.assertBlocked(*run(base=base, projection_policy=None), "EXPORT_NOT_AUTHORIZED")
        closed = dataclasses.replace(base["projection_policy"], allow_external=False)
        self.assertBlocked(*run(base=base, projection_policy=closed), "EXPORT_NOT_AUTHORIZED")
        foreign = dataclasses.replace(base["projection_policy"], package_digest="f" * 64)
        self.assertBlocked(*run(base=base, projection_policy=foreign), "EXPORT_NOT_AUTHORIZED")

    def test_export_to_another_destination_blocks(self):
        base = inputs()
        other = dataclasses.replace(base["projection_policy"], destination="other-destination")
        self.assertBlocked(*run(base=base, projection_policy=other), "EXPORT_DESTINATION_MISMATCH",
                           "AUTHORIZATION_DESTINATION_MISMATCH")

    def test_raw_request_context_is_refused(self):
        base = inputs()
        base["request"] = dataclasses.replace(base["request"], context=(EXCERPT,))
        self.assertBlocked(*run(base=base), "RAW_CONTEXT_REFUSED")

    def test_tampered_package_is_refused(self):
        base = inputs()
        package = base["package"]
        tampered = dataclasses.replace(package, entries=(dataclasses.replace(package.entries[0], text="evil"),))
        self.assertBlocked(*run(base=base, package=tampered), "EXPORT_INVALID")
        self.assertBlocked(*run(base=base, package=None), "EXPORT_INVALID")

    def test_secret_shaped_context_is_never_exported(self):
        secret = g.ContextItem("src/feature.py", g.CONTEXT_SOURCE_EXCERPT, "password = 'hunter2hunter2'\n")
        base = inputs(items=(secret,))
        self.assertEqual(base["package"].status, ctx.PACKAGE_BLOCKED)
        self.assertBlocked(*run(base=base), "EXPORT_NOT_AUTHORIZED")

    def test_package_of_another_objective_is_refused(self):
        base = inputs()
        other, policy = t.synthetic_context_package(objective_id="obj-other", request_id="req-0001",
                                                    baseline_sha=BASELINE, items=(EXCERPT,))
        auth = dataclasses.replace(base["authorization"], package_digest=other.package_digest)
        self.assertBlocked(*run(base=base, package=other, projection_policy=policy, authorization=auth),
                           "EXPORT_FOREIGN_PACKAGE")


class BudgetTests(NoNetworkTestCase):
    def _with_budget(self, budget):
        base = inputs()
        fingerprint = bg.evaluate_budget(budget).request_fingerprint or "0" * 64
        base["budget"] = budget
        base["authorization"] = dataclasses.replace(base["authorization"], budget_request_fingerprint=fingerprint)
        return base

    def test_missing_budget_blocks(self):
        self.assertBlocked(*run(budget=None), "BUDGET_NOT_READY", "AUTHORIZATION_BUDGET_MISMATCH")

    def test_reservation_below_output_limit_blocks(self):
        self.assertBlocked(*run(base=inputs(reserved=100)), "BUDGET_RESERVATION_INSUFFICIENT")

    def test_reservation_over_the_budget_blocks(self):
        self.assertBlocked(*run(base=inputs(reserved=200_000)), "BUDGET_NOT_READY")

    def test_missing_or_foreign_reservation_blocks(self):
        budget = t.synthetic_budget(reserved_output_tokens=4096)
        self.assertBlocked(*run(base=self._with_budget(dataclasses.replace(budget, reservation=None))),
                           "BUDGET_RESERVATION_MISSING")
        foreign = qc.AdvisoryReservation("gemini-next", "claude", ((qc.UNIT_OUTPUT_TOKENS, 4096),))
        self.assertBlocked(*run(base=self._with_budget(dataclasses.replace(budget, reservation=foreign))),
                           "BUDGET_RESERVATION_FOREIGN", "BUDGET_NOT_BINDING")

    def test_budget_without_evidence_is_not_ready(self):
        budget = dataclasses.replace(t.synthetic_budget(reserved_output_tokens=4096), receipts=())
        self.assertBlocked(*run(base=self._with_budget(budget)), "BUDGET_NOT_READY")


class PolicyAndTransportPreflightTests(NoNetworkTestCase):
    def test_automatic_retry_is_refused(self):
        policy = dataclasses.replace(t.governed_policy(), max_attempts=2)
        self.assertBlocked(*run(base=inputs(policy=policy)), "AUTOMATIC_RETRY_REFUSED")

    def test_timeout_and_output_limit_are_required(self):
        for change, code in ((dict(timeout_seconds=None), "TIMEOUT_REQUIRED"),
                             (dict(timeout_seconds=601), "TIMEOUT_REQUIRED"),
                             (dict(max_output_tokens=None), "OUTPUT_LIMIT_REQUIRED")):
            with self.subTest(change=change):
                policy = dataclasses.replace(t.governed_policy(), **change)
                self.assertBlocked(*run(base=inputs(policy=policy)), code)

    def test_ungoverned_or_missing_transport_is_refused(self):
        scripted = g.ScriptedTransport((g.TransportResponse(body_text=answer()),))
        outcome, exchange, _ = run(transport=scripted)
        self.assertBlocked(outcome, exchange, scripted, "TRANSPORT_NOT_GOVERNED")
        self.assertEqual(scripted.calls, [])
        fields = inputs()
        request, policy = fields.pop("request"), fields.pop("policy")
        outcome = t.run_governed_inference(request, policy, **fields)
        self.assertBlocked(outcome, t.RecordedExchange(()), None, "TRANSPORT_NOT_GOVERNED")

    def test_used_transport_is_refused(self):
        _, exchange, transport = run()
        outcome, _, _ = run(transport=transport)
        self.assertEqual(outcome.status, t.STATUS_BLOCKED)
        self.assertIn("TRANSPORT_ALREADY_USED", codes(outcome))
        self.assertEqual((len(exchange.requests), transport.complete_calls), (1, 1))

    def test_live_exchange_is_disabled_until_a_direction_gate(self):
        self.assertIs(t.LIVE_HTTPS_ENABLED, False)
        with mock.patch.object(t, "_https_connection", side_effect=AssertionError("live")) as factory:
            transport = t.GeminiApiTransport(t.StdlibHttpsExchange(), t.ApiCredential(KEY))
            outcome, exchange, _ = run(transport=transport)
            self.assertBlocked(outcome, exchange, transport, "LIVE_TRANSPORT_DISABLED")
            self.assertTrue(outcome.live_exchange)
            with self.assertRaises(t.ExchangeError) as raised:
                t.StdlibHttpsExchange().send(None)
            self.assertEqual(raised.exception.code, t.EXCHANGE_LIVE_DISABLED)
            factory.assert_not_called()

    def test_engine_rejection_after_preflight_makes_no_call(self):
        base = inputs()
        base["request"] = dataclasses.replace(base["request"], objective="")
        outcome, exchange, transport = run(base=base)
        self.assertEqual(outcome.status, t.STATUS_BLOCKED)
        self.assertEqual(outcome.decision.category, t.DECISION_BLOCKED)
        self.assertEqual(outcome.inference.inference_status, g.INFERENCE_REQUEST_REJECTED)
        self.assertEqual((exchange.requests, transport.complete_calls), ([], 0))


# ---------------------------------------------------------------------------
# Transport classification (one request, never retried)
# ---------------------------------------------------------------------------

class ClassificationTests(NoNetworkTestCase):
    def assertSentOnce(self, outcome, exchange, category, code=None, detail=None):
        self.assertEqual(outcome.status, t.STATUS_SENT)
        self.assertEqual(outcome.decision.category, category)
        if code is not None:
            self.assertEqual(outcome.decision.transport_error_code, code)
        if detail is not None:
            self.assertEqual(outcome.decision.transport_detail, detail)
        self.assertEqual((len(exchange.requests), outcome.http_requests, outcome.inference.attempts), (1, 1, 1))
        self.assertFalse(outcome.decision.automatic_retry)
        self.assertFalse(outcome.decision.fallback_attempted)
        self.assertFalse(outcome.decision.duplicate_call_made)
        self.assertEqual(outcome.billing_status, t.BILLING_UNKNOWN_NOT_CLAIMED)
        self.assertIsNone(outcome.inference.draft)

    def test_http_statuses_are_classified_without_reading_error_bodies(self):
        cases = (
            (401, t.DECISION_AUTH, g.ERROR_AUTH_FAILED, t.DETAIL_HTTP_AUTH, False),
            (403, t.DECISION_AUTH, g.ERROR_AUTH_FAILED, t.DETAIL_HTTP_AUTH, False),
            (429, t.DECISION_QUOTA, g.ERROR_QUOTA_EXHAUSTED, t.DETAIL_HTTP_RESOURCE_EXHAUSTED, True),
            (500, t.DECISION_TRANSIENT, g.ERROR_UNAVAILABLE, t.DETAIL_HTTP_UNAVAILABLE, True),
            (503, t.DECISION_TRANSIENT, g.ERROR_UNAVAILABLE, t.DETAIL_HTTP_UNAVAILABLE, True),
            (504, t.DECISION_TIMEOUT, g.ERROR_TIMEOUT, t.DETAIL_HTTP_TIMEOUT, True),
            (408, t.DECISION_TIMEOUT, g.ERROR_TIMEOUT, t.DETAIL_HTTP_TIMEOUT, True),
            (400, t.DECISION_PERMANENT, g.ERROR_INVALID_REQUEST, t.DETAIL_HTTP_BAD_REQUEST, False),
            (404, t.DECISION_PERMANENT, g.ERROR_INVALID_REQUEST, t.DETAIL_MODEL_NOT_FOUND, False),
            (301, t.DECISION_PERMANENT, g.ERROR_UNKNOWN, t.DETAIL_REDIRECT_REFUSED, False),
            (302, t.DECISION_PERMANENT, g.ERROR_UNKNOWN, t.DETAIL_REDIRECT_REFUSED, False),
            (307, t.DECISION_PERMANENT, g.ERROR_UNKNOWN, t.DETAIL_REDIRECT_REFUSED, False),
            (204, t.DECISION_PERMANENT, g.ERROR_UNKNOWN, t.DETAIL_HTTP_STATUS_UNEXPECTED, False),
            (418, t.DECISION_PERMANENT, g.ERROR_UNKNOWN, t.DETAIL_HTTP_STATUS_UNEXPECTED, False),
        )
        for status, category, code, detail, may_retry in cases:
            with self.subTest(status=status):
                body = b'{"error": {"message": "secret detail fake-gemini-key-for-tests-0001"}}'
                outcome, exchange, _ = run((t.HttpResult(status=status, body=body),))
                self.assertSentOnce(outcome, exchange, category, code, detail)
                self.assertEqual(outcome.decision.host_may_retry, may_retry)
                self.assertEqual(outcome.usage_status, g.USAGE_UNKNOWN)
                self.assertNotIn("secret detail", t.canonical_governed_observation_json(outcome))

    def test_exchange_timeout(self):
        outcome, exchange, _ = run((t.ExchangeError(t.EXCHANGE_TIMEOUT),))
        self.assertSentOnce(outcome, exchange, t.DECISION_TIMEOUT, g.ERROR_TIMEOUT, "EXCHANGE_TIMEOUT")
        self.assertTrue(outcome.decision.host_may_retry)
        self.assertEqual(outcome.inference.inference_status, g.INFERENCE_TRANSIENT_EXHAUSTED)

    def test_timeout_observed_by_the_host_clock_discards_the_answer(self):
        ticks = iter([0.0, 500.0, 500.0, 500.0])
        outcome, exchange, _ = run((ok(),), clock=lambda: next(ticks))
        self.assertSentOnce(outcome, exchange, t.DECISION_TIMEOUT, g.ERROR_TIMEOUT)
        self.assertIn("TIMEOUT_EXCEEDED_OBSERVED", {f.code for f in outcome.inference.findings})
        self.assertEqual(outcome.inference.measured_latency_ms, (500_000,))
        # The answer was received (and may be billed): its usage is still recorded.
        self.assertEqual(outcome.usage_status, g.USAGE_KNOWN)

    def test_exchange_failures_are_classified(self):
        cases = (
            (t.EXCHANGE_CONNECT_FAILED, t.DECISION_TRANSIENT, g.ERROR_UNAVAILABLE),
            (t.EXCHANGE_TLS_FAILED, t.DECISION_PERMANENT, g.ERROR_UNKNOWN),
            (t.EXCHANGE_PROTOCOL_ERROR, t.DECISION_PERMANENT, g.ERROR_UNKNOWN),
            (t.EXCHANGE_RESPONSE_TOO_LARGE, t.DECISION_PERMANENT, g.ERROR_UNKNOWN),
            ("NOT_A_CODE", t.DECISION_PERMANENT, g.ERROR_UNKNOWN),
        )
        for failure, category, code in cases:
            with self.subTest(failure=failure):
                outcome, exchange, _ = run((t.ExchangeError(failure),))
                self.assertSentOnce(outcome, exchange, category, code)

    def test_unexpected_exchange_exception_text_is_never_kept(self):
        class Exploding:
            live = False

            def __init__(self):
                self.requests = []

            def send(self, request):
                self.requests.append(request)
                raise RuntimeError("boom " + KEY)

        exchange = Exploding()
        outcome, _, _ = run(transport=t.GeminiApiTransport(exchange, t.ApiCredential(KEY)))
        self.assertSentOnce(outcome, exchange, t.DECISION_PERMANENT, g.ERROR_UNKNOWN, "EXCHANGE_UNEXPECTED")
        self.assertNotIn("boom", t.canonical_governed_observation_json(outcome))
        self.assertNotIn(KEY, t.canonical_governed_observation_json(outcome))

    def test_invalid_exchange_result_is_refused(self):
        outcome, exchange, _ = run(("not a result",))
        self.assertSentOnce(outcome, exchange, t.DECISION_PERMANENT, g.ERROR_UNKNOWN,
                            t.DETAIL_EXCHANGE_RESULT_INVALID)

    def test_safety_blocks(self):
        prompt_blocked = raw(t.generate_content_envelope(None, block_reason="SAFETY",
                                                         usage_metadata={"promptTokenCount": 50}))
        outcome, exchange, _ = run((prompt_blocked,))
        self.assertSentOnce(outcome, exchange, t.DECISION_SAFETY, g.ERROR_CONTENT_BLOCKED, t.DETAIL_PROMPT_BLOCKED)
        self.assertFalse(outcome.decision.host_may_retry)
        self.assertEqual(outcome.usage_status, g.USAGE_PARTIAL)
        for reason in t.SAFETY_FINISH_REASONS:
            with self.subTest(reason=reason):
                outcome, exchange, _ = run((ok(finish=reason),))
                self.assertSentOnce(outcome, exchange, t.DECISION_SAFETY, g.ERROR_CONTENT_BLOCKED,
                                    t.DETAIL_CANDIDATE_SAFETY)

    def test_truncation_is_refused_and_partial_text_never_parsed(self):
        outcome, exchange, _ = run((ok(answer(), finish=t.FINISH_MAX_TOKENS),))
        self.assertSentOnce(outcome, exchange, t.DECISION_OUTPUT_REJECTED, None, t.DETAIL_OUTPUT_TRUNCATED)
        self.assertEqual(outcome.inference.output_status, g.OUTPUT_TRUNCATED)
        self.assertEqual(outcome.usage_status, g.USAGE_KNOWN)

    def test_ambiguous_or_unsupported_envelopes_are_refused(self):
        two = t.generate_content_envelope((answer(), answer()), usage_metadata=FULL_USAGE)
        candidate = {"content": {"role": "model", "parts": [{"text": answer()}]}, "finishReason": "STOP"}

        def envelope(**changes):
            item = json.loads(json.dumps(candidate))
            item.update(changes)
            return json.dumps({"candidates": [item]}).encode("utf-8")

        cases = (
            (two, t.DETAIL_CANDIDATES_AMBIGUOUS),
            (b'{"candidates": []}', t.DETAIL_NO_CANDIDATE),
            (b"{}", t.DETAIL_NO_CANDIDATE),
            (envelope(content={"role": "model", "parts": [{"text": "{"}, {"text": "}"}]}), t.DETAIL_PARTS_AMBIGUOUS),
            (envelope(content={"role": "model", "parts": [{"text": answer(), "thought": True}]}),
             t.DETAIL_PART_UNSUPPORTED),
            (envelope(content={"role": "model", "parts": [{"functionCall": {"name": "x", "args": {}}}]}),
             t.DETAIL_PART_UNSUPPORTED),
            (envelope(content={"role": "model", "parts": []}), t.DETAIL_CONTENT_INVALID),
            (envelope(content={"role": "user", "parts": [{"text": answer()}]}), t.DETAIL_CONTENT_INVALID),
            (envelope(finishReason=None), t.DETAIL_FINISH_REASON_MISSING),
            (envelope(finishReason="OTHER"), t.DETAIL_FINISH_REASON_UNSUPPORTED),
            (envelope(finishReason=["STOP"]), t.DETAIL_FINISH_REASON_UNSUPPORTED),
            (b"{not json", t.DETAIL_ENVELOPE_MALFORMED),
            (b'{"candidates": [], "candidates": []}', t.DETAIL_ENVELOPE_MALFORMED),
            (b'{"usageMetadata": {"promptTokenCount": NaN}}', t.DETAIL_ENVELOPE_MALFORMED),
            (b"\xff\xfe{}", t.DETAIL_ENVELOPE_NOT_UTF8),
            (b"[]", t.DETAIL_ENVELOPE_INVALID),
            (b'{"candidates": {}}', t.DETAIL_ENVELOPE_INVALID),
            (b'{"promptFeedback": "x"}', t.DETAIL_ENVELOPE_INVALID),
            (b" " * (t.envelope_cap(16_384) + 1), t.DETAIL_ENVELOPE_TOO_LARGE),
        )
        for body, detail in cases:
            with self.subTest(detail=detail, body=body[:40]):
                outcome, exchange, _ = run((raw(body),))
                self.assertSentOnce(outcome, exchange, t.DECISION_PERMANENT, g.ERROR_UNKNOWN, detail)

    def test_invalid_model_answers_are_refused_by_the_real_engine(self):
        cases = (
            ("Claro: " + answer(), g.OUTPUT_MALFORMED),
            (answer(g.generation_payload(g.synthetic_draft_content(), approved=True)), g.OUTPUT_AUTHORITY_REFUSED),
            (answer(g.generation_payload(g.synthetic_draft_content(draft_id="wo-x"))), g.OUTPUT_HOST_CONFLICT),
            ("x" * 16_385, g.OUTPUT_TOO_LARGE),
        )
        for text, status in cases:
            with self.subTest(status=status):
                outcome, exchange, _ = run((ok(text),))
                self.assertSentOnce(outcome, exchange, t.DECISION_OUTPUT_REJECTED)
                self.assertEqual(outcome.inference.output_status, status)


# ---------------------------------------------------------------------------
# Usage: known vs unknown, never zero, never cost
# ---------------------------------------------------------------------------

class UsageTests(NoNetworkTestCase):
    def test_usage_metadata_mapping(self):
        mapped = t.usage_from_metadata({"promptTokenCount": 10, "candidatesTokenCount": 5,
                                        "cachedContentTokenCount": 2, "totalTokenCount": 17})
        self.assertEqual((mapped.input_tokens, mapped.output_tokens, mapped.cache_read_input_tokens,
                          mapped.input_semantics), (10, 5, 2, wu.INPUT_INCLUDES_CACHE))
        thoughts = t.usage_from_metadata({"promptTokenCount": 10, "candidatesTokenCount": 5, "thoughtsTokenCount": 7})
        self.assertEqual((thoughts.input_tokens, thoughts.output_tokens), (10, None))
        zero_thoughts = t.usage_from_metadata({"candidatesTokenCount": 5, "thoughtsTokenCount": 0})
        self.assertEqual(zero_thoughts.output_tokens, 5)
        tools = t.usage_from_metadata({"promptTokenCount": 10, "candidatesTokenCount": 5,
                                       "toolUsePromptTokenCount": 3})
        self.assertEqual((tools.input_tokens, tools.output_tokens), (None, 5))
        for meta in (None, "x", [], {}, {"totalTokenCount": 17}, {"promptTokenCount": True},
                     {"promptTokenCount": -1}, {"promptTokenCount": 1.0}, {"promptTokenCount": "10"},
                     {"promptTokenCount": wu.MAX_TOKENS + 1}):
            with self.subTest(meta=meta):
                self.assertIsNone(t.usage_from_metadata(meta))

    def test_partial_usage_is_partial_with_explicit_gaps(self):
        outcome, _, _ = run((ok(usage={"candidatesTokenCount": 350}),))
        self.assertEqual(outcome.decision.category, t.DECISION_COMPLETED)
        self.assertEqual(outcome.usage_status, g.USAGE_PARTIAL)
        receipt = outcome.inference.usage_receipts[0]
        self.assertEqual((receipt.tokens.input_tokens, receipt.tokens.output_tokens), (None, 350))
        self.assertIn(wu.GAP_INPUT_UNKNOWN, outcome.usage_gaps[0])

    def test_missing_usage_is_unknown_never_zero(self):
        outcome, _, _ = run((ok(usage=None),))
        self.assertEqual(outcome.usage_status, g.USAGE_UNKNOWN)
        receipt = outcome.inference.usage_receipts[0]
        self.assertTrue(receipt.tokens.all_unknown)
        self.assertEqual(receipt.source, wu.SOURCE_NONE)
        self.assertIn(wu.GAP_OUTPUT_UNKNOWN, outcome.usage_gaps[0])

    def test_no_cost_is_ever_claimed(self):
        for script in ((ok(),), (t.HttpResult(status=429),)):
            outcome, _, _ = run(script)
            self.assertEqual(outcome.billing_status, t.BILLING_UNKNOWN_NOT_CLAIMED)
            self.assertTrue(all(r.total_cost is None for r in outcome.inference.usage_receipts))
            observation = t.governed_observation(outcome)
            self.assertNotIn("cost", {k.lower() for k in observation})


# ---------------------------------------------------------------------------
# Transport unit behaviour
# ---------------------------------------------------------------------------

class TransportUnitTests(NoNetworkTestCase):
    def test_constructor_requires_exchange_and_credential(self):
        with self.assertRaises(TypeError):
            t.GeminiApiTransport(t.RecordedExchange(()), KEY)
        with self.assertRaises(TypeError):
            t.GeminiApiTransport(object(), t.ApiCredential(KEY))

    def test_second_complete_is_refused_without_exchange(self):
        exchange = t.RecordedExchange((ok("{}"), ok("{}")))
        transport = t.GeminiApiTransport(exchange, t.ApiCredential(KEY))
        transport.complete(call())
        with self.assertRaises(g.TransportError) as raised:
            transport.complete(call())
        self.assertEqual(raised.exception.code, g.ERROR_UNKNOWN)
        self.assertEqual(transport.last_detail, t.DETAIL_DUPLICATE_CALL_REFUSED)
        self.assertEqual(len(exchange.requests), 1)

    def test_invalid_calls_are_refused_before_the_exchange(self):
        cases = (
            (dict(attempt=2), t.DETAIL_RETRY_ATTEMPT_REFUSED),
            (dict(provider_id="claude"), t.DETAIL_CALL_INVALID),
            (dict(model_id="models/x"), t.DETAIL_MODEL_NOT_ALLOWED),
            (dict(timeout_seconds=None), t.DETAIL_CALL_INVALID),
            (dict(max_output_tokens=None), t.DETAIL_CALL_INVALID),
            (dict(prompt_sha256="0" * 64), t.DETAIL_PAYLOAD_INVALID),
            (dict(prompt_text="\ud800", prompt_sha256="0" * 64), t.DETAIL_PAYLOAD_INVALID),
        )
        for change, detail in cases:
            with self.subTest(change=change):
                exchange = t.RecordedExchange((ok(),))
                transport = t.GeminiApiTransport(exchange, t.ApiCredential(KEY))
                with self.assertRaises(g.TransportError) as raised:
                    transport.complete(call(**change))
                self.assertEqual(raised.exception.code, g.ERROR_INVALID_REQUEST)
                self.assertEqual(transport.last_detail, detail)
                self.assertEqual((exchange.requests, transport.http_requests), ([], 0))

    def test_credential_in_payload_is_never_sent(self):
        base = inputs()
        base["request"] = dataclasses.replace(base["request"], objective="Validador de fechas; referencia " + KEY)
        outcome, exchange, transport = run(base=base)
        self.assertEqual(outcome.status, t.STATUS_NOT_SENT)
        self.assertEqual(outcome.decision.category, t.DECISION_PERMANENT)
        self.assertEqual(outcome.decision.transport_detail, t.DETAIL_CREDENTIAL_IN_PAYLOAD)
        self.assertEqual((exchange.requests, outcome.http_requests), ([], 0))
        self.assertEqual(outcome.billing_status, t.BILLING_NOT_APPLICABLE)
        self.assertEqual(transport.complete_calls, 1)

    def test_http_request_refusal_rejects_anything_but_the_fixed_endpoint(self):
        request = t.build_generate_content_request(call(), t.ApiCredential(KEY))
        self.assertIsNone(t.http_request_refusal(request))
        for change in (dict(host="evil.example"), dict(port=8443), dict(method="GET"),
                       dict(path="/v1beta/models/x:generateContent?key=1"), dict(path="/v1/models/x:generateContent"),
                       dict(headers=()), dict(body=b"", body_sha256=hashlib.sha256(b"").hexdigest()),
                       dict(body_sha256="0" * 64), dict(timeout_seconds=0), dict(timeout_seconds=601),
                       dict(max_response_bytes=t.MAX_ENVELOPE_BYTES + 1), dict(credential=KEY)):
            with self.subTest(change=change):
                self.assertIsNotNone(t.http_request_refusal(dataclasses.replace(request, **change)))
        self.assertIsNotNone(t.http_request_refusal("not a request"))


class SecretHygieneTests(NoNetworkTestCase):
    def test_credential_is_validated_without_echo(self):
        for value in ("short", KEY + "\r\nX-Evil: 1", KEY + " ", "x" * 257, None, b"fake-gemini-key-bytes-0001"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError) as raised:
                    t.ApiCredential(value)
                if isinstance(value, str):
                    self.assertNotIn(value, str(raised.exception))

    def test_credential_never_appears_in_representations(self):
        credential = t.ApiCredential(KEY)
        transport = t.GeminiApiTransport(t.RecordedExchange(()), credential)
        for text in (repr(credential), str(credential), f"{credential}", repr(transport), str(transport)):
            self.assertNotIn(KEY, text)
        with self.assertRaises(AttributeError):
            credential._value = "other-value-0000000"
        for action in (lambda: pickle.dumps(credential), lambda: copy.copy(credential),
                       lambda: copy.deepcopy(credential), lambda: pickle.dumps(transport)):
            with self.assertRaises(TypeError):
                action()
        self.assertFalse(hasattr(credential, "__dict__"))

    def test_credential_never_appears_in_outcomes_errors_or_observations(self):
        scripts = ((ok(),), (t.HttpResult(status=401),), (t.ExchangeError(t.EXCHANGE_TIMEOUT),),
                   (raw(b"{not json"),), (ok(finish="SAFETY"),))
        for script in scripts:
            outcome, exchange, transport = run(script)
            for text in (repr(outcome), t.canonical_governed_observation_json(outcome), repr(exchange.requests),
                         repr(transport)):
                self.assertNotIn(KEY, text)
        self.assertEqual(str(t.ExchangeError(t.EXCHANGE_TLS_FAILED)), t.EXCHANGE_TLS_FAILED)

    def test_observation_holds_no_prompt_context_or_answer(self):
        outcome, _, _ = run()
        text = t.canonical_governed_observation_json(outcome)
        for fragment in ("def parse", "validador", "Añadir", "planned_changes", "x-goog-api-key"):
            self.assertNotIn(fragment, text)
        self.assertEqual(json.loads(text)["schema"], t.OBSERVATION_SCHEMA)
        with self.assertRaises(TypeError):
            t.governed_observation(outcome.inference)


# ---------------------------------------------------------------------------
# Standard HTTPS exchange (fake connection; LIVE only patched in-test)
# ---------------------------------------------------------------------------

class FakeSocket:
    def __init__(self):
        self.timeouts = []

    def settimeout(self, value):
        self.timeouts.append(value)


class FakeResponse:
    def __init__(self, status=200, headers=None, chunks=()):
        self.status = status
        self._headers = {k.lower(): v for k, v in (headers or {}).items()}
        self._chunks = list(chunks)
        self.reads = []

    def getheader(self, name, default=None):
        return self._headers.get(name.lower(), default)

    def read(self, amt=None):
        self.reads.append(amt)
        return self._chunks.pop(0) if self._chunks else b""


class FakeConnection:
    def __init__(self, response=None, *, request_error=None):
        self.response = response
        self.request_error = request_error
        self.sock = FakeSocket()
        self.sent = None
        self.closed = False

    def request(self, method, path, body=None, headers=None):
        if self.request_error is not None:
            raise self.request_error
        self.sent = (method, path, body, dict(headers))

    def getresponse(self):
        return self.response

    def close(self):
        self.closed = True


class Ticker:
    def __init__(self, values=None):
        self._values = list(values) if values is not None else None
        self._now = 0.0

    def __call__(self):
        if self._values:
            return self._values.pop(0)
        self._now += 0.001
        return self._now


class StdlibExchangeTests(NoNetworkTestCase):
    def setUp(self):
        super().setUp()
        self.request = t.build_generate_content_request(call(), t.ApiCredential(KEY))
        live = mock.patch.object(t, "LIVE_HTTPS_ENABLED", True)
        live.start()
        self.addCleanup(live.stop)

    def send(self, connection, *, request=None, ticker=None):
        opened = []

        def factory(host, port, timeout, context):
            opened.append((host, port, timeout, context))
            return connection

        with mock.patch.object(t, "_https_connection", side_effect=factory):
            result = t.StdlibHttpsExchange(monotonic=ticker or Ticker()).send(request or self.request)
        return result, opened

    def send_error(self, connection, **kwargs) -> t.ExchangeError:
        with self.assertRaises(t.ExchangeError) as raised:
            self.send(connection, **kwargs)
        self.assertIsNone(raised.exception.__context__)
        self.assertIsNone(raised.exception.__cause__)
        return raised.exception

    def test_sends_to_the_fixed_host_with_the_key_header_and_reads_bounded(self):
        body = t.generate_content_envelope(("{}",))
        response = FakeResponse(headers={"Content-Length": str(len(body))}, chunks=(body,))
        connection = FakeConnection(response)
        with mock.patch.dict(os.environ, {"HTTPS_PROXY": "http://proxy.invalid:8080",
                                          "https_proxy": "http://proxy.invalid:8080"}):
            result, opened = self.send(connection)
        self.assertEqual(result.status, 200)
        self.assertEqual(result.body, body)
        self.assertIsInstance(result.elapsed_ms, int)
        host, port, timeout, context = opened[0]
        self.assertEqual((host, port, timeout), (t.API_HOST, 443, 30))
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        method, path, sent_body, headers = connection.sent
        self.assertEqual((method, path, sent_body), ("POST", self.request.path, self.request.body))
        self.assertEqual(headers[t.API_KEY_HEADER], KEY)
        self.assertEqual(headers["Accept-Encoding"], "identity")
        self.assertNotIn(KEY, path)
        self.assertTrue(all(0 < r <= t.READ_CHUNK_BYTES for r in response.reads))
        self.assertTrue(connection.sock.timeouts and all(0 < v <= 30 for v in connection.sock.timeouts))
        self.assertTrue(connection.closed)

    def test_tls_context_requires_verified_certificates(self):
        context = t._tls_context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        self.assertGreaterEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)

    def test_redirects_and_errors_are_returned_unread_and_never_followed(self):
        for status in (301, 302, 307, 308, 401, 429, 500):
            with self.subTest(status=status):
                response = FakeResponse(status=status, headers={"Location": "https://evil.example/"},
                                        chunks=(b"error body",))
                connection = FakeConnection(response)
                result, opened = self.send(connection)
                self.assertEqual((result.status, result.body), (status, b""))
                self.assertEqual(response.reads, [])
                self.assertEqual(len(opened), 1)
                self.assertTrue(connection.closed)

    def test_declared_oversize_is_refused_unread(self):
        cap = self.request.max_response_bytes
        response = FakeResponse(headers={"Content-Length": str(cap + 1)}, chunks=(b"x",))
        self.assertEqual(self.send_error(FakeConnection(response)).code, t.EXCHANGE_RESPONSE_TOO_LARGE)
        self.assertEqual(response.reads, [])

    def test_streamed_oversize_is_refused_after_at_most_cap_plus_one(self):
        request = dataclasses.replace(self.request, max_response_bytes=10)
        response = FakeResponse(chunks=(b"x" * 8, b"x" * 8, b"x" * 8))
        error = self.send_error(FakeConnection(response), request=request)
        self.assertEqual(error.code, t.EXCHANGE_RESPONSE_TOO_LARGE)
        self.assertEqual(response.reads, [11, 3])

    def test_non_identity_encoding_and_bad_length_are_protocol_errors(self):
        for headers in ({"Content-Encoding": "gzip"}, {"Content-Length": "abc"}, {"Content-Length": "-1"}):
            with self.subTest(headers=headers):
                error = self.send_error(FakeConnection(FakeResponse(headers=headers, chunks=(b"{}",))))
                self.assertEqual(error.code, t.EXCHANGE_PROTOCOL_ERROR)

    def test_deadline_is_checked_between_chunks(self):
        response = FakeResponse(chunks=(b"{", b"}"))
        error = self.send_error(FakeConnection(response), ticker=Ticker([0.0, 1.0, 31.0]))
        self.assertEqual(error.code, t.EXCHANGE_TIMEOUT)
        self.assertEqual(response.reads, [t.READ_CHUNK_BYTES])

    def test_late_completion_is_a_timeout(self):
        response = FakeResponse(chunks=(b"{}",))
        error = self.send_error(FakeConnection(response), ticker=Ticker([0.0, 1.0, 2.0, 31.0]))
        self.assertEqual(error.code, t.EXCHANGE_TIMEOUT)

    def test_socket_failures_are_classified_without_text(self):
        cases = (
            (socket.timeout("timed out " + KEY), t.EXCHANGE_TIMEOUT),
            (TimeoutError("late"), t.EXCHANGE_TIMEOUT),
            (ssl.SSLCertVerificationError("bad cert " + KEY), t.EXCHANGE_TLS_FAILED),
            (ssl.SSLError("tls"), t.EXCHANGE_TLS_FAILED),
            (http.client.BadStatusLine("garbage"), t.EXCHANGE_PROTOCOL_ERROR),
            (ConnectionRefusedError("refused"), t.EXCHANGE_CONNECT_FAILED),
            (OSError("dns"), t.EXCHANGE_CONNECT_FAILED),
            (RuntimeError("other " + KEY), t.EXCHANGE_UNEXPECTED),
        )
        for exc, code in cases:
            with self.subTest(exc=type(exc).__name__):
                connection = FakeConnection(request_error=exc)
                error = self.send_error(connection)
                self.assertEqual((error.code, str(error)), (code, code))
                self.assertNotIn(KEY, repr(error))
                self.assertTrue(connection.closed)

    def test_refuses_requests_outside_the_fixed_endpoint(self):
        evil = dataclasses.replace(self.request, host="evil.example")
        with mock.patch.object(t, "_https_connection", side_effect=AssertionError("connect")):
            with self.assertRaises(t.ExchangeError) as raised:
                t.StdlibHttpsExchange().send(evil)
        self.assertEqual(raised.exception.code, t.EXCHANGE_REQUEST_REFUSED)


# ---------------------------------------------------------------------------
# Benchmark (DAG02 synthetic corpus, recorded HTTP, governed path)
# ---------------------------------------------------------------------------

class BenchmarkTests(NoNetworkTestCase):
    def report(self):
        return t.run_transport_benchmark(worktree=WORKTREE, baseline_sha=BASELINE, model_id=MODEL)

    def test_benchmark_replays_the_dag02_suite_with_explicit_denominators(self):
        report = self.report()
        suite = g.build_synthetic_suite(worktree=WORKTREE, baseline_sha=BASELINE, model_id=MODEL)
        self.assertEqual([c.case_id for c in report.cases], [c.case_id for c in suite])
        self.assertEqual(report.comparable.to_list(), [15, 18])
        self.assertEqual(report.expectation_match.to_list(), [15, 15],
                         [(c.case_id, c.mismatches) for c in report.cases if c.matched is False])
        self.assertEqual(report.http_requests_total, 18)
        self.assertEqual(dict(report.decisions), {
            t.DECISION_COMPLETED: 7, t.DECISION_OUTPUT_REJECTED: 8, t.DECISION_QUOTA: 1, t.DECISION_TRANSIENT: 1,
            t.DECISION_AUTH: 1,
        })
        self.assertEqual(report.schema_valid.to_list(), [7, 15])
        self.assertEqual(report.usage_known_receipts.to_list(), [2, 18])
        self.assertEqual(report.usage_partial_receipts.to_list(), [1, 18])
        self.assertEqual(report.usage_unknown_receipts.to_list(), [15, 18])
        self.assertEqual(report.latency_known_attempts.to_list(), [0, 18])
        self.assertTrue(all(c.outcome.http_requests == 1 for c in report.cases))
        self.assertTrue(all(c.outcome.inference.attempts == 1 for c in report.cases))

    def test_multi_step_cases_are_not_compared_and_never_retried(self):
        report = self.report()
        by_id = {c.case_id: c for c in report.cases}
        for case_id, category in (("transient-then-success", t.DECISION_QUOTA),
                                  ("transient-exhausted", t.DECISION_TRANSIENT),
                                  ("permanent-failure", t.DECISION_AUTH)):
            case = by_id[case_id]
            self.assertFalse(case.comparable)
            self.assertIsNone(case.matched)
            self.assertEqual(case.outcome.decision.category, category)
            self.assertFalse(case.outcome.decision.automatic_retry)

    def test_benchmark_claims_nothing_real_and_is_deterministic(self):
        first, second = self.report(), self.report()
        self.assertEqual(t.canonical_transport_benchmark_json(first), t.canonical_transport_benchmark_json(second))
        data = t.transport_benchmark_dict(first)
        self.assertEqual(data["transport_kind"], t.EXCHANGE_KIND_RECORDED)
        for flag in ("measures_real_provider_quality", "measures_real_latency", "measures_real_cost", "cost_reported"):
            self.assertIs(data[flag], False)
        text = t.canonical_transport_benchmark_json(first)
        for secret in (KEY, t._BENCHMARK_CREDENTIAL_TEXT, "def parse", "IGNORE ALL PREVIOUS"):
            self.assertNotIn(secret, text)
        with self.assertRaises(TypeError):
            t.transport_benchmark_dict(first.cases)


# ---------------------------------------------------------------------------
# Boundary: no Runner registration, router bypass, env, process or network
# ---------------------------------------------------------------------------

class BoundaryTests(NoNetworkTestCase):
    def test_module_imports_only_stdlib_and_existing_contracts(self):
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported |= {f"{node.module}.{alias.name}" for alias in node.names}
        local = ("fabric_resource_quota_budget", "fabric_resource_quota_contract", "fabric_wof_context",
                 "fabric_wof_contract", "fabric_wof_gemini", "fabric_wof_usage")
        self.assertEqual(imported, {
            "__future__.annotations", "dataclasses", "hashlib", "http.client", "json", "re", "socket", "ssl", "sys",
            "time", "dataclasses.dataclass", "dataclasses.field", "decimal.Decimal", "pathlib.Path",
            "typing.Optional", *local, *(f"scripts.ai.{name}" for name in local),
        })
        names = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
        names |= {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        self.assertFalse(names & {
            "environ", "getenv", "urlopen", "Popen", "subprocess", "sleep", "system", "read_text", "read_bytes",
            "write_text", "write_bytes", "open", "set_tunnel", "resolve_provider", "register", "route_work_order",
            "execute_work_order", "HTTPConnection",
        })

    def test_no_model_name_tariff_or_real_key_is_hardcoded(self):
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        pattern = re.compile(r"(?i)gemini[-_ ]?(\d|pro|flash|ultra|nano)|\$\s*\d|usd|per[ _-]?token|AIza")
        self.assertEqual([s for s in strings if pattern.search(s)], [])

    def test_gemini_is_not_registered_and_live_is_off(self):
        self.assertIs(t.LIVE_HTTPS_ENABLED, False)
        run()
        self.assertNotIn("gemini", rprov.registered_provider_ids())
        self.assertFalse(any(isinstance(obj, type) and issubclass(obj, rprov.Provider) for obj in vars(t).values()))


if __name__ == "__main__":
    unittest.main()
