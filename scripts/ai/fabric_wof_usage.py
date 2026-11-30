"""WOF-07A: Provider usage and cost receipts per attempt - pure,
deterministic, provider-neutral, NON-AUTHORITATIVE core.

Answers ONE question: given the usage fields a provider already reported for
one attempt (or the ones a Host already normalized), what typed, immutable,
secret-free receipt do they support, and which of its values are unknown,
anomalous or contradictory? It never answers "what was billed?".

Why this is a normalization, not an accounting or billing system
----------------------------------------------------------------
* Reuse, not duplication. Budgets, tariffs, windows and money arithmetic stay
  in FCP-10B-02 (`fabric_resource_quota_budget`): this module owns no price,
  no tariff, no budget and no cost model. `project_budget_quantities` /
  `to_budget_receipt` map a receipt onto the existing FCP-10A-01 usage units
  (INPUT_TOKENS, OUTPUT_TOKENS) and the FCP-10B-02 `UsageReceipt`, so a Host
  prices it there with its own tariffs. A provider-declared cost is kept as
  declared evidence only and is never fed to the budget as a tariff.
* Nothing here starts, retries, routes, charges, calls a provider, runs a
  process or touches Git, the filesystem, stdout, the clock, the environment
  or the network. Adapters, the Runner ledger, the router and the Control
  Plane are untouched; durable export and adapter wiring belong to WOF-07.
* Binding is Host-supplied: `execution_id` (an FCP-10A-01 id, e.g. the one a
  Host declares as `BudgetExecution.execution_id`), `attempt` and the
  provider id. Nothing is read from a session, a path or prose.
* Unknown is not zero: every count, duration and cost is None when it was not
  reported. Tokens keep separate semantics (input, output, cache creation,
  cache read) and `input_semantics` states whether input includes cache
  tokens; cache is never added to input and TOTAL_TOKENS is never derived.
* The provider aggregate (`tokens`, `total_cost`) and the per-model detail
  (`models`) are kept apart and never summed together. The only cross-check
  is structural: the known per-model costs cannot exceed the declared total
  by more than `COST_DETAIL_TOLERANCE` (binary-float artifacts of a JSON
  envelope), otherwise COST_DETAIL_EXCEEDS_TOTAL.
* Cost is an exact, finite, non-negative, bounded `decimal.Decimal` (never a
  float) in an ISO-4217-shaped currency, with an explicit origin and
  semantics: PROVIDER_DECLARED is only ever an ESTIMATE (the Claude envelope's
  `total_cost_usd` is the CLI's own figure, not an invoice); ACTUAL requires
  EXTERNALLY_ATTESTED evidence the Host supplies. No subscription cost is
  inferred.

Claude adapter (`from_claude_envelope`)
---------------------------------------
Reads, from an already-parsed JSON object only, exactly `usage`
(`input_tokens`, `output_tokens`, `cache_creation_input_tokens`,
`cache_read_input_tokens`), `total_cost_usd`, `duration_ms` and `modelUsage`
(per model: `inputTokens`, `outputTokens`, `cacheCreationInputTokens`,
`cacheReadInputTokens`, `costUSD`). Every other key (result prose, session
ids, paths, nested objects, unknown counters) is discarded and only counted.
A JSON null is absent. Booleans are never numbers, counts must be ints, money
may be int, float (via its shortest repr) or Decimal (exact: parse with
`json.loads(..., parse_float=Decimal)`). Codex and Gemini have no adapter: no
format of theirs is assumed; a Host builds an `AttemptUsageReceipt` with
SOURCE_HOST_NORMALIZED from values it already holds, or `unknown_receipt`.

Anomaly policy (explicit, no default): POLICY_REJECT returns no receipt on any
anomaly; POLICY_DEGRADE turns each anomalous value into unknown (a malformed
or invalid model entry is dropped and `model_detail_complete` becomes False;
a cost contradiction makes every cost unknown). An invalid binding, policy or
envelope is always REJECTED. Diagnostics are (code, field) pairs from fixed
vocabularies: no raw value, model key or unknown key name is ever echoed.
Outputs fix every zero-authority flag (including `charge_made`,
`provider_api_called` and `ledger_written`) to False.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

try:
    from scripts.ai import fabric_resource_quota_budget as bg
    from scripts.ai import fabric_resource_quota_contract as qc
    from scripts.ai import fabric_scheduler_contract as sc
except ImportError:  # pragma: no cover - direct script execution
    import fabric_resource_quota_budget as bg  # type: ignore[no-redef]
    import fabric_resource_quota_contract as qc  # type: ignore[no-redef]
    import fabric_scheduler_contract as sc  # type: ignore[no-redef]

SCHEMA = "wof07a-attempt-usage-receipt-v1"
NORMALIZATION_SCHEMA = "wof07a-usage-normalization-v1"
SCHEMA_VERSION = 1
USAGE_MARKER = "WOF07A_USAGE_DECLARED_NOT_BILLED_NOT_CERTIFIED"

MAX_TOKENS = qc.UNIT_MAXIMUM[qc.UNIT_INPUT_TOKENS]
MAX_ATTEMPT = qc.UNIT_MAXIMUM[qc.UNIT_ATTEMPTS]
MAX_DURATION_MS = qc.MAX_WINDOW_SECONDS * 1000
MAX_MODELS = 32
MAX_CANONICAL_JSON_BYTES = qc.MAX_CANONICAL_JSON_BYTES
COST_DETAIL_TOLERANCE = Decimal("1E-9")

# Model ids are opaque provider names; never a path ("/"), never secret-shaped.
_MODEL_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:@\[\]-]{0,63}")

CLAUDE_PROVIDER_ID = "claude"
CLAUDE_CURRENCY = "USD"

INPUT_EXCLUDES_CACHE = "EXCLUDES_CACHE"
INPUT_INCLUDES_CACHE = "INCLUDES_CACHE"
INPUT_SEMANTICS_UNKNOWN = "UNKNOWN"
INPUT_SEMANTICS = (INPUT_EXCLUDES_CACHE, INPUT_INCLUDES_CACHE, INPUT_SEMANTICS_UNKNOWN)

ORIGIN_PROVIDER_DECLARED = "PROVIDER_DECLARED"
ORIGIN_HOST_COMPUTED = "HOST_COMPUTED"
ORIGIN_EXTERNALLY_ATTESTED = "EXTERNALLY_ATTESTED"
COST_ORIGINS = (ORIGIN_PROVIDER_DECLARED, ORIGIN_HOST_COMPUTED, ORIGIN_EXTERNALLY_ATTESTED)
COST_ESTIMATE = "ESTIMATE"
COST_LIST_PRICE = "LIST_PRICE"
COST_ACTUAL = "ACTUAL"
COST_SEMANTICS = (COST_ESTIMATE, COST_LIST_PRICE, COST_ACTUAL)
# Only these (origin, semantics) pairs exist: a provider's own figure is an
# estimate, a Host computation is a list price or an estimate, and only an
# externally attested figure is actual.
COST_BASES = frozenset({
    (ORIGIN_PROVIDER_DECLARED, COST_ESTIMATE), (ORIGIN_HOST_COMPUTED, COST_LIST_PRICE),
    (ORIGIN_HOST_COMPUTED, COST_ESTIMATE), (ORIGIN_EXTERNALLY_ATTESTED, COST_ACTUAL),
})

SOURCE_CLAUDE_JSON = "CLAUDE_JSON_ENVELOPE"
SOURCE_HOST_NORMALIZED = "HOST_NORMALIZED"
SOURCE_NONE = "NONE"
SOURCES = (SOURCE_CLAUDE_JSON, SOURCE_HOST_NORMALIZED, SOURCE_NONE)

POLICY_REJECT = "REJECT"
POLICY_DEGRADE = "DEGRADE_TO_UNKNOWN"
POLICIES = (POLICY_REJECT, POLICY_DEGRADE)

STATUS_NORMALIZED = "NORMALIZED"
STATUS_DEGRADED = "NORMALIZED_DEGRADED"
STATUS_REJECTED = "REJECTED"
STATUSES = (STATUS_NORMALIZED, STATUS_DEGRADED, STATUS_REJECTED)

# Diagnostic codes in their fixed canonical order. The first three always
# reject: without a policy, a binding or an object there is nothing to keep.
POLICY_UNKNOWN = "POLICY_UNKNOWN"
BINDING_INVALID = "BINDING_INVALID"
ENVELOPE_NOT_OBJECT = "ENVELOPE_NOT_OBJECT"
FIELD_TYPE_INVALID = "FIELD_TYPE_INVALID"
VALUE_NOT_FINITE = "VALUE_NOT_FINITE"
VALUE_NEGATIVE = "VALUE_NEGATIVE"
VALUE_OUT_OF_RANGE = "VALUE_OUT_OF_RANGE"
MODELS_TOO_MANY = "MODELS_TOO_MANY"
MODEL_ID_INVALID = "MODEL_ID_INVALID"
MODEL_ENTRY_MALFORMED = "MODEL_ENTRY_MALFORMED"
COST_DETAIL_EXCEEDS_TOTAL = "COST_DETAIL_EXCEEDS_TOTAL"
DIAGNOSTIC_CODES = (
    POLICY_UNKNOWN, BINDING_INVALID, ENVELOPE_NOT_OBJECT, FIELD_TYPE_INVALID, VALUE_NOT_FINITE, VALUE_NEGATIVE,
    VALUE_OUT_OF_RANGE, MODELS_TOO_MANY, MODEL_ID_INVALID, MODEL_ENTRY_MALFORMED, COST_DETAIL_EXCEEDS_TOTAL,
)
FATAL_CODES = frozenset({POLICY_UNKNOWN, BINDING_INVALID, ENVELOPE_NOT_OBJECT})

# Claude envelope keys read (and nothing else), as (envelope key, receipt
# field). Model entries are referenced generically: a model key is never
# echoed.
_CLAUDE_USAGE_KEYS = (
    ("input_tokens", "input_tokens"), ("output_tokens", "output_tokens"),
    ("cache_creation_input_tokens", "cache_creation_input_tokens"),
    ("cache_read_input_tokens", "cache_read_input_tokens"),
)
_CLAUDE_MODEL_KEYS = (
    ("inputTokens", "input_tokens"), ("outputTokens", "output_tokens"),
    ("cacheCreationInputTokens", "cache_creation_input_tokens"),
    ("cacheReadInputTokens", "cache_read_input_tokens"),
)
_CLAUDE_MODEL_COST_KEY = "costUSD"
FIELDS = (
    "policy", "binding", "envelope", "usage",
    *("usage." + key for key, _ in _CLAUDE_USAGE_KEYS),
    "total_cost_usd", "duration_ms", "modelUsage", "modelUsage.<model>",
    *("modelUsage.<model>." + key for key, _ in _CLAUDE_MODEL_KEYS),
    "modelUsage.<model>." + _CLAUDE_MODEL_COST_KEY,
)

TOKEN_SOURCE_PROVIDER_AGGREGATE = "PROVIDER_AGGREGATE"
TOKEN_SOURCE_MODEL_DETAIL = "MODEL_DETAIL"
TOKEN_SOURCES = (TOKEN_SOURCE_PROVIDER_AGGREGATE, TOKEN_SOURCE_MODEL_DETAIL)

# Why a budget projection omits a unit, in their fixed canonical order.
GAP_TOKEN_SOURCE_UNKNOWN = "TOKEN_SOURCE_UNKNOWN"
GAP_MODEL_DETAIL_INCOMPLETE = "MODEL_DETAIL_INCOMPLETE"
GAP_INPUT_UNKNOWN = "INPUT_UNKNOWN"
GAP_INPUT_SEMANTICS_UNKNOWN = "INPUT_SEMANTICS_UNKNOWN"
GAP_CACHE_TOKENS_UNKNOWN = "CACHE_TOKENS_UNKNOWN"
GAP_CACHE_TOKENS_UNMAPPED = "CACHE_TOKENS_UNMAPPED"
GAP_OUTPUT_UNKNOWN = "OUTPUT_UNKNOWN"
PROJECTION_GAPS = (
    GAP_TOKEN_SOURCE_UNKNOWN, GAP_MODEL_DETAIL_INCOMPLETE, GAP_INPUT_UNKNOWN, GAP_INPUT_SEMANTICS_UNKNOWN,
    GAP_CACHE_TOKENS_UNKNOWN, GAP_CACHE_TOKENS_UNMAPPED, GAP_OUTPUT_UNKNOWN,
)

_TOKEN_FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def _valid_model_id(value) -> bool:
    return type(value) is str and _MODEL_ID_RE.fullmatch(value) is not None and not qc._secret_shaped(value)


def _valid_execution_id(value) -> bool:
    return qc._valid_id(value) and not qc._secret_shaped(value)


def _optional_count(value, upper: int) -> bool:
    return value is None or qc._bounded_int(value, 0, upper)


def _money_text(value: Decimal) -> str:
    return format(value, "f")


# ---------------------------------------------------------------------------
# Receipt
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TokenCounts:
    """Separate token counts (None: not reported). `input_semantics` states
    whether `input_tokens` already includes the cache counts."""
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cache_creation_input_tokens: Optional[int] = None
    cache_read_input_tokens: Optional[int] = None
    input_semantics: str = INPUT_SEMANTICS_UNKNOWN

    def __post_init__(self):
        if not all(_optional_count(getattr(self, name), MAX_TOKENS) for name in _TOKEN_FIELDS):
            raise ValueError("token counts must be None or ints in 0..MAX_TOKENS")
        if not qc._in(self.input_semantics, INPUT_SEMANTICS):
            raise ValueError("input_semantics must be a known semantics")

    @property
    def all_unknown(self) -> bool:
        return all(getattr(self, name) is None for name in _TOKEN_FIELDS)

    def to_dict(self) -> dict:
        return {**{name: getattr(self, name) for name in _TOKEN_FIELDS}, "input_semantics": self.input_semantics}


@dataclass(frozen=True)
class DeclaredCost:
    """An exact amount with its currency, origin and semantics. Not an
    invoice unless `semantics` is ACTUAL (EXTERNALLY_ATTESTED only)."""
    amount: Decimal
    currency: str
    origin: str
    semantics: str

    def __post_init__(self):
        if not bg._decimal_ok(self.amount):
            raise ValueError("amount must be an exact, finite, non-negative, bounded Decimal")
        if not (type(self.currency) is str and bg._CURRENCY_RE.fullmatch(self.currency)):
            raise ValueError("currency must be ISO-4217-shaped")
        if not (qc._in(self.origin, COST_ORIGINS) and qc._in(self.semantics, COST_SEMANTICS)
                and (self.origin, self.semantics) in COST_BASES):
            raise ValueError("origin / semantics must be an allowed cost basis")

    @property
    def is_actual(self) -> bool:
        return self.semantics == COST_ACTUAL

    def to_dict(self) -> dict:
        return {"amount": _money_text(self.amount), "currency": self.currency, "origin": self.origin,
                "semantics": self.semantics}


@dataclass(frozen=True)
class ModelUsage:
    """Per-model detail as the provider reported it (never merged into, nor
    added to, the provider aggregate)."""
    model_id: str
    tokens: TokenCounts
    cost: Optional[DeclaredCost] = None

    def __post_init__(self):
        if not _valid_model_id(self.model_id):
            raise ValueError("model_id must be a valid, non-secret model id")
        if type(self.tokens) is not TokenCounts:
            raise ValueError("tokens must be TokenCounts")
        if self.cost is not None and type(self.cost) is not DeclaredCost:
            raise ValueError("cost must be None or a DeclaredCost")

    def to_dict(self) -> dict:
        return {"model_id": self.model_id, "tokens": self.tokens.to_dict(),
                "cost": None if self.cost is None else self.cost.to_dict()}


def _costs_contradict(total: Optional[DeclaredCost], models) -> bool:
    known = [m.cost.amount for m in models if m.cost is not None]
    if total is None or not known:
        return False
    detail = Decimal(0)
    for amount in known:
        detail = bg._plus(detail, amount)
    return bg._minus(detail, total.amount) > COST_DETAIL_TOLERANCE


class _UsageGuarantees(bg._BudgetGuarantees):
    """FCP-10B-02 zero-authority flags (no charge, no provider API, no ledger
    write) under the WOF-07A marker."""

    @staticmethod
    def _guarantees() -> dict:
        guarantees = bg._BudgetGuarantees._guarantees()
        guarantees.update(marker=USAGE_MARKER)
        return guarantees


@dataclass(frozen=True)
class AttemptUsageReceipt(_UsageGuarantees):
    """Usage of one Host-identified attempt. `tokens` / `total_cost` are the
    provider aggregate; `models` the per-model detail, sorted by model id;
    `model_detail_complete` is True only when every reported model entry was
    kept. Construction re-checks every invariant, so a hand-made receipt
    cannot claim an invoice from a provider envelope or contradictory costs."""
    execution_id: str
    attempt: int
    provider_id: str
    source: str
    tokens: TokenCounts
    model_id: Optional[str] = None
    total_cost: Optional[DeclaredCost] = None
    duration_ms: Optional[int] = None
    models: tuple = ()
    model_detail_complete: bool = False

    def __post_init__(self):
        if not (_valid_execution_id(self.execution_id) and qc._bounded_int(self.attempt, 1, MAX_ATTEMPT)
                and sc._valid_provider_id(self.provider_id)):
            raise ValueError("execution_id / attempt / provider_id must be a valid Host binding")
        if self.model_id is not None and not _valid_model_id(self.model_id):
            raise ValueError("model_id must be None or a valid, non-secret model id")
        if not qc._in(self.source, SOURCES):
            raise ValueError("source must be a known source")
        if type(self.tokens) is not TokenCounts:
            raise ValueError("tokens must be TokenCounts")
        if self.total_cost is not None and type(self.total_cost) is not DeclaredCost:
            raise ValueError("total_cost must be None or a DeclaredCost")
        if not _optional_count(self.duration_ms, MAX_DURATION_MS):
            raise ValueError("duration_ms must be None or an int in 0..MAX_DURATION_MS")
        if not (type(self.models) is tuple and len(self.models) <= MAX_MODELS
                and all(type(m) is ModelUsage for m in self.models)):
            raise ValueError("models must be a tuple of at most MAX_MODELS ModelUsage")
        ids = [m.model_id for m in self.models]
        if ids != sorted(set(ids)):
            raise ValueError("models must be sorted and unique by model_id")
        if type(self.model_detail_complete) is not bool:
            raise ValueError("model_detail_complete must be a bool")
        costs = [c for c in [self.total_cost] + [m.cost for m in self.models] if c is not None]
        if len({c.currency for c in costs}) > 1:
            raise ValueError("every cost of one receipt has one currency (no conversion)")
        if _costs_contradict(self.total_cost, self.models):
            raise ValueError("per-model costs cannot exceed the declared total")
        if self.source == SOURCE_NONE and (
                not self.tokens.all_unknown or costs or self.duration_ms is not None or self.models
                or self.model_detail_complete):
            raise ValueError("a NONE receipt reports nothing")
        if self.source == SOURCE_CLAUDE_JSON:
            if self.provider_id != CLAUDE_PROVIDER_ID:
                raise ValueError("a Claude envelope belongs to the claude provider")
            if any((c.origin, c.semantics, c.currency) != (ORIGIN_PROVIDER_DECLARED, COST_ESTIMATE, CLAUDE_CURRENCY)
                   for c in costs):
                raise ValueError("a Claude envelope cost is only a provider-declared USD estimate")

    @property
    def has_actual_cost(self) -> bool:
        return self.total_cost is not None and self.total_cost.is_actual

    def to_dict(self) -> dict:
        return {
            "schema": SCHEMA, "schema_version": SCHEMA_VERSION, "execution_id": self.execution_id,
            "attempt": self.attempt, "provider_id": self.provider_id, "model_id": self.model_id,
            "source": self.source, "tokens": self.tokens.to_dict(),
            "total_cost": None if self.total_cost is None else self.total_cost.to_dict(),
            "duration_ms": self.duration_ms, "models": [m.to_dict() for m in self.models],
            "model_detail_complete": self.model_detail_complete, **_UsageGuarantees._guarantees(),
        }


def unknown_receipt(execution_id: str, attempt: int, provider_id: str,
                    model_id: Optional[str] = None) -> AttemptUsageReceipt:
    """An attempt whose provider reported no usage at all (e.g. a provider
    without a known usage format): everything unknown, nothing zero."""
    return AttemptUsageReceipt(execution_id=execution_id, attempt=attempt, provider_id=provider_id,
                               source=SOURCE_NONE, tokens=TokenCounts(), model_id=model_id)


def receipt_fingerprint(receipt: AttemptUsageReceipt) -> str:
    return hashlib.sha256(canonical_json(receipt).encode("ascii")).hexdigest()


# ---------------------------------------------------------------------------
# Normalization result
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class UsageDiagnostic:
    """A sanitized anomaly: a code and a symbolic field, never a value."""
    code: str
    field: str

    def __post_init__(self):
        if not (qc._in(self.code, DIAGNOSTIC_CODES) and qc._in(self.field, FIELDS)):
            raise ValueError("diagnostics hold only vocabulary codes and fields")


def _diagnostic_key(diagnostic: UsageDiagnostic) -> tuple:
    return DIAGNOSTIC_CODES.index(diagnostic.code), FIELDS.index(diagnostic.field)


@dataclass(frozen=True)
class UsageNormalization(_UsageGuarantees):
    """Outcome of one normalization. Construction re-derives the status from
    the policy, the diagnostics and the receipt."""
    status: str
    policy: Optional[str]
    receipt: Optional[AttemptUsageReceipt]
    diagnostics: tuple
    ignored_field_count: int = 0

    def __post_init__(self):
        if not qc._in(self.status, STATUSES):
            raise ValueError("unknown status")
        if self.policy is not None and not qc._in(self.policy, POLICIES):
            raise ValueError("unknown policy")
        if not (type(self.diagnostics) is tuple and all(type(d) is UsageDiagnostic for d in self.diagnostics)):
            raise ValueError("diagnostics must be a tuple of UsageDiagnostic")
        if list(self.diagnostics) != sorted(set(self.diagnostics), key=_diagnostic_key):
            raise ValueError("diagnostics must be unique and canonically ordered")
        if not qc._bounded_int(self.ignored_field_count, 0, 10 ** 9):
            raise ValueError("ignored_field_count must be a non-negative int")
        if self.receipt is not None and type(self.receipt) is not AttemptUsageReceipt:
            raise ValueError("receipt must be None or an AttemptUsageReceipt")
        fatal = any(d.code in FATAL_CODES for d in self.diagnostics)
        if self.policy is None and not fatal:
            raise ValueError("only a fatal normalization lacks a policy")
        if fatal or (self.diagnostics and self.policy == POLICY_REJECT):
            expected = STATUS_REJECTED
        else:
            expected = STATUS_DEGRADED if self.diagnostics else STATUS_NORMALIZED
        if self.status != expected:
            raise ValueError("status must be exactly the one derived from policy and diagnostics")
        if (self.receipt is None) != (expected == STATUS_REJECTED):
            raise ValueError("a receipt exists exactly when the normalization is not rejected")

    def to_dict(self) -> dict:
        return {
            "schema": NORMALIZATION_SCHEMA, "schema_version": SCHEMA_VERSION, "status": self.status,
            "policy": self.policy, "diagnostics": [[d.code, d.field] for d in self.diagnostics],
            "ignored_field_count": self.ignored_field_count,
            "receipt": None if self.receipt is None else self.receipt.to_dict(),
            **_UsageGuarantees._guarantees(),
        }


def canonical_json(value) -> str:
    """Stable, sorted, compact, size-bounded serialization of the exact
    receipt or normalization types (a subclass cannot substitute `to_dict`)."""
    if type(value) is AttemptUsageReceipt:
        payload = AttemptUsageReceipt.to_dict(value)
    elif type(value) is UsageNormalization:
        payload = UsageNormalization.to_dict(value)
    else:
        raise TypeError("canonical_json accepts only an AttemptUsageReceipt or a UsageNormalization")
    text = sc._canonical(payload)
    if len(text) > MAX_CANONICAL_JSON_BYTES:
        raise ValueError("canonical value exceeds MAX_CANONICAL_JSON_BYTES")
    return text


def _finish(policy, diagnostics: set, receipt_fields: Optional[dict], ignored: int) -> UsageNormalization:
    ordered = tuple(sorted((UsageDiagnostic(c, f) for c, f in diagnostics), key=_diagnostic_key))
    fatal = any(d.code in FATAL_CODES for d in ordered)
    if fatal or (ordered and policy == POLICY_REJECT):
        return UsageNormalization(status=STATUS_REJECTED, policy=policy if qc._in(policy, POLICIES) else None,
                                  receipt=None, diagnostics=ordered, ignored_field_count=ignored)
    return UsageNormalization(status=STATUS_DEGRADED if ordered else STATUS_NORMALIZED, policy=policy,
                              receipt=AttemptUsageReceipt(**receipt_fields), diagnostics=ordered,
                              ignored_field_count=ignored)


# ---------------------------------------------------------------------------
# Claude adapter
# ---------------------------------------------------------------------------

def _present(container: dict, key: str) -> bool:
    return key in container and container[key] is not None


def _read_count(container: dict, key: str, field: str, upper: int, diagnostics: set) -> Optional[int]:
    if not _present(container, key):
        return None
    value = container[key]
    if type(value) is float and not math.isfinite(value):
        diagnostics.add((VALUE_NOT_FINITE, field))
        return None
    if type(value) is not int:
        diagnostics.add((FIELD_TYPE_INVALID, field))
        return None
    if value < 0:
        diagnostics.add((VALUE_NEGATIVE, field))
        return None
    if value > upper:
        diagnostics.add((VALUE_OUT_OF_RANGE, field))
        return None
    return value


def _read_cost(container: dict, key: str, field: str, diagnostics: set) -> Optional[DeclaredCost]:
    if not _present(container, key):
        return None
    value = container[key]
    if type(value) is float:
        if not math.isfinite(value):
            diagnostics.add((VALUE_NOT_FINITE, field))
            return None
        amount = Decimal(repr(value))
    elif type(value) is int:
        amount = Decimal(value)
    elif type(value) is Decimal:
        if not value.is_finite():
            diagnostics.add((VALUE_NOT_FINITE, field))
            return None
        amount = value
    else:
        diagnostics.add((FIELD_TYPE_INVALID, field))
        return None
    if amount.is_signed():
        diagnostics.add((VALUE_NEGATIVE, field))
        return None
    if not bg._decimal_ok(amount):
        diagnostics.add((VALUE_OUT_OF_RANGE, field))
        return None
    return DeclaredCost(amount=amount, currency=CLAUDE_CURRENCY, origin=ORIGIN_PROVIDER_DECLARED,
                        semantics=COST_ESTIMATE)


def _read_tokens(container: dict, keys: tuple, prefix: str, diagnostics: set) -> TokenCounts:
    values = {name: _read_count(container, key, prefix + key, MAX_TOKENS, diagnostics) for key, name in keys}
    return TokenCounts(input_semantics=INPUT_EXCLUDES_CACHE, **values)


def _ignored(container: dict, known: set) -> int:
    return sum(1 for key in container if key not in known)


def from_claude_envelope(envelope, *, execution_id: str, attempt: int, policy: str,
                         model_id: Optional[str] = None) -> UsageNormalization:
    """Pure normalization of an already-parsed Claude `--output-format json`
    object for one Host-identified attempt. Never raises on bad input, never
    mutates it, and never reads anything but the documented usage keys."""
    diagnostics = set()
    if not qc._in(policy, POLICIES):
        diagnostics.add((POLICY_UNKNOWN, "policy"))
    if not (_valid_execution_id(execution_id) and qc._bounded_int(attempt, 1, MAX_ATTEMPT)
            and (model_id is None or _valid_model_id(model_id))):
        diagnostics.add((BINDING_INVALID, "binding"))
    if type(envelope) is not dict:
        diagnostics.add((ENVELOPE_NOT_OBJECT, "envelope"))
    if diagnostics:
        return _finish(policy, diagnostics, None, 0)

    ignored = 0
    tokens = TokenCounts(input_semantics=INPUT_EXCLUDES_CACHE)
    if _present(envelope, "usage"):
        usage = envelope["usage"]
        if type(usage) is not dict:
            diagnostics.add((FIELD_TYPE_INVALID, "usage"))
        else:
            tokens = _read_tokens(usage, _CLAUDE_USAGE_KEYS, "usage.", diagnostics)
            ignored += _ignored(usage, {key for key, _ in _CLAUDE_USAGE_KEYS})
    total_cost = _read_cost(envelope, "total_cost_usd", "total_cost_usd", diagnostics)
    duration_ms = _read_count(envelope, "duration_ms", "duration_ms", MAX_DURATION_MS, diagnostics)

    models, complete = [], False
    if _present(envelope, "modelUsage"):
        raw = envelope["modelUsage"]
        if type(raw) is not dict:
            diagnostics.add((FIELD_TYPE_INVALID, "modelUsage"))
        elif len(raw) > MAX_MODELS:
            diagnostics.add((MODELS_TOO_MANY, "modelUsage"))
        else:
            complete = True
            model_keys = {key for key, _ in _CLAUDE_MODEL_KEYS} | {_CLAUDE_MODEL_COST_KEY}
            prefix = "modelUsage.<model>."
            for key in sorted(k for k in raw if type(k) is str) + [k for k in raw if type(k) is not str]:
                entry = raw[key]
                if not _valid_model_id(key):
                    diagnostics.add((MODEL_ID_INVALID, "modelUsage.<model>"))
                    complete = False
                    continue
                if type(entry) is not dict:
                    diagnostics.add((MODEL_ENTRY_MALFORMED, "modelUsage.<model>"))
                    complete = False
                    continue
                models.append(ModelUsage(
                    model_id=key, tokens=_read_tokens(entry, _CLAUDE_MODEL_KEYS, prefix, diagnostics),
                    cost=_read_cost(entry, _CLAUDE_MODEL_COST_KEY, prefix + _CLAUDE_MODEL_COST_KEY, diagnostics),
                ))
                ignored += _ignored(entry, model_keys)

    if _costs_contradict(total_cost, models):
        # Which side is wrong cannot be known: every cost becomes unknown.
        diagnostics.add((COST_DETAIL_EXCEEDS_TOTAL, "total_cost_usd"))
        total_cost = None
        models = [ModelUsage(model_id=m.model_id, tokens=m.tokens) for m in models]

    return _finish(policy, diagnostics, dict(
        execution_id=execution_id, attempt=attempt, provider_id=CLAUDE_PROVIDER_ID, source=SOURCE_CLAUDE_JSON,
        tokens=tokens, model_id=model_id, total_cost=total_cost, duration_ms=duration_ms, models=tuple(models),
        model_detail_complete=complete,
    ), ignored)


# ---------------------------------------------------------------------------
# FCP-10B-02 budget projection
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BudgetProjection:
    """The FCP-10B-02 `UsageQuantity`s a receipt supports (INPUT_TOKENS,
    OUTPUT_TOKENS; never TOTAL_TOKENS, never cost) and why any is missing."""
    quantities: tuple
    gaps: tuple


def model_detail_tokens(receipt: AttemptUsageReceipt) -> Optional[TokenCounts]:
    """Per-field sum of the per-model detail (None per field when any model
    lacks it), or None when the detail is incomplete or empty. Never
    combined with the provider aggregate."""
    if type(receipt) is not AttemptUsageReceipt:
        raise TypeError("model_detail_tokens accepts only an AttemptUsageReceipt")
    if not (receipt.model_detail_complete and receipt.models):
        return None
    sums = {}
    for name in _TOKEN_FIELDS:
        values = [getattr(m.tokens, name) for m in receipt.models]
        total = None if any(v is None for v in values) else sum(values)
        sums[name] = total if total is None or total <= MAX_TOKENS else None
    semantics = {m.tokens.input_semantics for m in receipt.models}
    return TokenCounts(input_semantics=semantics.pop() if len(semantics) == 1 else INPUT_SEMANTICS_UNKNOWN, **sums)


def project_budget_quantities(receipt: AttemptUsageReceipt, *, token_source: str) -> BudgetProjection:
    """Exactly one explicit token source (aggregate OR detail, never both).
    INPUT_TOKENS is projected only when it cannot hide cache tokens: input
    that includes cache, or input that excludes cache with both cache counts
    known to be zero (the budget vocabulary has no cache unit)."""
    if type(receipt) is not AttemptUsageReceipt:
        raise TypeError("project_budget_quantities accepts only an AttemptUsageReceipt")
    gaps = set()
    if token_source == TOKEN_SOURCE_PROVIDER_AGGREGATE:
        tokens = receipt.tokens
    elif token_source == TOKEN_SOURCE_MODEL_DETAIL:
        tokens = model_detail_tokens(receipt)
        if tokens is None:
            gaps.add(GAP_MODEL_DETAIL_INCOMPLETE)
    else:
        tokens = None
        gaps.add(GAP_TOKEN_SOURCE_UNKNOWN)
    quantities = []
    if tokens is not None:
        cache = (tokens.cache_creation_input_tokens, tokens.cache_read_input_tokens)
        if tokens.input_tokens is None:
            gaps.add(GAP_INPUT_UNKNOWN)
        elif tokens.input_semantics == INPUT_SEMANTICS_UNKNOWN:
            gaps.add(GAP_INPUT_SEMANTICS_UNKNOWN)
        elif tokens.input_semantics == INPUT_EXCLUDES_CACHE and None in cache:
            gaps.add(GAP_CACHE_TOKENS_UNKNOWN)
        elif tokens.input_semantics == INPUT_EXCLUDES_CACHE and any(cache):
            gaps.add(GAP_CACHE_TOKENS_UNMAPPED)
        else:
            quantities.append(bg.UsageQuantity(qc.UNIT_INPUT_TOKENS, tokens.input_tokens, tokens.input_tokens))
        if tokens.output_tokens is None:
            gaps.add(GAP_OUTPUT_UNKNOWN)
        else:
            quantities.append(bg.UsageQuantity(qc.UNIT_OUTPUT_TOKENS, tokens.output_tokens, tokens.output_tokens))
    return BudgetProjection(quantities=tuple(quantities), gaps=bg._ordered(gaps, PROJECTION_GAPS))


def to_budget_receipt(receipt: AttemptUsageReceipt, *, receipt_id: str, recorded_at_utc: str,
                      token_source: str) -> Optional[bg.UsageReceipt]:
    """An FCP-10B-02 OBSERVED, CALLER_OBSERVED receipt for the attempt's
    `execution_id`, or None when nothing can be projected. `receipt_id` and
    `recorded_at_utc` are validated by `evaluate_budget` (fail closed)."""
    projection = project_budget_quantities(receipt, token_source=token_source)
    if not projection.quantities:
        return None
    return bg.UsageReceipt(receipt_id=receipt_id, execution_id=receipt.execution_id, basis=bg.BASIS_OBSERVED,
                           reliability=qc.RELIABILITY_CALLER_OBSERVED, recorded_at_utc=recorded_at_utc,
                           quantities=projection.quantities)
