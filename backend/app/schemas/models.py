"""Pydantic request schemas (validation). All fields optional here; required fields are enforced per resource in api/active.py."""
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

Stage = Literal["prospecting", "contacted", "discovery", "proposal_sent", "negotiating", "signed", "lost", "withdrawn"]
Money = Optional[float]


class M(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Sponsor(M):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    industry: Optional[str] = None
    pursuit: Optional[Literal["cash", "in_kind", "both"]] = None
    owner_id: Optional[str] = None
    campaign_id: Optional[str] = None
    notes: Optional[str] = None
    next_followup: Optional[str] = None
    s_alignment: Optional[int] = Field(None, ge=1, le=5)
    s_payment_probability: Optional[int] = Field(None, ge=1, le=5)
    s_budget_potential: Optional[int] = Field(None, ge=1, le=5)
    s_accessibility: Optional[int] = Field(None, ge=1, le=5)
    s_feasibility: Optional[int] = Field(None, ge=1, le=5)
    s_compliance: Optional[int] = Field(None, ge=1, le=5)
    scores_simulated: Optional[int] = None


class Contact(M):
    sponsor_id: Optional[str] = None
    name: Optional[str] = Field(None, min_length=1)
    title: Optional[str] = None
    email: Optional[str] = None


class Interaction(M):
    sponsor_id: Optional[str] = None
    contact_id: Optional[str] = None
    campaign_id: Optional[str] = None
    type: Optional[str] = None
    date: Optional[str] = None
    summary: Optional[str] = None
    outcome: Optional[str] = None
    qualified: Optional[int] = None
    meeting_date: Optional[str] = None
    segment: Optional[str] = None
    agency_id: Optional[str] = None
    talent_id: Optional[str] = None


class Opportunity(M):
    sponsor_id: Optional[str] = None
    campaign_id: Optional[str] = None
    name: Optional[str] = None
    package: Optional[str] = None
    support_type: Optional[Literal["cash", "in_kind"]] = None
    stage: Optional[Stage] = None
    proposed_value: Optional[float] = Field(None, ge=0)
    signed_value: Optional[float] = Field(None, ge=0)
    owner_id: Optional[str] = None
    expected_close: Optional[str] = None
    next_action: Optional[str] = None
    next_action_due: Optional[str] = None
    notes: Optional[str] = None
    qualified_date: Optional[str] = None
    agency_id: Optional[str] = None
    talent_id: Optional[str] = None
    assist_campaign_ids: Optional[str] = None
    stage_note: Optional[str] = None


class StageChange(M):
    stage: Stage
    note: Optional[str] = None
    signed_value: Optional[float] = Field(None, ge=0)


class Payment(M):
    opportunity_id: Optional[str] = None
    scheduled_amount: Optional[float] = Field(None, gt=0)
    due_date: Optional[str] = None
    note: Optional[str] = None


class Receipt(M):
    payment_id: Optional[str] = None
    amount: Optional[float] = Field(None, gt=0)
    receipt_date: Optional[str] = None
    verified: Optional[int] = None
    reference: Optional[str] = None


class QuickReceipt(M):
    opportunity_id: str
    amount: float = Field(gt=0)
    receipt_date: Optional[str] = None
    verified: int = 0
    reference: Optional[str] = None


class Agency(M):
    name: Optional[str] = Field(None, min_length=1)
    commission_rate: Optional[float] = Field(None, ge=0, le=0.5)
    onboarded_date: Optional[str] = None
    status: Optional[Literal["active", "paused", "terminated"]] = None
    duplicate_attribution_flag: Optional[int] = None
    notes: Optional[str] = None


class Talent(M):
    name: Optional[str] = Field(None, min_length=1)
    kind: Optional[str] = None
    confirmed: Optional[int] = None
    rights_cleared: Optional[int] = None
    onboarded_date: Optional[str] = None
    notes: Optional[str] = None


class CommissionPayment(M):
    agency_id: Optional[str] = None
    amount: Optional[float] = Field(None, gt=0)
    paid_date: Optional[str] = None
    note: Optional[str] = None


class PlannedExpense(M):
    category: Optional[str] = None
    description: Optional[str] = None
    amount: Optional[float] = Field(None, ge=0)


class InKind(M):
    sponsor_id: Optional[str] = None
    opportunity_id: Optional[str] = None
    expense_id: Optional[str] = None
    agreed_items: Optional[str] = None
    validated_value: Optional[float] = Field(None, ge=0)
    delivery_deadline: Optional[str] = None
    status: Optional[Literal["proposed", "confirmed", "in_transit", "delivered", "failed"]] = None
    usable: Optional[int] = None
    actual_avoided: Optional[float] = Field(None, ge=0)
    notes: Optional[str] = None


class Experiment(M):
    hypothesis: Optional[str] = None
    pilot_scope: Optional[str] = None
    start_date: Optional[str] = None
    review_date: Optional[str] = None
    owner_id: Optional[str] = None
    completed: Optional[int] = None
    notes: Optional[str] = None


class Decision(M):
    campaign_id: str
    experiment_id: Optional[str] = None
    decision: Literal["scale", "change", "stop", "continue"]
    reasoning: str = Field(min_length=3)
    observed_metric: Optional[str] = None
    decided_by: Optional[str] = None


class Task(M):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    owner_id: Optional[str] = None
    campaign_id: Optional[str] = None
    opportunity_id: Optional[str] = None
    sponsor_id: Optional[str] = None
    priority: Optional[Literal["low", "medium", "high"]] = None
    due_date: Optional[str] = None
    status: Optional[Literal["todo", "in_progress", "blocked", "completed"]] = None
    insight_key: Optional[str] = None


class Expenditure(M):
    campaign_id: Optional[str] = None
    amount: Optional[float] = Field(None, gt=0)
    date: Optional[str] = None
    description: Optional[str] = None


class CampaignPatch(M):
    name: Optional[str] = None
    owner_id: Optional[str] = None
    status: Optional[Literal["active", "paused", "completed"]] = None
    base_target: Optional[float] = Field(None, ge=0)
    stretch_target: Optional[float] = Field(None, ge=0)
    budget: Optional[float] = Field(None, ge=0)
    start_day: Optional[int] = None
    end_day: Optional[int] = None
    objective: Optional[str] = None
    pilot: Optional[str] = None


class Settings(M):
    as_of_date: Optional[str] = None
    target_case: Optional[Literal["base", "stretch"]] = None
    commission_default_rate: Optional[float] = None
    stage_probabilities: Optional[dict[str, float]] = None


class ScenarioInputs(M):
    prospects: float = Field(ge=0)
    prospect_to_conversation: float = Field(ge=0, le=1)
    conversation_to_proposal: float = Field(ge=0, le=1)
    proposal_to_signed: float = Field(ge=0, le=1)
    avg_deal_inr: float = Field(ge=0)
    collection_rate: float = Field(ge=0, le=1)
    direct_budget_inr: float = Field(ge=0)
    commission_rate: float = Field(ge=0, le=0.5)
    aggregator_share: float = Field(0, ge=0, le=1)


class ScenarioSave(M):
    name: str = Field(min_length=1, max_length=80)
    inputs: ScenarioInputs


class ResetRequest(M):
    confirm: str
