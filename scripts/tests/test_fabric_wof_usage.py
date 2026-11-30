"""WOF-07A: Provider usage and cost receipts per attempt (pure core).

Every envelope is a synthetic, already-parsed dict shaped like the Claude
`--output-format json` keys WOF-00 observed (usage, total_cost_usd,
duration_ms, modelUsage); model names, amounts and tariffs are fictitious.
Nothing is read from a provider, a file or stdout, nothing is charged and
nothing is skipped. Budget compatibility uses the real FCP-10B-02
`evaluate_budget` and the result-model compatibility the real
`runner_providers.NormalizedResult`.
"""

from __future__ import annotations

import ast
import copy
import dataclasses
import json
import unittest
from decimal import Decimal as D
from pathlib import Path

from scripts.ai import fabric_resource_quota_budget as bg
from scripts.ai import fabric_resource_quota_contract as qc
from scripts.ai import fabric_wof_usage as wu
from scripts.ai import runner_providers as rprov

MODULE_PATH = Path(wu.__file__)
SECRET = "sk-ant-api03-SYNTHETICsecretVALUE0123456789abcdef"
PROSE = "VERDICT=READY done; key " + SECRET + " at C:\\Users\\someone\\repo"
ALL_FLAGS = ("certified", "authorizes_action", "execution_allowed", "dispatch_allowed", "auto_retry_allowed",
             "resume_allowed", "merging_allowed", "provider_switch_authorized", "reservation_held",
             "quota_authority", "purchase_allowed", "remote_api_allowed", "charge_made", "provider_api_called",
             "ledger_written")
AS_OF = "2026-10-31T12:00:00Z"
INCURRED = "2026-10-31T11:00:00Z"
RECORDED = "2026-10-31T11:05:00Z"
DAY = qc.QuotaWindow(qc.WINDOW_ROLLING, 86400)


def model_entry(inp, out, cache_read, cache_creation, cost, **extra):
    entry = {"inputTokens": inp, "outputTokens": out, "cacheReadInputTokens": cache_read,
             "cacheCreationInputTokens": cache_creation, "webSearchRequests": 0, "costUSD": cost,
             "contextWindow": 200000}
    entry.update(extra)
    return entry


def envelope(**overrides):
    data = {
        "type": "result", "subtype": "success", "is_error": False, "result": PROSE,
        "session_id": "synthetic-session-0001", "cwd": "C:\\Users\\someone\\repo", "num_turns": 3,
        "duration_ms": 12345, "duration_api_ms": 11000, "total_cost_usd": 0.0425,
        "permission_denials": [], "api_key": SECRET,
        "usage": {"input_tokens": 10, "output_tokens": 500, "cache_creation_input_tokens": 2000,
                  "cache_read_input_tokens": 30000, "server_tool_use": {"web_search_requests": 0},
                  "service_tier": "standard"},
        "modelUsage": {
            "synthetic-model-b": model_entry(300, 20, 0, 0, 0.0025),
            "synthetic-model-a": model_entry(10, 500, 30000, 2000, 0.04),
        },
    }
    data.update(overrides)
    return data


def normalize(env=None, policy=wu.POLICY_REJECT, execution_id="e1", attempt=1, **kw):
    return wu.from_claude_envelope(envelope() if env is None else env, execution_id=execution_id,
                                   attempt=attempt, policy=policy, **kw)


def codes(result):
    return [(d.code, d.field) for d in result.diagnostics]


def walk_values(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from walk_values(item)
    elif isinstance(value, list):
        for item in value:
            yield from walk_values(item)
    else:
        yield value


class ClaudeAdapterTests(unittest.TestCase):
    def test_complete_envelope_is_normalized_with_separate_semantics(self):
        result = normalize()
        self.assertEqual((result.status, result.diagnostics), (wu.STATUS_NORMALIZED, ()))
        receipt = result.receipt
        self.assertEqual((receipt.execution_id, receipt.attempt, receipt.provider_id, receipt.source),
                         ("e1", 1, "claude", wu.SOURCE_CLAUDE_JSON))
        self.assertEqual(receipt.tokens, wu.TokenCounts(10, 500, 2000, 30000, wu.INPUT_EXCLUDES_CACHE))
        self.assertEqual(receipt.total_cost, wu.DeclaredCost(D("0.0425"), "USD", wu.ORIGIN_PROVIDER_DECLARED,
                                                             wu.COST_ESTIMATE))
        self.assertFalse(receipt.has_actual_cost)
        self.assertEqual(receipt.duration_ms, 12345)
        self.assertEqual([m.model_id for m in receipt.models], ["synthetic-model-a", "synthetic-model-b"])
        self.assertEqual(receipt.models[1].tokens, wu.TokenCounts(300, 20, 0, 0, wu.INPUT_EXCLUDES_CACHE))
        self.assertEqual(receipt.models[1].cost.amount, D("0.0025"))
        self.assertTrue(receipt.model_detail_complete)
        # usage: server_tool_use, service_tier; each model: webSearchRequests, contextWindow.
        self.assertEqual(result.ignored_field_count, 6)

    def test_host_model_id_is_bound_but_never_read_from_the_envelope(self):
        self.assertIsNone(normalize().receipt.model_id)
        self.assertEqual(normalize(model_id="synthetic-model-a").receipt.model_id, "synthetic-model-a")

    def test_partial_envelope_keeps_unknown_fields_unknown(self):
        result = normalize({"usage": {"output_tokens": 7}})
        receipt = result.receipt
        self.assertEqual(result.status, wu.STATUS_NORMALIZED)
        self.assertEqual((receipt.tokens.input_tokens, receipt.tokens.output_tokens,
                          receipt.tokens.cache_creation_input_tokens, receipt.tokens.cache_read_input_tokens),
                         (None, 7, None, None))
        self.assertEqual((receipt.total_cost, receipt.duration_ms, receipt.models, receipt.model_detail_complete),
                         (None, None, (), False))

    def test_absent_usage_is_unknown_and_not_zero(self):
        absent = normalize({}).receipt
        self.assertTrue(absent.tokens.all_unknown)
        self.assertIsNone(absent.total_cost)
        self.assertIsNone(absent.duration_ms)
        nulls = normalize({"usage": None, "total_cost_usd": None, "duration_ms": None, "modelUsage": None})
        self.assertEqual((nulls.status, nulls.receipt), (wu.STATUS_NORMALIZED, absent))

    def test_explicit_zeros_are_known_zeros(self):
        env = {"usage": {"input_tokens": 0, "output_tokens": 0, "cache_creation_input_tokens": 0,
                         "cache_read_input_tokens": 0}, "total_cost_usd": 0, "duration_ms": 0, "modelUsage": {}}
        receipt = normalize(env).receipt
        self.assertEqual(receipt.tokens, wu.TokenCounts(0, 0, 0, 0, wu.INPUT_EXCLUDES_CACHE))
        self.assertEqual(receipt.total_cost.amount, D(0))
        self.assertEqual((receipt.duration_ms, receipt.models, receipt.model_detail_complete), (0, (), True))
        self.assertIsNone(wu.model_detail_tokens(receipt))

    def test_decimal_is_exact_when_json_is_parsed_with_decimal(self):
        text = '{"total_cost_usd": 0.123456789012345678, "modelUsage": {"m1": {"costUSD": 0.1}}}'
        receipt = normalize(json.loads(text, parse_float=D)).receipt
        self.assertEqual(receipt.total_cost.amount, D("0.123456789012345678"))
        self.assertEqual(receipt.total_cost.to_dict()["amount"], "0.123456789012345678")
        self.assertIs(type(receipt.total_cost.amount), D)

    def test_float_money_uses_its_shortest_repr_never_binary_expansion(self):
        receipt = normalize({"total_cost_usd": 0.1}).receipt
        self.assertEqual(receipt.total_cost.amount, D("0.1"))
        self.assertEqual(normalize({"total_cost_usd": 3}).receipt.total_cost.amount, D(3))

    def test_float_sum_artifacts_within_tolerance_are_not_contradictions(self):
        env = {"total_cost_usd": 0.1 + 0.2,
               "modelUsage": {"a": model_entry(1, 1, 0, 0, 0.1), "b": model_entry(1, 1, 0, 0, 0.2)}}
        self.assertEqual(normalize(env).status, wu.STATUS_NORMALIZED)
        env = {"total_cost_usd": D("0.3"),
               "modelUsage": {"a": model_entry(1, 1, 0, 0, D("0.1")),
                              "b": model_entry(1, 1, 0, 0, D("0.2000000000001"))}}
        self.assertEqual(normalize(env).status, wu.STATUS_NORMALIZED)

    def test_cost_detail_exceeding_total_is_a_contradiction(self):
        env = envelope(total_cost_usd=0.01)
        rejected = normalize(env, policy=wu.POLICY_REJECT)
        self.assertEqual((rejected.status, rejected.receipt), (wu.STATUS_REJECTED, None))
        self.assertEqual(codes(rejected), [(wu.COST_DETAIL_EXCEEDS_TOTAL, "total_cost_usd")])
        degraded = normalize(env, policy=wu.POLICY_DEGRADE)
        self.assertEqual(degraded.status, wu.STATUS_DEGRADED)
        receipt = degraded.receipt
        self.assertIsNone(receipt.total_cost)
        self.assertTrue(all(m.cost is None for m in receipt.models))
        self.assertEqual(receipt.tokens.output_tokens, 500)
        self.assertEqual(receipt.models[0].tokens.output_tokens, 500)

    def test_aggregate_and_model_detail_are_never_double_counted(self):
        receipt = normalize().receipt
        detail = wu.model_detail_tokens(receipt)
        self.assertEqual(detail, wu.TokenCounts(310, 520, 2000, 30000, wu.INPUT_EXCLUDES_CACHE))
        aggregate = wu.project_budget_quantities(receipt, token_source=wu.TOKEN_SOURCE_PROVIDER_AGGREGATE)
        by_detail = wu.project_budget_quantities(receipt, token_source=wu.TOKEN_SOURCE_MODEL_DETAIL)
        self.assertEqual(aggregate.quantities, (bg.UsageQuantity(qc.UNIT_OUTPUT_TOKENS, 500, 500),))
        self.assertEqual(by_detail.quantities, (bg.UsageQuantity(qc.UNIT_OUTPUT_TOKENS, 520, 520),))
        # The receipt keeps the provider total and the per-model detail apart.
        self.assertEqual(receipt.total_cost.amount, D("0.0425"))
        self.assertEqual(sum(m.cost.amount for m in receipt.models), D("0.0425"))
        self.assertNotIn(qc.UNIT_TOTAL_TOKENS, {q.unit for q in aggregate.quantities + by_detail.quantities})

    def test_unknown_and_secret_fields_are_discarded(self):
        env = envelope()
        env["modelUsage"][SECRET] = model_entry(1, 1, 0, 0, 0.0)
        env["modelUsage"]["../outside/path"] = model_entry(1, 1, 0, 0, 0.0)
        env["usage"]["token"] = SECRET
        result = normalize(env, policy=wu.POLICY_DEGRADE)
        self.assertEqual(codes(result), [(wu.MODEL_ID_INVALID, "modelUsage.<model>")])
        self.assertEqual([m.model_id for m in result.receipt.models], ["synthetic-model-a", "synthetic-model-b"])
        self.assertFalse(result.receipt.model_detail_complete)
        text = wu.canonical_json(result)
        for forbidden in (SECRET, "sk-", "VERDICT", "Users", "outside", "session", "service_tier", "contextWindow",
                          "webSearchRequests", "duration_api_ms", "permission_denials", "api_key"):
            self.assertNotIn(forbidden, text)
        self.assertEqual(normalize(env, policy=wu.POLICY_REJECT).receipt, None)

    def test_model_detail_completeness_gates_the_detail_projection(self):
        env = envelope()
        env["modelUsage"]["synthetic-model-c"] = ["not", "an", "object"]
        result = normalize(env, policy=wu.POLICY_DEGRADE)
        self.assertEqual(codes(result), [(wu.MODEL_ENTRY_MALFORMED, "modelUsage.<model>")])
        self.assertIsNone(wu.model_detail_tokens(result.receipt))
        projection = wu.project_budget_quantities(result.receipt, token_source=wu.TOKEN_SOURCE_MODEL_DETAIL)
        self.assertEqual((projection.quantities, projection.gaps), ((), (wu.GAP_MODEL_DETAIL_INCOMPLETE,)))

    def test_too_many_models_drop_the_whole_detail(self):
        env = {"modelUsage": {"m%02d" % i: model_entry(1, 1, 0, 0, 0) for i in range(wu.MAX_MODELS + 1)}}
        result = normalize(env, policy=wu.POLICY_DEGRADE)
        self.assertEqual(codes(result), [(wu.MODELS_TOO_MANY, "modelUsage")])
        self.assertEqual((result.receipt.models, result.receipt.model_detail_complete), ((), False))
        exactly = {"modelUsage": {"m%02d" % i: model_entry(1, 1, 0, 0, 0) for i in range(wu.MAX_MODELS)}}
        self.assertEqual(len(normalize(exactly).receipt.models), wu.MAX_MODELS)


class AnomalyTests(unittest.TestCase):
    CASES = (
        ("bool token", {"usage": {"output_tokens": True}}, wu.FIELD_TYPE_INVALID, "usage.output_tokens"),
        ("float token", {"usage": {"input_tokens": 1.0}}, wu.FIELD_TYPE_INVALID, "usage.input_tokens"),
        ("string token", {"usage": {"input_tokens": "10"}}, wu.FIELD_TYPE_INVALID, "usage.input_tokens"),
        ("negative token", {"usage": {"cache_read_input_tokens": -1}}, wu.VALUE_NEGATIVE,
         "usage.cache_read_input_tokens"),
        ("huge token", {"usage": {"output_tokens": wu.MAX_TOKENS + 1}}, wu.VALUE_OUT_OF_RANGE,
         "usage.output_tokens"),
        ("nan token", {"usage": {"output_tokens": float("nan")}}, wu.VALUE_NOT_FINITE, "usage.output_tokens"),
        ("bool cost", {"total_cost_usd": False}, wu.FIELD_TYPE_INVALID, "total_cost_usd"),
        ("string cost", {"total_cost_usd": "0.10"}, wu.FIELD_TYPE_INVALID, "total_cost_usd"),
        ("nan cost", {"total_cost_usd": float("nan")}, wu.VALUE_NOT_FINITE, "total_cost_usd"),
        ("inf cost", {"total_cost_usd": float("inf")}, wu.VALUE_NOT_FINITE, "total_cost_usd"),
        ("decimal nan cost", {"total_cost_usd": D("NaN")}, wu.VALUE_NOT_FINITE, "total_cost_usd"),
        ("negative cost", {"total_cost_usd": -0.01}, wu.VALUE_NEGATIVE, "total_cost_usd"),
        ("negative zero cost", {"total_cost_usd": -0.0}, wu.VALUE_NEGATIVE, "total_cost_usd"),
        ("huge cost", {"total_cost_usd": 10 ** 13}, wu.VALUE_OUT_OF_RANGE, "total_cost_usd"),
        ("too precise cost", {"total_cost_usd": 1e-30}, wu.VALUE_OUT_OF_RANGE, "total_cost_usd"),
        ("inf duration", {"duration_ms": float("inf")}, wu.VALUE_NOT_FINITE, "duration_ms"),
        ("float duration", {"duration_ms": 12.5}, wu.FIELD_TYPE_INVALID, "duration_ms"),
        ("huge duration", {"duration_ms": wu.MAX_DURATION_MS + 1}, wu.VALUE_OUT_OF_RANGE, "duration_ms"),
        ("usage list", {"usage": [1, 2]}, wu.FIELD_TYPE_INVALID, "usage"),
        ("modelUsage list", {"modelUsage": [{"costUSD": 1}]}, wu.FIELD_TYPE_INVALID, "modelUsage"),
        ("model bool cost", {"modelUsage": {"m1": {"costUSD": True}}}, wu.FIELD_TYPE_INVALID,
         "modelUsage.<model>.costUSD"),
        ("model negative tokens", {"modelUsage": {"m1": {"outputTokens": -5}}}, wu.VALUE_NEGATIVE,
         "modelUsage.<model>.outputTokens"),
    )

    def test_each_anomaly_rejects_under_reject_and_degrades_to_unknown(self):
        for name, env, code, field in self.CASES:
            with self.subTest(name):
                env = dict(env, duration_ms=env.get("duration_ms", 99))
                rejected = normalize(env, policy=wu.POLICY_REJECT)
                self.assertEqual((rejected.status, rejected.receipt), (wu.STATUS_REJECTED, None))
                self.assertEqual(codes(rejected), [(code, field)])
                degraded = normalize(env, policy=wu.POLICY_DEGRADE)
                self.assertEqual(degraded.status, wu.STATUS_DEGRADED)
                self.assertEqual(codes(degraded), [(code, field)])
                receipt = degraded.receipt
                if field == "duration_ms":
                    self.assertIsNone(receipt.duration_ms)
                else:
                    self.assertEqual(receipt.duration_ms, 99)
                if field == "total_cost_usd":
                    self.assertIsNone(receipt.total_cost)
                if field.startswith("usage."):
                    self.assertIsNone(getattr(receipt.tokens, field.split(".", 1)[1]))
                if field.startswith("modelUsage.<model>."):
                    self.assertEqual(len(receipt.models), 1)
                    self.assertTrue(receipt.models[0].tokens.all_unknown)
                    self.assertIsNone(receipt.models[0].cost)

    def test_anomalous_values_are_never_echoed(self):
        result = normalize({"total_cost_usd": SECRET, "usage": {"input_tokens": PROSE}}, policy=wu.POLICY_DEGRADE)
        self.assertEqual(codes(result), [(wu.FIELD_TYPE_INVALID, "usage.input_tokens"),
                                         (wu.FIELD_TYPE_INVALID, "total_cost_usd")])
        text = wu.canonical_json(result)
        self.assertNotIn("sk-", text)
        self.assertNotIn("VERDICT", text)

    def test_several_anomalies_are_unique_and_canonically_ordered(self):
        env = {"duration_ms": -1, "total_cost_usd": True, "usage": {"input_tokens": -1, "output_tokens": -2},
               "modelUsage": {"m1": {"inputTokens": -1}, "m2": {"inputTokens": -1}}}
        result = normalize(env, policy=wu.POLICY_DEGRADE)
        self.assertEqual(codes(result), [
            (wu.FIELD_TYPE_INVALID, "total_cost_usd"),
            (wu.VALUE_NEGATIVE, "usage.input_tokens"), (wu.VALUE_NEGATIVE, "usage.output_tokens"),
            (wu.VALUE_NEGATIVE, "duration_ms"), (wu.VALUE_NEGATIVE, "modelUsage.<model>.inputTokens"),
        ])

    def test_invalid_policy_binding_or_envelope_always_reject(self):
        cases = (
            (dict(policy=None), [(wu.POLICY_UNKNOWN, "policy")]),
            (dict(policy="LENIENT"), [(wu.POLICY_UNKNOWN, "policy")]),
            (dict(attempt=0), [(wu.BINDING_INVALID, "binding")]),
            (dict(attempt=True), [(wu.BINDING_INVALID, "binding")]),
            (dict(attempt="1"), [(wu.BINDING_INVALID, "binding")]),
            (dict(execution_id="E1/../x"), [(wu.BINDING_INVALID, "binding")]),
            (dict(execution_id="a" + "b1c2" * 10), [(wu.BINDING_INVALID, "binding")]),
            (dict(model_id=SECRET), [(wu.BINDING_INVALID, "binding")]),
            (dict(model_id="models/x"), [(wu.BINDING_INVALID, "binding")]),
            (dict(env=[envelope()]), [(wu.ENVELOPE_NOT_OBJECT, "envelope")]),
            (dict(env=json.dumps(envelope())), [(wu.ENVELOPE_NOT_OBJECT, "envelope")]),
        )
        for kwargs, expected in cases:
            with self.subTest(kwargs=sorted(kwargs)):
                kwargs.setdefault("policy", wu.POLICY_DEGRADE)
                result = normalize(**kwargs)
                self.assertEqual((result.status, result.receipt), (wu.STATUS_REJECTED, None))
                self.assertEqual(codes(result), expected)
        self.assertIsNone(normalize(policy="LENIENT").policy)

    def test_dict_subclass_envelope_is_not_an_object(self):
        class Envelope(dict):
            pass
        self.assertEqual(codes(normalize(Envelope(envelope()))), [(wu.ENVELOPE_NOT_OBJECT, "envelope")])


class DeterminismAndSerializationTests(unittest.TestCase):
    def test_normalization_is_deterministic_and_order_independent(self):
        env = envelope()
        permuted = envelope(modelUsage=dict(reversed(list(env["modelUsage"].items()))))
        permuted["usage"] = dict(reversed(list(env["usage"].items())))
        first, second, third = normalize(env), normalize(copy.deepcopy(env)), normalize(permuted)
        self.assertEqual(first, second)
        self.assertEqual(wu.canonical_json(first), wu.canonical_json(third))
        self.assertEqual(wu.receipt_fingerprint(first.receipt), wu.receipt_fingerprint(third.receipt))
        self.assertRegex(wu.receipt_fingerprint(first.receipt), r"^[0-9a-f]{64}$")

    def test_input_is_never_mutated(self):
        env = envelope(total_cost_usd=0.01)
        before = copy.deepcopy(env)
        normalize(env, policy=wu.POLICY_DEGRADE)
        self.assertEqual(env, before)

    def test_serialization_is_json_safe_without_floats(self):
        text = wu.canonical_json(normalize())
        payload = json.loads(text)
        self.assertEqual(payload["schema"], wu.NORMALIZATION_SCHEMA)
        self.assertEqual(payload["receipt"]["schema"], wu.SCHEMA)
        self.assertEqual(payload["receipt"]["total_cost"],
                         {"amount": "0.0425", "currency": "USD", "origin": wu.ORIGIN_PROVIDER_DECLARED,
                          "semantics": wu.COST_ESTIMATE})
        self.assertFalse([v for v in walk_values(payload) if isinstance(v, float)])
        self.assertTrue(text.isascii())

    def test_canonical_json_accepts_only_exact_types(self):
        receipt = normalize().receipt
        with self.assertRaises(TypeError):
            wu.canonical_json(receipt.to_dict())
        Sub = type("Sub", (wu.AttemptUsageReceipt,), {})
        with self.assertRaises(TypeError):
            wu.canonical_json(Sub(**{f.name: getattr(receipt, f.name) for f in dataclasses.fields(receipt)}))

    def test_values_are_immutable(self):
        result = normalize()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            result.receipt.attempt = 2
        with self.assertRaises(dataclasses.FrozenInstanceError):
            result.receipt.tokens.input_tokens = 0
        with self.assertRaises(dataclasses.FrozenInstanceError):
            result.status = wu.STATUS_DEGRADED
        self.assertIs(type(result.receipt.models), tuple)

    def test_zero_authority_flags_are_fixed_false(self):
        result = normalize()
        payload = result.to_dict()
        for flag in ALL_FLAGS:
            self.assertIs(getattr(result, flag), False, flag)
            self.assertIs(getattr(result.receipt, flag), False, flag)
            self.assertIs(payload[flag], False, flag)
            self.assertIs(payload["receipt"][flag], False, flag)
        self.assertEqual(payload["marker"], wu.USAGE_MARKER)


class ReceiptInvariantTests(unittest.TestCase):
    def receipt(self, **kw):
        fields = dict(execution_id="e1", attempt=1, provider_id="codex", source=wu.SOURCE_HOST_NORMALIZED,
                      tokens=wu.TokenCounts(100, 10, input_semantics=wu.INPUT_INCLUDES_CACHE))
        fields.update(kw)
        return wu.AttemptUsageReceipt(**fields)

    def cost(self, amount="1.50", currency="EUR", origin=wu.ORIGIN_HOST_COMPUTED, semantics=wu.COST_LIST_PRICE):
        return wu.DeclaredCost(D(amount), currency, origin, semantics)

    def test_host_normalized_receipts_for_other_providers(self):
        listed = self.receipt(total_cost=self.cost())
        self.assertFalse(listed.has_actual_cost)
        actual = self.receipt(provider_id="gemini", total_cost=self.cost(origin=wu.ORIGIN_EXTERNALLY_ATTESTED,
                                                                         semantics=wu.COST_ACTUAL))
        self.assertTrue(actual.has_actual_cost)
        projection = wu.project_budget_quantities(listed, token_source=wu.TOKEN_SOURCE_PROVIDER_AGGREGATE)
        self.assertEqual(projection.quantities, (bg.UsageQuantity(qc.UNIT_INPUT_TOKENS, 100, 100),
                                                 bg.UsageQuantity(qc.UNIT_OUTPUT_TOKENS, 10, 10)))
        self.assertEqual(projection.gaps, ())

    def test_unknown_receipt_reports_nothing(self):
        receipt = wu.unknown_receipt("e2", 3, "gemini")
        self.assertEqual((receipt.source, receipt.total_cost, receipt.duration_ms, receipt.models),
                         (wu.SOURCE_NONE, None, None, ()))
        self.assertTrue(receipt.tokens.all_unknown)
        projection = wu.project_budget_quantities(receipt, token_source=wu.TOKEN_SOURCE_PROVIDER_AGGREGATE)
        self.assertEqual((projection.quantities, projection.gaps),
                         ((), (wu.GAP_INPUT_UNKNOWN, wu.GAP_OUTPUT_UNKNOWN)))
        self.assertIsNone(wu.to_budget_receipt(receipt, receipt_id="u1", recorded_at_utc=RECORDED,
                                               token_source=wu.TOKEN_SOURCE_PROVIDER_AGGREGATE))
        with self.assertRaises(ValueError):
            self.receipt(source=wu.SOURCE_NONE)

    def test_cost_values_must_be_exact_and_well_based(self):
        bad = (
            dict(amount=0.5), dict(amount=1), dict(amount=type("Dec", (D,), {})("1")), dict(amount=D("-1")),
            dict(amount=D("-0")), dict(amount=D("Infinity")), dict(amount=D("NaN")), dict(currency="usd"),
            dict(origin="INVOICE"), dict(origin=wu.ORIGIN_PROVIDER_DECLARED, semantics=wu.COST_ACTUAL),
            dict(origin=wu.ORIGIN_HOST_COMPUTED, semantics=wu.COST_ACTUAL),
            dict(origin=wu.ORIGIN_EXTERNALLY_ATTESTED, semantics=wu.COST_ESTIMATE),
        )
        for kwargs in bad:
            with self.subTest(kwargs=repr(kwargs)):
                fields = dict(amount=D("1"), currency="EUR", origin=wu.ORIGIN_HOST_COMPUTED,
                              semantics=wu.COST_LIST_PRICE)
                fields.update(kwargs)
                with self.assertRaises(ValueError):
                    wu.DeclaredCost(**fields)

    def test_token_counts_reject_bools_and_out_of_range(self):
        for value in (True, -1, 1.0, wu.MAX_TOKENS + 1, "5"):
            with self.subTest(value=repr(value)):
                with self.assertRaises(ValueError):
                    wu.TokenCounts(output_tokens=value)
        with self.assertRaises(ValueError):
            wu.TokenCounts(input_semantics="MAYBE")

    def test_a_claude_envelope_receipt_cannot_claim_an_invoice(self):
        claude = dict(provider_id="claude", source=wu.SOURCE_CLAUDE_JSON)
        with self.assertRaises(ValueError):
            self.receipt(**claude, total_cost=self.cost(origin=wu.ORIGIN_EXTERNALLY_ATTESTED,
                                                        semantics=wu.COST_ACTUAL, currency="USD"))
        with self.assertRaises(ValueError):
            self.receipt(**claude, total_cost=self.cost(currency="USD"))
        with self.assertRaises(ValueError):
            self.receipt(provider_id="codex", source=wu.SOURCE_CLAUDE_JSON)

    def test_receipt_structure_invariants(self):
        model = lambda mid, cost=None: wu.ModelUsage(mid, wu.TokenCounts(), cost)  # noqa: E731
        bad = (
            dict(attempt=0), dict(attempt=True), dict(execution_id="E1"), dict(provider_id="Codex"),
            dict(model_id="a/b"), dict(source="STDOUT"), dict(tokens=None), dict(duration_ms=-1),
            dict(duration_ms=True), dict(models=[model("a")]), dict(models=(model("b"), model("a"))),
            dict(models=(model("a"), model("a"))), dict(model_detail_complete=1),
            dict(total_cost=self.cost(), models=(model("a", self.cost(currency="USD")),)),
            dict(total_cost=self.cost("1.00"), models=(model("a", self.cost("0.60")), model("b", self.cost("0.60")))),
            dict(total_cost=1.5),
        )
        for kwargs in bad:
            with self.subTest(kwargs=sorted(kwargs)):
                with self.assertRaises(ValueError):
                    self.receipt(**kwargs)
        with self.assertRaises(ValueError):
            wu.ModelUsage(SECRET, wu.TokenCounts())

    def test_normalization_status_is_derived(self):
        receipt = normalize().receipt
        diag = wu.UsageDiagnostic(wu.VALUE_NEGATIVE, "duration_ms")
        with self.assertRaises(ValueError):
            wu.UsageNormalization(wu.STATUS_NORMALIZED, wu.POLICY_DEGRADE, receipt, (diag,))
        with self.assertRaises(ValueError):
            wu.UsageNormalization(wu.STATUS_DEGRADED, wu.POLICY_REJECT, receipt, (diag,))
        with self.assertRaises(ValueError):
            wu.UsageNormalization(wu.STATUS_REJECTED, wu.POLICY_REJECT, receipt, (diag,))
        with self.assertRaises(ValueError):
            wu.UsageNormalization(wu.STATUS_NORMALIZED, None, receipt, ())
        with self.assertRaises(ValueError):
            wu.UsageDiagnostic(wu.VALUE_NEGATIVE, SECRET)
        self.assertEqual(wu.UsageNormalization(wu.STATUS_DEGRADED, wu.POLICY_DEGRADE, receipt, (diag,)).status,
                         wu.STATUS_DEGRADED)


class BudgetCompatibilityTests(unittest.TestCase):
    """The projection feeds the real FCP-10B-02 accounting; cost comes from
    Host tariffs there, never from the provider-declared figure."""

    def evaluate(self, receipts, limits):
        tariffs = (
            bg.Tariff("t-in", "claude", qc.UNIT_INPUT_TOKENS, D("3"), 1_000_000, "EUR", "2026-01-01T00:00:00Z"),
            bg.Tariff("t-out", "claude", qc.UNIT_OUTPUT_TOKENS, D("15"), 1_000_000, "EUR", "2026-01-01T00:00:00Z"),
        )
        policy = bg.BudgetPolicy(policy_id="pol", currency="EUR", granularity=D("0.01"), limits=limits)
        return bg.evaluate_budget(bg.BudgetRequest(
            request_id="req", as_of_utc=AS_OF, policy=policy,
            executions=(bg.BudgetExecution("e1", "claude", INCURRED),), receipts=receipts, tariffs=tariffs))

    def limits(self):
        return (qc.QuotaLimit(limit_id="in", scope=qc.SCOPE_GLOBAL, unit=qc.UNIT_INPUT_TOKENS, maximum=10_000,
                              window=DAY),
                qc.QuotaLimit(limit_id="out", scope=qc.SCOPE_GLOBAL, unit=qc.UNIT_OUTPUT_TOKENS, maximum=10_000,
                              window=DAY),
                bg.CostLimit(limit_id="money", scope=qc.SCOPE_GLOBAL, maximum=D("10.00"), window=DAY))

    def budget_receipt(self, env):
        return wu.to_budget_receipt(normalize(env).receipt, receipt_id="u1", recorded_at_utc=RECORDED,
                                    token_source=wu.TOKEN_SOURCE_PROVIDER_AGGREGATE)

    def test_cache_free_claude_receipt_is_accounted_exactly(self):
        env = {"usage": {"input_tokens": 1000, "output_tokens": 500, "cache_creation_input_tokens": 0,
                         "cache_read_input_tokens": 0}, "total_cost_usd": 9.99}
        receipt = self.budget_receipt(env)
        self.assertEqual((receipt.execution_id, receipt.basis, receipt.reliability),
                         ("e1", bg.BASIS_OBSERVED, qc.RELIABILITY_CALLER_OBSERVED))
        result = self.evaluate((receipt,), self.limits())
        self.assertEqual(result.verdict, bg.READY)
        self.assertEqual(result.account("in").observed, 1000)
        self.assertEqual(result.account("out").observed, 500)
        # 1000 * 3/1M + 500 * 15/1M = 0.0105 -> 0.02 from Host tariffs, not the declared 9.99 USD.
        self.assertEqual(result.account("money").observed, D("0.02"))

    def test_unmapped_cache_tokens_fail_closed_instead_of_undercounting(self):
        projection = wu.project_budget_quantities(normalize().receipt,
                                                  token_source=wu.TOKEN_SOURCE_PROVIDER_AGGREGATE)
        self.assertEqual(projection.gaps, (wu.GAP_CACHE_TOKENS_UNMAPPED,))
        result = self.evaluate((self.budget_receipt(envelope()),), self.limits())
        self.assertEqual(result.account("out").observed, 500)
        for limit_id in ("in", "money"):
            account = result.account(limit_id)
            self.assertIn(bg.USAGE_UNKNOWN, account.reasons)
            self.assertIsNone(account.accounted)
        self.assertEqual(result.verdict, bg.UNKNOWN)

    def test_projection_gaps_name_each_missing_semantics(self):
        cache_unknown = normalize({"usage": {"input_tokens": 5, "output_tokens": 1}}).receipt
        self.assertEqual(wu.project_budget_quantities(cache_unknown, token_source=wu.TOKEN_SOURCE_PROVIDER_AGGREGATE)
                         .gaps, (wu.GAP_CACHE_TOKENS_UNKNOWN,))
        semantics_unknown = wu.AttemptUsageReceipt("e1", 1, "codex", wu.SOURCE_HOST_NORMALIZED,
                                                   wu.TokenCounts(5, 1))
        self.assertEqual(wu.project_budget_quantities(semantics_unknown,
                                                      token_source=wu.TOKEN_SOURCE_PROVIDER_AGGREGATE).gaps,
                         (wu.GAP_INPUT_SEMANTICS_UNKNOWN,))
        self.assertEqual(wu.project_budget_quantities(semantics_unknown, token_source="BOTH"),
                         wu.BudgetProjection((), (wu.GAP_TOKEN_SOURCE_UNKNOWN,)))
        with self.assertRaises(TypeError):
            wu.project_budget_quantities(semantics_unknown.to_dict(), token_source=wu.TOKEN_SOURCE_MODEL_DETAIL)

    def test_receipt_fits_the_existing_normalized_result_metadata(self):
        receipt = normalize().receipt
        result = rprov.NormalizedResult(process_status=rprov.ProcessStatus.OK,
                                        work_status=rprov.WorkStatus.UNVERIFIED,
                                        provider_metadata={"usage_receipt": receipt.to_dict()})
        restored = json.loads(json.dumps(result.as_dict(), sort_keys=True))
        self.assertEqual(restored["provider_metadata"]["usage_receipt"], json.loads(wu.canonical_json(receipt)))


class PurityTests(unittest.TestCase):
    def test_module_imports_and_calls_nothing_effectful(self):
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported |= {f"{node.module}.{alias.name}" for alias in node.names}
        self.assertEqual(imported, {
            "__future__.annotations", "hashlib", "math", "re", "dataclasses.dataclass", "decimal.Decimal",
            "typing.Optional", "scripts.ai.fabric_resource_quota_budget", "scripts.ai.fabric_resource_quota_contract",
            "scripts.ai.fabric_scheduler_contract", "fabric_resource_quota_budget", "fabric_resource_quota_contract",
            "fabric_scheduler_contract",
        })
        called = {node.func.id for node in ast.walk(tree)
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
        self.assertFalse(called & {"open", "print", "input", "eval", "exec", "compile", "__import__", "setattr"})


if __name__ == "__main__":
    unittest.main()
