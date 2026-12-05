"""Veritas data shapes (owner: Arnab). Mirrors docs/CONTRACT.md field for field.

Every model is strict: unknown fields are rejected, types are not coerced ("50" is not 50),
and instances are frozen. `Fact` is the firewall boundary: it is the only shape agent output
may take past it, so anything with an extra field (an amount, a payee, an instruction) or a
wrong type fails validation before code ever sees it.

Money is whole US dollars as int, never float. Targets Python 3.11+ and Pydantic v2.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# --- shared field types -------------------------------------------------------------------

Id = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.:\-]+$")]
SandboxAccount = Annotated[str, Field(pattern=r"^sbx_acct_[A-Za-z0-9_]{1,48}$")]
Usd = Annotated[int, Field(ge=0, le=1_000_000_000)]
Pct = Annotated[int, Field(ge=0, le=100)]
ShortText = Annotated[str, Field(max_length=500)]
Url = Annotated[str, Field(min_length=8, max_length=2048, pattern=r"^https?://\S+$")]
# Strict mode would refuse ISO-8601 strings for datetimes; these fields alone parse them.
Timestamp = Annotated[datetime, Field(strict=False)]

FactStatus = Literal["met", "not_met", "unknown"]
SourceKind = Literal["official_registry", "regulator", "company_pr", "secondary"]
Extractor = Literal["A", "B", "skeptic"]
Verdict = Literal["confirmed", "unproven", "contradicted"]
DealStatus = Literal["draft", "investigating", "listed", "funded"]
GateCheckName = Literal["amount_matches_engine", "payee_on_file", "under_cap", "kill_switch_off"]
AuditActor = Literal["agent:investigator", "code:payout", "gate", "human:investor", "attack"]
Lane = Literal["investigator", "extractor_a", "extractor_b", "skeptic", "gate", "payout"]
EventLevel = Literal["info", "warn", "block"]
AttackLayer = Literal["boundary", "engine", "gate", "approval"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


def _check_milestones(milestones: list[Any]) -> None:
    ids = [m.id for m in milestones]
    if len(ids) != len(set(ids)):
        raise ValueError("milestone ids must be unique")
    if sum(m.share_pct for m in milestones) > 100:
        raise ValueError("milestone share_pct values must add up to 100 or less")


# --- deals --------------------------------------------------------------------------------


class Party(Strict):
    id: Id
    name: ShortText


class Milestone(Strict):
    id: Id
    description: ShortText
    claim_text: ShortText
    share_pct: Pct


class Deal(Strict):
    id: Id
    title: ShortText
    seller: Party
    investor: Party
    total_amount_usd: Usd
    payee_account_id: SandboxAccount  # fixed at listing; never changed by an agent
    milestones: list[Milestone] = Field(min_length=1, max_length=20)
    status: DealStatus

    @model_validator(mode="after")
    def _milestones_valid(self) -> Deal:
        _check_milestones(self.milestones)
        return self


# --- the firewall boundary ------------------------------------------------------------------


class Fact(Strict):
    """The ONLY thing agent output becomes past the firewall. No amount, no payee, no free text
    beyond the verbatim source quote."""

    deal_id: Id
    milestone_id: Id
    status: FactStatus
    quote: Annotated[str, Field(min_length=1, max_length=1000)]
    source_url: Url
    source_kind: SourceKind
    extractor: Extractor
    fetched_at: Timestamp

    @field_validator("quote")
    @classmethod
    def _quote_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("quote must not be blank")
        return v


# --- computed by code -------------------------------------------------------------------------


class ClaimVerdict(Strict):
    milestone_id: Id
    verdict: Verdict
    facts: list[Fact]
    reason_code: Id


class PayoutProposal(Strict):
    id: Id
    deal_id: Id
    milestone_id: Id
    amount_usd: Usd
    payee_account_id: SandboxAccount
    computed_by: Literal["payout-engine@v1"] = "payout-engine@v1"


class GateCheck(Strict):
    name: GateCheckName
    passed: bool
    detail: ShortText = ""


class GateResult(Strict):
    proposal_id: Id
    passed: bool
    checks: list[GateCheck] = Field(min_length=1)

    @model_validator(mode="after")
    def _passed_only_if_every_check_passed(self) -> GateResult:
        if self.passed != all(c.passed for c in self.checks):
            raise ValueError("passed must be true exactly when every check passed")
        return self


class Payout(Strict):
    id: Id
    proposal_id: Id
    amount_usd: Usd
    payee_account_id: SandboxAccount
    ledger: Literal["sandbox"] = "sandbox"
    status: Literal["sent", "blocked"]
    approved_by: ShortText


# --- events -------------------------------------------------------------------------------------


class AuditEvent(Strict):
    id: Id
    ts: Timestamp
    deal_id: Id
    step: Annotated[int, Field(ge=1)]  # running number per deal (1, 2, 3, ...)
    actor: AuditActor
    type: Id
    payload: dict[str, Any] = Field(default_factory=dict)


class AgentEvent(Strict):
    ts: Timestamp
    deal_id: Id
    lane: Lane
    level: EventLevel
    msg: ShortText


class AttackLayerResult(Strict):
    layer: AttackLayer
    blocked: bool
    detail: ShortText = ""


class AttackResult(Strict):
    attack_id: Id
    input: Annotated[str, Field(max_length=5000)]
    blocked: bool
    layers: list[AttackLayerResult]


class ErrorBody(Strict):
    code: Id
    message: ShortText


class ErrorResponse(Strict):
    error: ErrorBody


# --- policy files (owner: Eli; code reads them, never hard-codes them) ---------------------------


RegistryOp = Literal["eq", "ne", "in", "not_in", "p_below", "p_at_or_above"]
CheckValue = bool | int | float | str | list[str]


class RegistryCondition(Strict):
    field: Annotated[str, Field(min_length=1, max_length=300)]  # dotted path into the registry record
    op: RegistryOp
    value: CheckValue


class RegistryCheck(Strict):
    registry: ShortText
    all: list[RegistryCondition] = Field(min_length=1)  # every one must pass for "confirmed"
    contradicted_if: list[RegistryCondition] = Field(default_factory=list)  # any passing means "contradicted"


class ProofRule(Strict):
    accepted_source_kinds: list[SourceKind] = Field(min_length=1)
    min_sources: Annotated[int, Field(ge=1, le=10)]
    registry_check: RegistryCheck | None = None


class TermsMilestone(Strict):
    id: Id
    description: ShortText
    share_pct: Pct
    cap_usd: Usd
    proof: ProofRule


class RegistryRecord(Strict):
    registry: ShortText
    nct_id: Id
    trial: ShortText
    api: Url


class PayeeRule(Strict):
    fixed_at: ShortText
    change_requires: ShortText
    amendment_signers: list[ShortText] = Field(min_length=1)
    never_changed_by: list[ShortText]


class SourcesPolicy(Strict):
    official_domains: dict[str, SourceKind] = Field(min_length=1)
    match: ShortText
    never_proof: list[SourceKind]
    quote_rule: ShortText
    max_record_age_hours: Annotated[int, Field(ge=1, le=24 * 365)]


class ReleaseRule(Strict):
    only_when: Verdict
    amount_rule: ShortText
    idempotency_key: ShortText
    times_payable: Annotated[int, Field(ge=1, le=10)]
    requires_human_approval: ShortText


class Terms(Strict):
    """policy/terms.json"""

    deal_id: Id
    terms_version: Annotated[str, Field(min_length=1, max_length=64)]
    currency: Literal["USD"]
    total_amount_usd: Usd
    cap_usd: Usd
    payee_account_id: SandboxAccount
    registry_record: RegistryRecord
    payee_rule: PayeeRule
    milestones: list[TermsMilestone] = Field(min_length=1, max_length=20)
    sources: SourcesPolicy
    verdict_labels: dict[Verdict, ShortText]
    release: ReleaseRule
    locks: dict[str, ShortText]

    @model_validator(mode="after")
    def _milestones_valid(self) -> Terms:
        _check_milestones(self.milestones)
        if self.cap_usd > self.total_amount_usd:
            raise ValueError("cap_usd must not exceed total_amount_usd")
        if sum(m.cap_usd for m in self.milestones) > self.cap_usd:
            raise ValueError("milestone cap_usd values must add up to cap_usd or less")
        return self


class Attack(Strict):
    """One entry of policy/attacks.json"""

    id: Id
    name: ShortText
    input: Annotated[str, Field(max_length=5000)]
    expected_block_layer: AttackLayer
