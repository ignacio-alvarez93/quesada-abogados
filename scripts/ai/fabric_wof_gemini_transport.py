"""FAB-WOF-03B: governed Gemini Developer API transport and transport-level
benchmark harness for the WOF-03A structured-inference boundary.

Answers ONE question: given a host-specific inference authorization, a
verified Context JIT export (WOF-02A projection), a verifiable budget
(FCP-10B-02) and a host-injected credential, may ONE structured-inference
request be handed to the Gemini `generateContent` endpoint through an
injected HTTP exchange - and what typed, sanitized decision does the host get
back? Nothing here executes, retries, falls back, routes, persists, certifies
or bills anything.

Authority (FAB-004 / FAB-003 / SEC-001)
----------------------------------------
* Gemini is an INFERENCE provider, never an executor. Inference itself is the
  REAL WOF-03A engine (`fabric_wof_gemini.run_inference`): prompt building,
  strict JSON parsing, the closed schema, host-owned / authority-claiming
  field refusal and conversion through the real WOF-01A contract all stay
  there. This module only adds the governance preflight and an
  `InferenceTransport` (`GeminiApiTransport`). Nothing is registered in the
  Runner provider registry and no `runner_providers.Provider` exists here.
* Routing: the Provider Router (`fabric_provider_router_gateway` /
  `fabric_provider_routing_policy`) routes Work Orders to registered EXECUTION
  providers from Provider Registry facts; an inference provider is not one of
  them, so its public API is not compatible and is NOT bypassed nor
  duplicated: this module exposes a provider-neutral adapter and the router
  connection is a pending gap (WOF-05C).
* Nothing is sent by default. `run_governed_inference` blocks BEFORE any
  transport call unless ALL of these hold:
  - a typed, granted `InferenceAuthorization` bound to this request id,
    operation, model, destination, the exact context package digest and the
    exact budget request fingerprint, with output/context/timeout limits the
    inference policy stays within;
  - an `ExternalProjectionPolicy` that `fabric_wof_context.
    project_for_external_inference` accepts for the exact package (integrity
    re-checked there) and destination `GEMINI_DESTINATION`; only COMPLETE
    entries are exported (a truncated entry is refused) and raw request
    context (`InferenceRequest.context`) is refused: context only enters
    through the verified projection;
  - a `BudgetRequest` whose `evaluate_budget` verdict is READY, carrying an
    `AdvisoryReservation` for the `gemini` provider id that reserves at least
    `max_output_tokens` OUTPUT_TOKENS and is in scope of at least one budget;
  - an inference policy with `max_attempts == 1` (no automatic paid retry),
    an explicit timeout (<= MAX_TIMEOUT_SECONDS) and `max_output_tokens`;
  - a fresh `GeminiApiTransport` (single-shot) whose exchange is either
    explicitly offline (`live is False`) or live with `LIVE_HTTPS_ENABLED`.
* `LIVE_HTTPS_ENABLED` is False. A live or shadow call is enabled ONLY by a
  later Direction gate; no test, benchmark or default path performs one.
* The model never supplies a URL, endpoint, model, header or authorization:
  the endpoint is the fixed official host, the model id is the host's
  (validated, path-safe) and any model field outside the WOF-03A schema is
  refused by the engine.

Gemini Developer API contract used (and only this)
--------------------------------------------------
* `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:
  generateContent`, credential in the `x-goog-api-key` header (never in the
  URL, the body, a repr, a finding or an observation).
* Request body: `contents=[{role: "user", parts: [{text: prompt}]}]`,
  `generationConfig={candidateCount: 1, maxOutputTokens: N,
  responseMimeType: "application/json"}`. The WOF-03A closed schema is NOT
  sent as `responseSchema`/`responseJsonSchema`: its compatibility with the
  API's schema subset (anyOf, additionalProperties, minProperties, pattern)
  is not accredited here, so the schema stays enforced locally by the engine
  and the prompt (gap WOF-05C).
* Response envelope: exactly one candidate; `finishReason` STOP accepted;
  MAX_TOKENS is TRUNCATED (the partial text is never parsed); SAFETY,
  RECITATION, BLOCKLIST, PROHIBITED_CONTENT, SPII and IMAGE_SAFETY are
  CONTENT_BLOCKED; any other or missing reason is refused.
  `promptFeedback.blockReason` is CONTENT_BLOCKED. The candidate must hold
  exactly one part whose only key is `text` (thought parts, function calls,
  multiple parts and unknown part keys are refused, not concatenated).
* `usageMetadata`: `promptTokenCount` -> input (INCLUDES_CACHE semantics),
  `cachedContentTokenCount` -> cache read, `candidatesTokenCount` -> output.
  A non-zero `thoughtsTokenCount` makes output UNKNOWN and a non-zero
  `toolUsePromptTokenCount` makes input UNKNOWN (their billing relation is
  not accredited here). Absent or invalid counts are unknown, never zero.
  No tariff, quota or cost is known or inferred.
* HTTP status: 400 / 404 INVALID_REQUEST, 401 / 403 AUTH_FAILED, 429
  QUOTA_EXHAUSTED (the API does not distinguish rate from quota in the
  status and the error body is never read), 500 / 502 / 503 UNAVAILABLE, 408
  / 504 TIMEOUT, 3xx refused (redirects are never followed), anything else
  UNKNOWN. Error bodies are never read, parsed, kept or logged.

Effective transport limits (`StdlibHttpsExchange`, stdlib only)
--------------------------------------------------------------
* `http.client.HTTPSConnection` to the fixed host and port 443 with
  `ssl.create_default_context()` (certificate and hostname verification
  required, TLS >= 1.2). `http.client` never follows redirects and never
  reads proxy environment variables; no tunnel is configured.
* Request body <= MAX_REQUEST_BYTES. Response: only a 200 body is read,
  `Content-Encoding` must be identity, a declared `Content-Length` above the
  cap is refused unread and the body is read in READ_CHUNK_BYTES chunks up
  to the envelope cap (+1 byte to detect overflow): never an unbounded read.
* Timeout: each socket operation is bounded by the timeout (the remaining
  time to the deadline before every body chunk) and the deadline is checked
  between chunks and at the end. NOT guaranteed as a hard wall clock: DNS
  resolution (`getaddrinfo`) is not bounded by socket timeouts, and the TLS
  handshake and a single chunk read may each take up to one socket timeout.
  So `enforces_timeout` is False and the engine reports
  REQUESTED_NOT_GUARANTEED; with a host clock, a late answer is discarded
  (TIMEOUT_EXCEEDED_OBSERVED).

Decisions, usage and observability
----------------------------------
`GovernedOutcome.decision` classifies AUTH / QUOTA / TRANSIENT / TIMEOUT /
SAFETY / PERMANENT / OUTPUT_REJECTED / COMPLETED / BLOCKED; `host_may_retry`
is advice only: `automatic_retry`, `fallback_attempted` and
`duplicate_call_made` are constant False. Usage receipts are the engine's
WOF-07A receipts; `usage_gaps` is `project_budget_quantities` per receipt;
`billing_status` is NOT_APPLICABLE without an HTTP request and otherwise
UNKNOWN_NOT_CLAIMED (never an invoice, never zero cost).
`governed_observation` holds statuses, codes, digests, counts and receipts
only - never the credential, prompt, context, raw answer or error body.

Benchmark
---------
`run_transport_benchmark` replays the WOF-03A (DAG02) synthetic suite
through the full governed path with a `RecordedExchange` (recorded Gemini
HTTP envelopes, offline). Without automatic retry, multi-step DAG02 cases
are reported as not comparable with explicit denominators. It does not
measure real Gemini quality, latency or cost.

Gaps for WOF-05C (explicit)
---------------------------
Real-endpoint verification of the envelope/usage fields above, API version
pinning (v1beta), `responseJsonSchema` compatibility, thought/tool token
billing semantics, a rate-vs-quota distinction for 429, a hard wall-clock
timeout (process/thread isolation), router connection, the Direction live /
shadow gate, credential sourcing (secret store) and real tariffs/quotas.
"""

from __future__ import annotations

import dataclasses
import hashlib
import http.client
import json
import re
import socket
import ssl
import sys
import time
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Optional

try:
    from scripts.ai import fabric_resource_quota_budget as bg
    from scripts.ai import fabric_resource_quota_contract as qc
    from scripts.ai import fabric_wof_context as ctx
    from scripts.ai import fabric_wof_contract as wof
    from scripts.ai import fabric_wof_gemini as g
    from scripts.ai import fabric_wof_usage as wu
except ImportError:  # pragma: no cover - direct script execution
    _this_dir = Path(__file__).resolve().parent
    if str(_this_dir) not in sys.path:
        sys.path.insert(0, str(_this_dir))
    import fabric_resource_quota_budget as bg  # type: ignore[no-redef]
    import fabric_resource_quota_contract as qc  # type: ignore[no-redef]
    import fabric_wof_context as ctx  # type: ignore[no-redef]
    import fabric_wof_contract as wof  # type: ignore[no-redef]
    import fabric_wof_gemini as g  # type: ignore[no-redef]
    import fabric_wof_usage as wu  # type: ignore[no-redef]


# Live HTTPS is disabled until a later Direction gate; never enabled here.
LIVE_HTTPS_ENABLED = False

AUTHORIZATION_SCHEMA = "fab-wof-03b-inference-authorization-v1"
OBSERVATION_SCHEMA = "fab-wof-03b-governed-observation-v1"
BENCHMARK_SCHEMA = "fab-wof-03b-transport-benchmark-v1"
MARKER = "FABWOF03B_GOVERNED_TRANSPORT_NOT_ACTIVATED_NOT_BILLED_NOT_CERTIFIED"

API_HOST = "generativelanguage.googleapis.com"
API_PORT = 443
API_VERSION = "v1beta"
API_KEY_HEADER = "x-goog-api-key"
RESPONSE_MIME_TYPE = "application/json"
GEMINI_DESTINATION = "gemini-developer-api"

_REQUEST_HEADERS = (
    ("Content-Type", "application/json; charset=utf-8"),
    ("Accept", "application/json"),
    ("Accept-Encoding", "identity"),
)

# Path-safe model ids only: no "/", ":", "?", "%", "#" or whitespace.
_MODEL_RE = re.compile(r"[a-z0-9](?:[a-z0-9.-]{0,62}[a-z0-9])?")
_PATH_RE = re.compile(r"/v1beta/models/[a-z0-9](?:[a-z0-9.-]{0,62}[a-z0-9])?:generateContent")
_CREDENTIAL_RE = re.compile(r"[A-Za-z0-9._-]{16,256}")
_CONTENT_LENGTH_RE = re.compile(r"[0-9]{1,12}")

# Module safety ceilings (not tariffs, not quotas).
MAX_TIMEOUT_SECONDS = 600
MAX_REQUEST_BYTES = g.MAX_PROMPT_CHARS_LIMIT * 6 + 4_096
ENVELOPE_BYTES_PER_ANSWER_BYTE = 8
ENVELOPE_OVERHEAD_BYTES = 65_536
MAX_ENVELOPE_BYTES = g.MAX_RESPONSE_BYTES_LIMIT * ENVELOPE_BYTES_PER_ANSWER_BYTE + ENVELOPE_OVERHEAD_BYTES
READ_CHUNK_BYTES = 16_384

TRANSPORT_KIND_GEMINI_API = "GEMINI_DEVELOPER_API_GENERATE_CONTENT"
EXCHANGE_KIND_STDLIB_HTTPS = "STDLIB_HTTPS"
EXCHANGE_KIND_RECORDED = "RECORDED_FAKE_HTTP"

# Exchange failure vocabulary (only the code is ever kept).
EXCHANGE_TIMEOUT = "TIMEOUT"
EXCHANGE_CONNECT_FAILED = "CONNECT_FAILED"
EXCHANGE_TLS_FAILED = "TLS_FAILED"
EXCHANGE_PROTOCOL_ERROR = "PROTOCOL_ERROR"
EXCHANGE_RESPONSE_TOO_LARGE = "RESPONSE_TOO_LARGE"
EXCHANGE_LIVE_DISABLED = "LIVE_DISABLED"
EXCHANGE_REQUEST_REFUSED = "REQUEST_REFUSED"
EXCHANGE_SCRIPT_EXHAUSTED = "SCRIPT_EXHAUSTED"
EXCHANGE_UNEXPECTED = "UNEXPECTED"
_EXCHANGE_TO_TRANSPORT = {
    EXCHANGE_TIMEOUT: g.ERROR_TIMEOUT, EXCHANGE_CONNECT_FAILED: g.ERROR_UNAVAILABLE,
    EXCHANGE_TLS_FAILED: g.ERROR_UNKNOWN, EXCHANGE_PROTOCOL_ERROR: g.ERROR_UNKNOWN,
    EXCHANGE_RESPONSE_TOO_LARGE: g.ERROR_UNKNOWN, EXCHANGE_LIVE_DISABLED: g.ERROR_UNKNOWN,
    EXCHANGE_REQUEST_REFUSED: g.ERROR_INVALID_REQUEST, EXCHANGE_SCRIPT_EXHAUSTED: g.ERROR_SCRIPT_EXHAUSTED,
    EXCHANGE_UNEXPECTED: g.ERROR_UNKNOWN,
}
EXCHANGE_CODES = tuple(_EXCHANGE_TO_TRANSPORT)

# Transport detail vocabulary (sanitized, never a value).
DETAIL_DUPLICATE_CALL_REFUSED = "DUPLICATE_CALL_REFUSED"
DETAIL_CALL_INVALID = "CALL_INVALID"
DETAIL_RETRY_ATTEMPT_REFUSED = "RETRY_ATTEMPT_REFUSED"
DETAIL_MODEL_NOT_ALLOWED = "MODEL_NOT_ALLOWED"
DETAIL_PAYLOAD_INVALID = "PAYLOAD_INVALID"
DETAIL_CREDENTIAL_IN_PAYLOAD = "CREDENTIAL_IN_PAYLOAD"
DETAIL_EXCHANGE_RESULT_INVALID = "EXCHANGE_RESULT_INVALID"
DETAIL_REDIRECT_REFUSED = "REDIRECT_REFUSED"
DETAIL_HTTP_BAD_REQUEST = "HTTP_BAD_REQUEST"
DETAIL_HTTP_AUTH = "HTTP_AUTH_REJECTED"
DETAIL_MODEL_NOT_FOUND = "HTTP_MODEL_NOT_FOUND"
DETAIL_HTTP_TIMEOUT = "HTTP_TIMEOUT"
DETAIL_HTTP_RESOURCE_EXHAUSTED = "HTTP_RESOURCE_EXHAUSTED"
DETAIL_HTTP_UNAVAILABLE = "HTTP_UNAVAILABLE"
DETAIL_HTTP_STATUS_UNEXPECTED = "HTTP_STATUS_UNEXPECTED"
DETAIL_ENVELOPE_TOO_LARGE = "ENVELOPE_TOO_LARGE"
DETAIL_ENVELOPE_NOT_UTF8 = "ENVELOPE_NOT_UTF8"
DETAIL_ENVELOPE_MALFORMED = "ENVELOPE_MALFORMED"
DETAIL_ENVELOPE_INVALID = "ENVELOPE_INVALID"
DETAIL_PROMPT_BLOCKED = "PROMPT_BLOCKED"
DETAIL_NO_CANDIDATE = "NO_CANDIDATE"
DETAIL_CANDIDATES_AMBIGUOUS = "CANDIDATES_AMBIGUOUS"
DETAIL_CANDIDATE_SAFETY = "CANDIDATE_SAFETY_BLOCKED"
DETAIL_FINISH_REASON_MISSING = "FINISH_REASON_MISSING"
DETAIL_FINISH_REASON_UNSUPPORTED = "FINISH_REASON_UNSUPPORTED"
DETAIL_CONTENT_INVALID = "CONTENT_INVALID"
DETAIL_PARTS_AMBIGUOUS = "PARTS_AMBIGUOUS"
DETAIL_PART_UNSUPPORTED = "PART_UNSUPPORTED"
DETAIL_OUTPUT_TRUNCATED = "OUTPUT_TRUNCATED"

FINISH_STOP = "STOP"
FINISH_MAX_TOKENS = "MAX_TOKENS"
SAFETY_FINISH_REASONS = ("SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "IMAGE_SAFETY")

SOURCE_GOVERNANCE = "GOVERNANCE"

STATUS_BLOCKED = "BLOCKED"
STATUS_NOT_SENT = "NOT_SENT"
STATUS_SENT = "SENT"

DECISION_BLOCKED = "BLOCKED_BEFORE_TRANSPORT"
DECISION_COMPLETED = "COMPLETED"
DECISION_OUTPUT_REJECTED = "OUTPUT_REJECTED"
DECISION_AUTH = "AUTH_FAILED"
DECISION_QUOTA = "QUOTA_OR_RATE_LIMITED"
DECISION_TRANSIENT = "TRANSIENT_UNAVAILABLE"
DECISION_TIMEOUT = "TIMEOUT"
DECISION_SAFETY = "SAFETY_BLOCKED"
DECISION_PERMANENT = "PERMANENT_FAILURE"
DECISIONS = (
    DECISION_BLOCKED, DECISION_COMPLETED, DECISION_OUTPUT_REJECTED, DECISION_AUTH, DECISION_QUOTA,
    DECISION_TRANSIENT, DECISION_TIMEOUT, DECISION_SAFETY, DECISION_PERMANENT,
)
_DECISION_BY_ERROR = {
    g.ERROR_AUTH_FAILED: DECISION_AUTH, g.ERROR_QUOTA_EXHAUSTED: DECISION_QUOTA,
    g.ERROR_RATE_LIMITED: DECISION_QUOTA, g.ERROR_UNAVAILABLE: DECISION_TRANSIENT,
    g.ERROR_TIMEOUT: DECISION_TIMEOUT, g.ERROR_CONTENT_BLOCKED: DECISION_SAFETY,
}
# Advice only: the host decides; nothing here retries.
_HOST_MAY_RETRY = frozenset({DECISION_QUOTA, DECISION_TRANSIENT, DECISION_TIMEOUT})

BILLING_NOT_APPLICABLE = "NOT_APPLICABLE"
BILLING_UNKNOWN_NOT_CLAIMED = "UNKNOWN_NOT_CLAIMED"

_CONTEXT_KIND_BY_PACKAGE_KIND = {
    ctx.KIND_CODE: g.CONTEXT_SOURCE_EXCERPT, ctx.KIND_TEST: g.CONTEXT_SOURCE_EXCERPT,
    ctx.KIND_NORMATIVE: g.CONTEXT_CONTRACT_SUMMARY, ctx.KIND_EVIDENCE: g.CONTEXT_HOST_NOTE,
}


# ---------------------------------------------------------------------------
# Credential (host-injected, never shown)
# ---------------------------------------------------------------------------

class ApiCredential:
    """A host-injected API key. This module never reads one from the
    environment, a file or Git. Its value is never part of a repr, str,
    error, finding or observation, and it cannot be pickled or copied."""

    __slots__ = ("_value",)

    def __init__(self, value):
        if type(value) is not str or _CREDENTIAL_RE.fullmatch(value) is None:
            raise ValueError("credential refused: expected 16..256 header-safe characters (value not shown)")
        object.__setattr__(self, "_value", value)

    def __setattr__(self, name, value):
        raise AttributeError("ApiCredential is immutable")

    def __repr__(self) -> str:
        return "ApiCredential(<redacted>)"

    __str__ = __repr__

    def __reduce__(self):
        raise TypeError("ApiCredential cannot be serialized or copied")

    def _header_value(self) -> str:
        return self._value

    def _found_in(self, data: bytes) -> bool:
        return self._value.encode("ascii") in data


# ---------------------------------------------------------------------------
# HTTP exchange boundary (injectable)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class HttpRequest:
    """One fixed-endpoint request. The credential is kept apart from
    `headers` and only joins them in `wire_headers()` at send time."""

    method: str
    host: str
    port: int
    path: str
    headers: tuple
    body: bytes = field(repr=False)
    body_sha256: str
    timeout_seconds: int
    max_response_bytes: int
    credential: ApiCredential = field(repr=False, compare=False)

    def wire_headers(self) -> tuple:
        return self.headers + ((API_KEY_HEADER, self.credential._header_value()),)


@dataclass(frozen=True)
class HttpResult:
    status: int
    body: bytes = field(default=b"", repr=False)
    elapsed_ms: Optional[int] = None


class ExchangeError(Exception):
    """A classified exchange failure: only the vocabulary code is kept."""

    def __init__(self, code: str):
        self.code = code if wof._one_of(code, EXCHANGE_CODES) else EXCHANGE_PROTOCOL_ERROR
        super().__init__(self.code)


# HttpExchange protocol:
#   send(request: HttpRequest) -> HttpResult, or raises ExchangeError
#   live: bool   (False only for an exchange that never touches a network)


def http_request_refusal(request) -> Optional[str]:
    """None when `request` is exactly a fixed-endpoint generateContent
    request inside the module ceilings, else a detail code."""
    if type(request) is not HttpRequest:
        return DETAIL_CALL_INVALID
    if (request.method != "POST" or request.host != API_HOST or request.port != API_PORT
            or not isinstance(request.path, str) or _PATH_RE.fullmatch(request.path) is None
            or request.headers != _REQUEST_HEADERS):
        return DETAIL_CALL_INVALID
    if type(request.body) is not bytes or not 0 < len(request.body) <= MAX_REQUEST_BYTES:
        return DETAIL_PAYLOAD_INVALID
    if request.body_sha256 != hashlib.sha256(request.body).hexdigest():
        return DETAIL_PAYLOAD_INVALID
    if not g._bounded(request.timeout_seconds, 1, MAX_TIMEOUT_SECONDS):
        return DETAIL_CALL_INVALID
    if not g._bounded(request.max_response_bytes, 1, MAX_ENVELOPE_BYTES):
        return DETAIL_CALL_INVALID
    if type(request.credential) is not ApiCredential:
        return DETAIL_CALL_INVALID
    return None


def _https_connection(host: str, port: int, timeout: int, context: ssl.SSLContext):
    return http.client.HTTPSConnection(host, port, timeout=timeout, context=context)


def _tls_context() -> ssl.SSLContext:
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    return context


def _elapsed(start, end) -> Optional[int]:
    value = int(round((end - start) * 1000))
    return value if 0 <= value <= wu.MAX_DURATION_MS else None


class StdlibHttpsExchange:
    """The standard HTTPS exchange (stdlib `http.client` + `ssl`). Refuses
    to send while `LIVE_HTTPS_ENABLED` is False. See the module docstring for
    its exact limits."""

    live = True
    exchange_kind = EXCHANGE_KIND_STDLIB_HTTPS

    def __init__(self, *, monotonic=time.monotonic):
        self._monotonic = monotonic

    def send(self, request: HttpRequest) -> HttpResult:
        if LIVE_HTTPS_ENABLED is not True:
            raise ExchangeError(EXCHANGE_LIVE_DISABLED)
        if http_request_refusal(request) is not None:
            raise ExchangeError(EXCHANGE_REQUEST_REFUSED)
        failure = EXCHANGE_UNEXPECTED
        try:
            return self._exchange(request)
        except ExchangeError as exc:
            failure = exc.code
        except (socket.timeout, TimeoutError):
            failure = EXCHANGE_TIMEOUT
        except ssl.SSLError:
            failure = EXCHANGE_TLS_FAILED
        except http.client.HTTPException:
            failure = EXCHANGE_PROTOCOL_ERROR
        except OSError:
            failure = EXCHANGE_CONNECT_FAILED
        except Exception:  # noqa: BLE001 - its text is never kept
            failure = EXCHANGE_UNEXPECTED
        # Raised outside the handler so no original exception is chained.
        raise ExchangeError(failure)

    def _exchange(self, request: HttpRequest) -> HttpResult:
        start = self._monotonic()
        deadline = start + request.timeout_seconds
        connection = _https_connection(API_HOST, API_PORT, request.timeout_seconds, _tls_context())
        try:
            connection.request("POST", request.path, body=request.body, headers=dict(request.wire_headers()))
            sock = connection.sock
            response = connection.getresponse()
            status = response.status
            if type(status) is not int:
                raise ExchangeError(EXCHANGE_PROTOCOL_ERROR)
            if status != 200:
                # Error and redirect bodies are never read.
                return HttpResult(status=status, body=b"", elapsed_ms=_elapsed(start, self._monotonic()))
            body = self._bounded_body(response, sock, request.max_response_bytes, deadline)
            end = self._monotonic()
            if end > deadline:
                raise ExchangeError(EXCHANGE_TIMEOUT)
            return HttpResult(status=200, body=body, elapsed_ms=_elapsed(start, end))
        finally:
            try:
                connection.close()
            except Exception:  # noqa: BLE001 - closing never changes the outcome
                pass

    def _bounded_body(self, response, sock, cap: int, deadline) -> bytes:
        encoding = response.getheader("Content-Encoding")
        if encoding is not None and encoding.strip().lower() != "identity":
            raise ExchangeError(EXCHANGE_PROTOCOL_ERROR)
        length = response.getheader("Content-Length")
        if length is not None:
            if _CONTENT_LENGTH_RE.fullmatch(length.strip()) is None:
                raise ExchangeError(EXCHANGE_PROTOCOL_ERROR)
            if int(length.strip()) > cap:
                raise ExchangeError(EXCHANGE_RESPONSE_TOO_LARGE)
        chunks, total = [], 0
        while True:
            remaining = deadline - self._monotonic()
            if remaining <= 0:
                raise ExchangeError(EXCHANGE_TIMEOUT)
            if sock is not None:
                sock.settimeout(remaining)
            chunk = response.read(min(READ_CHUNK_BYTES, cap + 1 - total))
            if type(chunk) is not bytes:
                raise ExchangeError(EXCHANGE_PROTOCOL_ERROR)
            if not chunk:
                return b"".join(chunks)
            total += len(chunk)
            if total > cap:
                raise ExchangeError(EXCHANGE_RESPONSE_TOO_LARGE)
            chunks.append(chunk)


class RecordedExchange:
    """Offline exchange: replays recorded `HttpResult`s / `ExchangeError`s
    and records every request. Never touches a network."""

    live = False
    exchange_kind = EXCHANGE_KIND_RECORDED

    def __init__(self, script):
        self._script = tuple(script)
        self.requests: list = []

    def send(self, request: HttpRequest) -> HttpResult:
        self.requests.append(request)
        index = len(self.requests) - 1
        if index >= len(self._script):
            raise ExchangeError(EXCHANGE_SCRIPT_EXHAUSTED)
        step = self._script[index]
        if isinstance(step, ExchangeError):
            raise step
        return step


# ---------------------------------------------------------------------------
# generateContent request and envelope
# ---------------------------------------------------------------------------

def envelope_cap(max_response_bytes: int) -> int:
    """Bytes of HTTP envelope read for an answer of `max_response_bytes`."""
    return min(MAX_ENVELOPE_BYTES, max_response_bytes * ENVELOPE_BYTES_PER_ANSWER_BYTE + ENVELOPE_OVERHEAD_BYTES)


def build_generate_content_request(call: g.TransportCall, credential: ApiCredential) -> HttpRequest:
    """Raises ValueError when the body cannot be built inside the ceilings."""
    payload = {
        "contents": [{"role": "user", "parts": [{"text": call.prompt_text}]}],
        "generationConfig": {
            "candidateCount": 1, "maxOutputTokens": call.max_output_tokens, "responseMimeType": RESPONSE_MIME_TYPE,
        },
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > MAX_REQUEST_BYTES:
        raise ValueError("request body exceeds MAX_REQUEST_BYTES")
    return HttpRequest(
        method="POST", host=API_HOST, port=API_PORT, path=f"/{API_VERSION}/models/{call.model_id}:generateContent",
        headers=_REQUEST_HEADERS, body=body, body_sha256=hashlib.sha256(body).hexdigest(),
        timeout_seconds=call.timeout_seconds, max_response_bytes=envelope_cap(call.max_response_bytes),
        credential=credential,
    )


@dataclass(frozen=True)
class EnvelopeReading:
    """Either `response` (an answer for the engine) or `error_code`."""

    response: Optional[g.TransportResponse]
    error_code: Optional[str]
    detail: Optional[str]
    usage: Optional[g.TransportUsage]


def _count(meta: dict, key: str) -> Optional[int]:
    value = meta.get(key)
    return value if g._bounded(value, 0, wu.MAX_TOKENS) else None


def _nonzero_present(meta: dict, key: str) -> bool:
    return key in meta and meta[key] is not None and meta[key] != 0


def usage_from_metadata(meta) -> Optional[g.TransportUsage]:
    """`usageMetadata` -> TransportUsage; unknown is None, never zero."""
    if type(meta) is not dict:
        return None
    prompt = _count(meta, "promptTokenCount")
    output = _count(meta, "candidatesTokenCount")
    cached = _count(meta, "cachedContentTokenCount")
    if _nonzero_present(meta, "toolUsePromptTokenCount"):
        prompt = None
    if _nonzero_present(meta, "thoughtsTokenCount"):
        output = None
    if prompt is None and output is None and cached is None:
        return None
    return g.TransportUsage(input_tokens=prompt, output_tokens=output, cache_read_input_tokens=cached,
                            input_semantics=wu.INPUT_INCLUDES_CACHE)


def _refusal(code: str, detail: str, usage=None) -> EnvelopeReading:
    return EnvelopeReading(response=None, error_code=code, detail=detail, usage=usage)


def interpret_envelope(body, max_envelope_bytes: int) -> EnvelopeReading:
    """Strict reading of a 200 generateContent envelope (see the module
    docstring for the accepted contract)."""
    if type(body) is not bytes:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_ENVELOPE_INVALID)
    if len(body) > max_envelope_bytes:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_ENVELOPE_TOO_LARGE)
    try:
        text = body.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_ENVELOPE_NOT_UTF8)
    try:
        payload = json.loads(text, object_pairs_hook=g._pairs_hook, parse_constant=g._reject_constant,
                             parse_float=g._parse_float)
    except (ValueError, RecursionError):
        return _refusal(g.ERROR_UNKNOWN, DETAIL_ENVELOPE_MALFORMED)
    if type(payload) is not dict:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_ENVELOPE_INVALID)
    usage = usage_from_metadata(payload.get("usageMetadata"))
    feedback = payload.get("promptFeedback")
    if feedback is not None:
        if type(feedback) is not dict:
            return _refusal(g.ERROR_UNKNOWN, DETAIL_ENVELOPE_INVALID, usage)
        if feedback.get("blockReason") is not None:
            return _refusal(g.ERROR_CONTENT_BLOCKED, DETAIL_PROMPT_BLOCKED, usage)
    candidates = payload.get("candidates")
    if candidates is None or candidates == []:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_NO_CANDIDATE, usage)
    if type(candidates) is not list:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_ENVELOPE_INVALID, usage)
    if len(candidates) != 1:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_CANDIDATES_AMBIGUOUS, usage)
    candidate = candidates[0]
    if type(candidate) is not dict:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_ENVELOPE_INVALID, usage)
    finish = candidate.get("finishReason")
    if finish is None:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_FINISH_REASON_MISSING, usage)
    if wof._one_of(finish, SAFETY_FINISH_REASONS):
        return _refusal(g.ERROR_CONTENT_BLOCKED, DETAIL_CANDIDATE_SAFETY, usage)
    if finish == FINISH_MAX_TOKENS:
        # The partial text is never handed on: the engine reports TRUNCATED.
        return EnvelopeReading(response=g.TransportResponse(body_text="", usage=usage, truncated=True),
                               error_code=None, detail=DETAIL_OUTPUT_TRUNCATED, usage=usage)
    if finish != FINISH_STOP:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_FINISH_REASON_UNSUPPORTED, usage)
    content = candidate.get("content")
    if type(content) is not dict or content.get("role", "model") != "model":
        return _refusal(g.ERROR_UNKNOWN, DETAIL_CONTENT_INVALID, usage)
    parts = content.get("parts")
    if type(parts) is not list or not parts:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_CONTENT_INVALID, usage)
    if len(parts) != 1:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_PARTS_AMBIGUOUS, usage)
    part = parts[0]
    if type(part) is not dict or set(part) != {"text"} or type(part["text"]) is not str:
        return _refusal(g.ERROR_UNKNOWN, DETAIL_PART_UNSUPPORTED, usage)
    return EnvelopeReading(response=g.TransportResponse(body_text=part["text"], usage=usage), error_code=None,
                           detail=None, usage=usage)


def _classify_status(status: int) -> tuple:
    if 300 <= status < 400:
        return g.ERROR_UNKNOWN, DETAIL_REDIRECT_REFUSED
    if status == 400:
        return g.ERROR_INVALID_REQUEST, DETAIL_HTTP_BAD_REQUEST
    if status in (401, 403):
        return g.ERROR_AUTH_FAILED, DETAIL_HTTP_AUTH
    if status == 404:
        return g.ERROR_INVALID_REQUEST, DETAIL_MODEL_NOT_FOUND
    if status in (408, 504):
        return g.ERROR_TIMEOUT, DETAIL_HTTP_TIMEOUT
    if status == 429:
        return g.ERROR_QUOTA_EXHAUSTED, DETAIL_HTTP_RESOURCE_EXHAUSTED
    if status in (500, 502, 503):
        return g.ERROR_UNAVAILABLE, DETAIL_HTTP_UNAVAILABLE
    return g.ERROR_UNKNOWN, DETAIL_HTTP_STATUS_UNEXPECTED


# ---------------------------------------------------------------------------
# Transport (WOF-03A InferenceTransport)
# ---------------------------------------------------------------------------

def _call_refusal(call) -> Optional[str]:
    if type(call) is not g.TransportCall:
        return DETAIL_CALL_INVALID
    if call.attempt != 1:
        return DETAIL_RETRY_ATTEMPT_REFUSED
    if call.provider_id != g.GEMINI_PROVIDER_ID:
        return DETAIL_CALL_INVALID
    if not isinstance(call.model_id, str) or _MODEL_RE.fullmatch(call.model_id) is None:
        return DETAIL_MODEL_NOT_ALLOWED
    if not (g._bounded(call.timeout_seconds, 1, MAX_TIMEOUT_SECONDS)
            and g._bounded(call.max_output_tokens, 1, wu.MAX_TOKENS)
            and g._bounded(call.max_response_bytes, 1, g.MAX_RESPONSE_BYTES_LIMIT)):
        return DETAIL_CALL_INVALID
    if type(call.prompt_text) is not str:
        return DETAIL_PAYLOAD_INVALID
    try:
        digest = hashlib.sha256(call.prompt_text.encode("utf-8")).hexdigest()
    except UnicodeEncodeError:
        return DETAIL_PAYLOAD_INVALID
    if digest != call.prompt_sha256:
        return DETAIL_PAYLOAD_INVALID
    return None


class GeminiApiTransport:
    """WOF-03A `InferenceTransport` for generateContent over an injected
    `HttpExchange`. Single-shot: a second `complete` is refused without any
    exchange, so no retry, fallback or duplicate call can happen here."""

    transport_kind = TRANSPORT_KIND_GEMINI_API
    # Socket timeouts are not a hard wall clock (see module docstring).
    enforces_timeout = False

    def __init__(self, exchange, credential: ApiCredential):
        if not callable(getattr(exchange, "send", None)):
            raise TypeError("exchange must provide send(HttpRequest)")
        if type(credential) is not ApiCredential:
            raise TypeError("credential must be an ApiCredential")
        self._exchange = exchange
        self._credential = credential
        self._complete_calls = 0
        self._http_requests = 0
        self._last_detail = None

    def __repr__(self) -> str:
        return (f"GeminiApiTransport(exchange={type(self._exchange).__name__}, credential=<redacted>, "
                f"complete_calls={self._complete_calls}, http_requests={self._http_requests})")

    def __reduce__(self):
        raise TypeError("GeminiApiTransport cannot be serialized or copied")

    @property
    def exchange(self):
        return self._exchange

    @property
    def live(self) -> bool:
        return getattr(self._exchange, "live", True) is not False

    @property
    def complete_calls(self) -> int:
        return self._complete_calls

    @property
    def http_requests(self) -> int:
        return self._http_requests

    @property
    def last_detail(self) -> Optional[str]:
        return self._last_detail

    def _error(self, code: str, detail: str, *, usage=None, latency=None) -> g.TransportError:
        self._last_detail = detail
        return g.TransportError(code, usage=usage, declared_latency_ms=latency)

    def complete(self, call: g.TransportCall) -> g.TransportResponse:
        self._complete_calls += 1
        self._last_detail = None
        if self._complete_calls > 1:
            raise self._error(g.ERROR_UNKNOWN, DETAIL_DUPLICATE_CALL_REFUSED)
        refusal = _call_refusal(call)
        if refusal is not None:
            raise self._error(g.ERROR_INVALID_REQUEST, refusal)
        try:
            request = build_generate_content_request(call, self._credential)
        except ValueError:
            raise self._error(g.ERROR_INVALID_REQUEST, DETAIL_PAYLOAD_INVALID) from None
        if self._credential._found_in(request.body):
            raise self._error(g.ERROR_INVALID_REQUEST, DETAIL_CREDENTIAL_IN_PAYLOAD)
        self._http_requests += 1
        failure, result = None, None
        try:
            result = self._exchange.send(request)
        except ExchangeError as exc:
            failure = exc.code
        except Exception:  # noqa: BLE001 - an exchange fault never escapes and its text is never kept
            failure = EXCHANGE_UNEXPECTED
        if failure is not None:
            raise self._error(_EXCHANGE_TO_TRANSPORT[failure], "EXCHANGE_" + failure)
        if type(result) is not HttpResult or type(result.status) is not int or type(result.body) is not bytes:
            raise self._error(g.ERROR_UNKNOWN, DETAIL_EXCHANGE_RESULT_INVALID)
        latency = result.elapsed_ms if g._bounded(result.elapsed_ms, 0, wu.MAX_DURATION_MS) else None
        if result.status != 200:
            code, detail = _classify_status(result.status)
            raise self._error(code, detail, latency=latency)
        reading = interpret_envelope(result.body, request.max_response_bytes)
        if reading.error_code is not None:
            raise self._error(reading.error_code, reading.detail, usage=reading.usage, latency=latency)
        self._last_detail = reading.detail
        return dataclasses.replace(reading.response, declared_latency_ms=latency)


# ---------------------------------------------------------------------------
# Governance inputs and outputs
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class InferenceAuthorization:
    """Host-specific authorization of ONE inference request. Every binding
    must match exactly; `granted` must be True. There is no default."""

    authorization_id: str
    request_id: str
    operation: str
    model_id: str
    destination: str
    package_digest: str
    budget_request_fingerprint: str
    max_output_tokens: int
    max_context_bytes: int
    timeout_seconds: int
    granted: bool
    schema: str = AUTHORIZATION_SCHEMA


@dataclass(frozen=True)
class HostDecision:
    """Typed decision for the host. `host_may_retry` is advice only."""

    category: str
    transport_error_code: Optional[str]
    transport_detail: Optional[str]
    host_may_retry: bool
    automatic_retry: bool = field(default=False, init=False)
    fallback_attempted: bool = field(default=False, init=False)
    duplicate_call_made: bool = field(default=False, init=False)


@dataclass(frozen=True)
class GovernedOutcome:
    status: str
    decision: HostDecision
    findings: tuple
    inference: Optional[g.InferenceOutcome]
    http_requests: int
    authorization_id: Optional[str]
    package_digest: Optional[str]
    projection_sha256: Optional[str]
    budget_request_fingerprint: Optional[str]
    usage_status: str
    usage_gaps: tuple
    billing_status: str
    live_exchange: bool
    marker: str = field(default=MARKER, init=False)
    authorizes_execution: bool = field(default=False, init=False)
    certified: bool = field(default=False, init=False)
    persisted: bool = field(default=False, init=False)


def _gf(code: str, field_name: Optional[str]) -> g.InferenceFinding:
    return g.InferenceFinding(SOURCE_GOVERNANCE, code, field_name)


def _is_digest(value) -> bool:
    return isinstance(value, str) and wof._DIGEST_RE.fullmatch(value) is not None


def _valid_model(value) -> bool:
    return isinstance(value, str) and _MODEL_RE.fullmatch(value) is not None and g._valid_model_label(value)


# ---------------------------------------------------------------------------
# Preflight (no transport call on any finding)
# ---------------------------------------------------------------------------

def _transport_findings(transport) -> list:
    if type(transport) is not GeminiApiTransport:
        return [_gf("TRANSPORT_NOT_GOVERNED", "transport")]
    out = []
    if transport.complete_calls != 0:
        out.append(_gf("TRANSPORT_ALREADY_USED", "transport"))
    if transport.live and LIVE_HTTPS_ENABLED is not True:
        out.append(_gf("LIVE_TRANSPORT_DISABLED", "transport.exchange"))
    return out


def _policy_findings(policy) -> list:
    if type(policy) is not g.InferencePolicy:
        return [_gf("INFERENCE_POLICY_INVALID", "policy")]
    out = []
    if policy.max_attempts != 1:
        out.append(_gf("AUTOMATIC_RETRY_REFUSED", "policy.max_attempts"))
    if not g._bounded(policy.timeout_seconds, 1, MAX_TIMEOUT_SECONDS):
        out.append(_gf("TIMEOUT_REQUIRED", "policy.timeout_seconds"))
    if not g._bounded(policy.max_output_tokens, 1, wu.MAX_TOKENS):
        out.append(_gf("OUTPUT_LIMIT_REQUIRED", "policy.max_output_tokens"))
    return out


def _request_findings(request, package) -> list:
    if type(request) is not g.InferenceRequest:
        return [_gf("REQUEST_INVALID", "request")]
    out = []
    if request.context != ():
        out.append(_gf("RAW_CONTEXT_REFUSED", "request.context"))
    target = request.target
    if type(target) is not g.InferenceTarget or target.provider_id != g.GEMINI_PROVIDER_ID:
        out.append(_gf("TARGET_INVALID", "request.target"))
    elif not _valid_model(target.model_id):
        out.append(_gf("MODEL_NOT_ALLOWED", "request.target.model_id"))
    if type(package) is ctx.ContextPackage and package.status in (ctx.PACKAGE_READY, ctx.PACKAGE_PARTIAL):
        if request.objective_id != package.objective_id or request.baseline_sha != package.baseline_sha:
            out.append(_gf("EXPORT_FOREIGN_PACKAGE", "package"))
    return out


def _projected_context(package, projection_policy, findings: list) -> tuple:
    """(projection, context items) through the REAL WOF-02A projection."""
    try:
        projection = ctx.project_for_external_inference(package, projection_policy)
    except wof.WofAuthorityError:
        findings.append(_gf("EXPORT_NOT_AUTHORIZED", "projection_policy"))
        return None, ()
    except wof.WofError:
        findings.append(_gf("EXPORT_INVALID", "package"))
        return None, ()
    except Exception:  # noqa: BLE001 - a malformed input never escapes
        findings.append(_gf("EXPORT_INVALID", "package"))
        return None, ()
    if projection.destination != GEMINI_DESTINATION:
        findings.append(_gf("EXPORT_DESTINATION_MISMATCH", "projection_policy.destination"))
    entries = {(e.kind, e.path): e for e in package.entries}
    items = []
    for kind, path, included_sha in projection.included:
        entry = entries.get((kind, path))
        if entry is None or entry.included_sha256 != included_sha or not isinstance(entry.text, str):
            findings.append(_gf("EXPORT_INVALID", "package"))
            continue
        if entry.status != ctx.ENTRY_COMPLETE:
            findings.append(_gf("EXPORT_TRUNCATED_REFUSED", "projection_policy.include_truncated"))
            continue
        items.append(g.ContextItem(ref=path, kind=_CONTEXT_KIND_BY_PACKAGE_KIND[kind], content=entry.text))
    return projection, tuple(items)


def _budget_findings(budget, policy, policy_ok: bool) -> tuple:
    """(findings, request fingerprint or None) from the REAL FCP-10B-02."""
    evaluation = bg.evaluate_budget(budget)
    out = []
    if evaluation.verdict != bg.READY:
        out.append(_gf("BUDGET_NOT_READY", "budget"))
        return out, evaluation.request_fingerprint
    reservation = budget.reservation
    if type(reservation) is not qc.AdvisoryReservation:
        out.append(_gf("BUDGET_RESERVATION_MISSING", "budget.reservation"))
        return out, evaluation.request_fingerprint
    if reservation.provider_id != g.GEMINI_PROVIDER_ID:
        out.append(_gf("BUDGET_RESERVATION_FOREIGN", "budget.reservation.provider_id"))
    reserved_output = dict(reservation.amounts).get(qc.UNIT_OUTPUT_TOKENS)
    if policy_ok and (reserved_output is None or reserved_output < policy.max_output_tokens):
        out.append(_gf("BUDGET_RESERVATION_INSUFFICIENT", "budget.reservation.amounts"))
    if not any(a.reservation_in_scope and a.reserved is not None for a in evaluation.accounts):
        out.append(_gf("BUDGET_NOT_BINDING", "budget.policy.limits"))
    return out, evaluation.request_fingerprint


def _authorization_findings(auth, request, policy, policy_ok: bool, package, projection_policy,
                            budget_fingerprint, context_bytes: int) -> list:
    if type(auth) is not InferenceAuthorization:
        return [_gf("AUTHORIZATION_MISSING", "authorization")]
    out = []
    if auth.schema != AUTHORIZATION_SCHEMA:
        out.append(_gf("AUTHORIZATION_INVALID", "authorization.schema"))
    if auth.granted is not True:
        out.append(_gf("AUTHORIZATION_NOT_GRANTED", "authorization.granted"))
    if not wu._valid_execution_id(auth.authorization_id):
        out.append(_gf("AUTHORIZATION_INVALID", "authorization.authorization_id"))
    limits_ok = True
    for name, high in (("max_output_tokens", wu.MAX_TOKENS), ("max_context_bytes", ctx.HARD_MAX_TOTAL_BYTES),
                       ("timeout_seconds", MAX_TIMEOUT_SECONDS)):
        if not g._bounded(getattr(auth, name), 1, high):
            out.append(_gf("AUTHORIZATION_INVALID", "authorization." + name))
            limits_ok = False
    if type(request) is g.InferenceRequest:
        if auth.request_id != request.request_id:
            out.append(_gf("AUTHORIZATION_REQUEST_MISMATCH", "authorization.request_id"))
        if auth.operation != request.operation:
            out.append(_gf("AUTHORIZATION_REQUEST_MISMATCH", "authorization.operation"))
        target = request.target
        if not _valid_model(auth.model_id):
            out.append(_gf("MODEL_NOT_ALLOWED", "authorization.model_id"))
        elif type(target) is not g.InferenceTarget or auth.model_id != target.model_id:
            out.append(_gf("AUTHORIZATION_MODEL_MISMATCH", "authorization.model_id"))
    if auth.destination != GEMINI_DESTINATION or (
            type(projection_policy) is ctx.ExternalProjectionPolicy and projection_policy.destination != auth.destination):
        out.append(_gf("AUTHORIZATION_DESTINATION_MISMATCH", "authorization.destination"))
    if not _is_digest(auth.package_digest) or auth.package_digest != getattr(package, "package_digest", None):
        out.append(_gf("AUTHORIZATION_PACKAGE_MISMATCH", "authorization.package_digest"))
    if not _is_digest(auth.budget_request_fingerprint) or auth.budget_request_fingerprint != budget_fingerprint:
        out.append(_gf("AUTHORIZATION_BUDGET_MISMATCH", "authorization.budget_request_fingerprint"))
    if limits_ok:
        if policy_ok and policy.max_output_tokens > auth.max_output_tokens:
            out.append(_gf("POLICY_EXCEEDS_AUTHORIZATION", "policy.max_output_tokens"))
        if policy_ok and policy.timeout_seconds > auth.timeout_seconds:
            out.append(_gf("POLICY_EXCEEDS_AUTHORIZATION", "policy.timeout_seconds"))
        if context_bytes > auth.max_context_bytes:
            out.append(_gf("CONTEXT_EXCEEDS_AUTHORIZATION", "authorization.max_context_bytes"))
    return out


# ---------------------------------------------------------------------------
# Governed inference
# ---------------------------------------------------------------------------

def _transport_error_code(outcome: g.InferenceOutcome) -> Optional[str]:
    for finding in reversed(outcome.findings):
        if (finding.source == g.SOURCE_TRANSPORT and finding.code in ("TRANSPORT_TRANSIENT", "TRANSPORT_PERMANENT")
                and isinstance(finding.field, str) and "@" in finding.field):
            code = finding.field.split("@", 1)[0]
            if code in g.TRANSPORT_ERROR_KINDS:
                return code
    return None


def _decision(outcome: g.InferenceOutcome, transport: GeminiApiTransport) -> HostDecision:
    detail = transport.last_detail
    if outcome.inference_status == g.INFERENCE_REQUEST_REJECTED:
        return HostDecision(DECISION_BLOCKED, None, None, False)
    if outcome.inference_status == g.INFERENCE_COMPLETED:
        category = DECISION_COMPLETED if outcome.output_status == g.OUTPUT_SCHEMA_VALID else DECISION_OUTPUT_REJECTED
        return HostDecision(category, None, detail, False)
    code = _transport_error_code(outcome)
    category = _DECISION_BY_ERROR.get(code, DECISION_PERMANENT)
    return HostDecision(category, code, detail, category in _HOST_MAY_RETRY)


def _usage_gaps(receipts) -> tuple:
    return tuple(wu.project_budget_quantities(r, token_source=wu.TOKEN_SOURCE_PROVIDER_AGGREGATE).gaps
                 for r in receipts)


def run_governed_inference(request, policy, *, authorization=None, package=None, projection_policy=None,
                           budget=None, transport=None, clock=None) -> GovernedOutcome:
    """Governance preflight, then at most ONE call through the real WOF-03A
    engine and the single-shot transport. Never raises on bad input."""
    findings = _transport_findings(transport)
    policy_findings = _policy_findings(policy)
    findings += policy_findings
    policy_ok = not policy_findings
    findings += _request_findings(request, package)
    projection, items = _projected_context(package, projection_policy, findings)
    context_bytes = sum(len(item.content.encode("utf-8")) for item in items)
    budget_findings, budget_fingerprint = _budget_findings(budget, policy, policy_ok)
    findings += budget_findings
    findings += _authorization_findings(authorization, request, policy, policy_ok, package, projection_policy,
                                        budget_fingerprint, context_bytes)
    findings = g._dedupe(findings)
    common = dict(
        authorization_id=authorization.authorization_id
        if type(authorization) is InferenceAuthorization and wu._valid_execution_id(authorization.authorization_id)
        else None,
        package_digest=None if projection is None else projection.package_digest,
        projection_sha256=None if projection is None else projection.text_sha256,
        budget_request_fingerprint=budget_fingerprint,
        live_exchange=type(transport) is GeminiApiTransport and transport.live,
    )
    if findings:
        return GovernedOutcome(
            status=STATUS_BLOCKED, decision=HostDecision(DECISION_BLOCKED, None, None, False),
            findings=tuple(findings), inference=None, http_requests=0, usage_status=g.USAGE_NOT_APPLICABLE,
            usage_gaps=(), billing_status=BILLING_NOT_APPLICABLE, **common,
        )

    governed_request = dataclasses.replace(request, context=items)
    outcome = g.run_inference(governed_request, policy, transport, provider_id=g.GEMINI_PROVIDER_ID, clock=clock)
    sent = transport.http_requests
    if outcome.transport_calls == 0:
        status = STATUS_BLOCKED
    else:
        status = STATUS_SENT if sent else STATUS_NOT_SENT
    return GovernedOutcome(
        status=status, decision=_decision(outcome, transport), findings=(), inference=outcome,
        http_requests=sent, usage_status=outcome.usage_status, usage_gaps=_usage_gaps(outcome.usage_receipts),
        billing_status=BILLING_UNKNOWN_NOT_CLAIMED if sent else BILLING_NOT_APPLICABLE, **common,
    )


def governed_observation(outcome: GovernedOutcome) -> dict:
    """Sanitized data only: no credential, prompt, context or raw answer."""
    if type(outcome) is not GovernedOutcome:
        raise TypeError("governed_observation accepts only a GovernedOutcome")
    decision = outcome.decision
    return {
        "schema": OBSERVATION_SCHEMA,
        "status": outcome.status,
        "decision": {
            "category": decision.category, "transport_error_code": decision.transport_error_code,
            "transport_detail": decision.transport_detail, "host_may_retry": decision.host_may_retry,
            "automatic_retry": False, "fallback_attempted": False, "duplicate_call_made": False,
        },
        "findings": [[f.source, f.code, f.field] for f in outcome.findings],
        "http_requests": outcome.http_requests,
        "authorization_id": outcome.authorization_id,
        "package_digest": outcome.package_digest,
        "projection_sha256": outcome.projection_sha256,
        "budget_request_fingerprint": outcome.budget_request_fingerprint,
        "usage_status": outcome.usage_status,
        "usage_gaps": [list(gaps) for gaps in outcome.usage_gaps],
        "billing_status": outcome.billing_status,
        "live_exchange": outcome.live_exchange,
        "inference": None if outcome.inference is None else g.observation(outcome.inference),
        "marker": MARKER,
        "authorizes_execution": False,
        "certified": False,
        "persisted": False,
    }


def canonical_governed_observation_json(outcome: GovernedOutcome) -> str:
    return g._canonical(governed_observation(outcome))


# ---------------------------------------------------------------------------
# Recorded envelopes (fixtures, not real Gemini output)
# ---------------------------------------------------------------------------

def generate_content_envelope(texts=("",), *, finish_reason=FINISH_STOP, usage_metadata=None,
                              block_reason=None) -> bytes:
    """A hand-written generateContent envelope with one candidate per text."""
    payload = {}
    if texts is not None:
        payload["candidates"] = [
            {"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": finish_reason, "index": i}
            for i, text in enumerate(texts)
        ]
    if block_reason is not None:
        payload["promptFeedback"] = {"blockReason": block_reason}
    if usage_metadata is not None:
        payload["usageMetadata"] = dict(usage_metadata)
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


_STATUS_FOR_ERROR = {
    g.ERROR_RATE_LIMITED: 429, g.ERROR_QUOTA_EXHAUSTED: 429, g.ERROR_UNAVAILABLE: 503, g.ERROR_AUTH_FAILED: 403,
    g.ERROR_INVALID_REQUEST: 400,
}


def recorded_step(step):
    """A WOF-03A scripted step as the recorded HTTP exchange step that
    produces it through this transport."""
    if isinstance(step, g.TransportError):
        if step.code == g.ERROR_TIMEOUT:
            return ExchangeError(EXCHANGE_TIMEOUT)
        if step.code == g.ERROR_CONTENT_BLOCKED:
            return HttpResult(status=200, body=generate_content_envelope(None, block_reason="SAFETY"))
        return HttpResult(status=_STATUS_FOR_ERROR.get(step.code, 418))
    usage = None
    if step.usage is not None:
        usage = {k: v for k, v in (("promptTokenCount", step.usage.input_tokens),
                                   ("candidatesTokenCount", step.usage.output_tokens),
                                   ("cachedContentTokenCount", step.usage.cache_read_input_tokens)) if v is not None}
    finish = FINISH_MAX_TOKENS if step.truncated else FINISH_STOP
    return HttpResult(status=200, body=generate_content_envelope((step.body_text,), finish_reason=finish,
                                                                 usage_metadata=usage))


# ---------------------------------------------------------------------------
# Synthetic governance inputs (host-built, for the offline benchmark)
# ---------------------------------------------------------------------------

SYNTHETIC_PROJECT_ID = "fabric-wof-bench"
SYNTHETIC_AS_OF_UTC = "2026-12-01T08:00:00Z"
_SYNTHETIC_PACKAGE_KIND = {
    g.CONTEXT_SOURCE_EXCERPT: None, g.CONTEXT_CONTRACT_SUMMARY: ctx.KIND_NORMATIVE,
    g.CONTEXT_HOST_NOTE: ctx.KIND_EVIDENCE,
}


def synthetic_context_package(*, objective_id: str, request_id: str, baseline_sha: str, items) -> tuple:
    """(package, projection policy) assembled by the REAL WOF-02A engine from
    host items. Notes and summaries are host-pinned; excerpts are CODE/TEST."""
    refs, blobs = [], {}
    for item in items:
        data = item.content.encode("utf-8")
        kind = _SYNTHETIC_PACKAGE_KIND[item.kind] or ctx.classify_repository_ref(item.ref)
        pin = hashlib.sha256(data).hexdigest() if kind in (ctx.KIND_NORMATIVE, ctx.KIND_EVIDENCE) else None
        refs.append(ctx.ContextRef(path=item.ref, kind=kind, max_bytes=65_536, expected_sha256=pin))
        blobs[(baseline_sha, item.ref)] = data
    prefixes = tuple(sorted({item.ref.split("/", 1)[0] for item in items}))
    request = ctx.ContextRequest(
        objective_id=objective_id, request_id=f"ctx-{request_id}", project_id=SYNTHETIC_PROJECT_ID,
        baseline_sha=baseline_sha, allowed_prefixes=prefixes, refs=tuple(refs), max_total_bytes=262_144,
    )
    package = ctx.assemble_context(request, ctx.InMemoryContentSource(blobs))
    kinds = tuple(k for k in ctx.KINDS if any(r.kind == k for r in refs))
    projection_policy = ctx.ExternalProjectionPolicy(
        allow_external=True, destination=GEMINI_DESTINATION, package_digest=package.package_digest,
        allowed_kinds=kinds, max_total_bytes=65_536,
    )
    return package, projection_policy


def synthetic_budget(*, reserved_output_tokens: int) -> bg.BudgetRequest:
    """A READY budget: one prior gemini execution with an observed receipt
    and a reservation for the next one. Token limits only: no tariff."""
    window = qc.QuotaWindow(qc.WINDOW_ROLLING, 86_400)
    limit = qc.QuotaLimit(limit_id="gemini-out-day", scope=qc.SCOPE_PROVIDER, unit=qc.UNIT_OUTPUT_TOKENS,
                          maximum=100_000, window=window, provider_id=g.GEMINI_PROVIDER_ID)
    policy = bg.BudgetPolicy(policy_id="gemini-bench-pol", currency="EUR", granularity=Decimal("0.01"),
                             limits=(limit,))
    execution = bg.BudgetExecution(execution_id="gemini-prior", provider_id=g.GEMINI_PROVIDER_ID,
                                   incurred_at_utc="2026-12-01T07:00:00Z")
    receipt = bg.UsageReceipt(
        receipt_id="gemini-prior-r", execution_id="gemini-prior", basis=bg.BASIS_OBSERVED,
        reliability=qc.RELIABILITY_CALLER_OBSERVED, recorded_at_utc="2026-12-01T07:05:00Z",
        quantities=(bg.UsageQuantity(qc.UNIT_OUTPUT_TOKENS, 500, 500),),
    )
    reservation = qc.AdvisoryReservation(reservation_id="gemini-next", provider_id=g.GEMINI_PROVIDER_ID,
                                         amounts=((qc.UNIT_OUTPUT_TOKENS, reserved_output_tokens),))
    return bg.BudgetRequest(request_id="gemini-bench-budget", as_of_utc=SYNTHETIC_AS_OF_UTC, policy=policy,
                            executions=(execution,), receipts=(receipt,), reservation=reservation)


def synthetic_authorization(request: g.InferenceRequest, policy: g.InferencePolicy, package, budget,
                            **overrides) -> InferenceAuthorization:
    fields = dict(
        authorization_id=f"auth-{request.request_id}", request_id=request.request_id, operation=request.operation,
        model_id=request.target.model_id, destination=GEMINI_DESTINATION, package_digest=package.package_digest,
        budget_request_fingerprint=bg.request_fingerprint(budget), max_output_tokens=policy.max_output_tokens,
        max_context_bytes=65_536, timeout_seconds=policy.timeout_seconds, granted=True,
    )
    fields.update(overrides)
    return InferenceAuthorization(**fields)


def governed_policy() -> g.InferencePolicy:
    """The WOF-03A synthetic policy without automatic retry."""
    return dataclasses.replace(g.synthetic_inference_policy(), max_attempts=1)


# ---------------------------------------------------------------------------
# Transport benchmark (offline, recorded HTTP)
# ---------------------------------------------------------------------------

_DEFAULT_EXCERPT = g.ContextItem("src/feature.py", g.CONTEXT_SOURCE_EXCERPT, "def parse(value):\n    return value")
_BENCHMARK_CREDENTIAL_TEXT = "offline-benchmark-not-a-key"


@dataclass(frozen=True)
class TransportBenchmarkCase:
    case_id: str
    category: str
    comparable: bool
    matched: Optional[bool]
    mismatches: tuple
    outcome: GovernedOutcome


@dataclass(frozen=True)
class TransportBenchmarkReport:
    cases: tuple
    comparable: g.Ratio
    expectation_match: g.Ratio
    schema_valid: g.Ratio
    contract_valid: g.Ratio
    decisions: tuple
    http_requests_total: int
    usage_known_receipts: g.Ratio
    usage_partial_receipts: g.Ratio
    usage_unknown_receipts: g.Ratio
    latency_known_attempts: g.Ratio
    transport_kind: str = field(default=EXCHANGE_KIND_RECORDED, init=False)
    measures_real_provider_quality: bool = field(default=False, init=False)
    measures_real_latency: bool = field(default=False, init=False)
    measures_real_cost: bool = field(default=False, init=False)
    cost_reported: bool = field(default=False, init=False)


def _benchmark_case(case: g.BenchmarkCase, policy: g.InferencePolicy, credential: ApiCredential,
                    clock) -> TransportBenchmarkCase:
    request = case.request
    items = request.context or (_DEFAULT_EXCERPT,)
    package, projection_policy = synthetic_context_package(
        objective_id=request.objective_id, request_id=request.request_id, baseline_sha=request.baseline_sha,
        items=items,
    )
    budget = synthetic_budget(reserved_output_tokens=policy.max_output_tokens)
    authorization = synthetic_authorization(request, policy, package, budget)
    transport = GeminiApiTransport(RecordedExchange(recorded_step(s) for s in case.script[:1]), credential)
    outcome = run_governed_inference(
        dataclasses.replace(request, context=()), policy, authorization=authorization, package=package,
        projection_policy=projection_policy, budget=budget, transport=transport, clock=clock,
    )
    comparable = len(case.script) == 1 and case.expectation.attempts in (None, 1)
    if not comparable:
        return TransportBenchmarkCase(case.case_id, case.category, False, None, (), outcome)
    if outcome.inference is None:
        mismatches = ("blocked",)
    else:
        mismatches = g._mismatches(outcome.inference, case.expectation)
    return TransportBenchmarkCase(case.case_id, case.category, True, not mismatches, mismatches, outcome)


def run_transport_benchmark(*, worktree: str, baseline_sha: str, model_id: str, clock_factory=None):
    """Replays the WOF-03A synthetic suite through the governed path, the
    real engine and `GeminiApiTransport` over a `RecordedExchange`."""
    policy = governed_policy()
    credential = ApiCredential(_BENCHMARK_CREDENTIAL_TEXT)
    suite = g.build_synthetic_suite(worktree=worktree, baseline_sha=baseline_sha, model_id=model_id)
    results = []
    for case in suite:
        clock = clock_factory() if clock_factory is not None else None
        results.append(_benchmark_case(case, policy, credential, clock))
    inferences = [r.outcome.inference for r in results if r.outcome.inference is not None]
    with_response = [o for o in inferences if o.output_status != g.OUTPUT_NOT_AVAILABLE]
    evaluated = [o for o in inferences if o.draft_status in (g.DRAFT_VALID, g.DRAFT_INVALID, g.DRAFT_AUTHORITY_BLOCKED)]
    comparable = [r for r in results if r.comparable]
    receipts = [rec for o in inferences for rec in o.usage_receipts]
    known = [r for r in receipts if r.tokens.input_tokens is not None and r.tokens.output_tokens is not None]
    unknown = [r for r in receipts if r.tokens.all_unknown]
    latencies = [v for o in inferences for v in o.declared_latency_ms]
    counts = {}
    for r in results:
        counts[r.outcome.decision.category] = counts.get(r.outcome.decision.category, 0) + 1
    return TransportBenchmarkReport(
        cases=tuple(results),
        comparable=g.Ratio(len(comparable), len(results)),
        expectation_match=g.Ratio(sum(1 for r in comparable if r.matched), len(comparable)),
        schema_valid=g.Ratio(sum(1 for o in with_response if o.output_status == g.OUTPUT_SCHEMA_VALID),
                             len(with_response)),
        contract_valid=g.Ratio(sum(1 for o in evaluated if o.draft_status == g.DRAFT_VALID), len(evaluated)),
        decisions=tuple(sorted(counts.items())),
        http_requests_total=sum(r.outcome.http_requests for r in results),
        usage_known_receipts=g.Ratio(len(known), len(receipts)),
        usage_partial_receipts=g.Ratio(len(receipts) - len(known) - len(unknown), len(receipts)),
        usage_unknown_receipts=g.Ratio(len(unknown), len(receipts)),
        latency_known_attempts=g.Ratio(sum(1 for v in latencies if v is not None), len(latencies)),
    )


def transport_benchmark_dict(report: TransportBenchmarkReport) -> dict:
    if type(report) is not TransportBenchmarkReport:
        raise TypeError("transport_benchmark_dict accepts only a TransportBenchmarkReport")
    return {
        "schema": BENCHMARK_SCHEMA,
        "cases": [
            {"case_id": r.case_id, "category": r.category, "comparable": r.comparable, "matched": r.matched,
             "mismatches": list(r.mismatches), "observation": governed_observation(r.outcome)}
            for r in report.cases
        ],
        "metrics": {
            "comparable": report.comparable.to_list(),
            "expectation_match": report.expectation_match.to_list(),
            "schema_valid": report.schema_valid.to_list(),
            "contract_valid": report.contract_valid.to_list(),
            "decisions": [list(item) for item in report.decisions],
            "http_requests_total": report.http_requests_total,
            "usage_known_receipts": report.usage_known_receipts.to_list(),
            "usage_partial_receipts": report.usage_partial_receipts.to_list(),
            "usage_unknown_receipts": report.usage_unknown_receipts.to_list(),
            "latency_known_attempts": report.latency_known_attempts.to_list(),
        },
        "transport_kind": report.transport_kind,
        "measures_real_provider_quality": False,
        "measures_real_latency": False,
        "measures_real_cost": False,
        "cost_reported": False,
    }


def canonical_transport_benchmark_json(report: TransportBenchmarkReport) -> str:
    return g._canonical(transport_benchmark_dict(report))
