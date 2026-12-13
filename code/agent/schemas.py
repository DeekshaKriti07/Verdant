from typing import Literal
from pydantic import BaseModel, ConfigDict, model_validator

Status = Literal['confirmed','pending','unavailable','partial_window','projected']
Reason = Literal['LIMIT_VIOLATED','LIMIT_UNESTABLISHED','EVIDENCE_GAP','MIN_SAMPLE','CAP_BOUND','BUDGET_EXHAUSTED','INELIGIBLE','PEER_NOT_COMPARABLE','SUPERSEDED','REVIEW_PENDING']

class Schema(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class Scope(Schema):
    scope_id:str

class Allocation(Schema):
    ad_variant_id:str
    scope:Scope
    allocation_usd:float
    @model_validator(mode='after')
    def positive(self):
        if self.allocation_usd<=0:raise ValueError('allocation must be positive')
        return self

class Metric(Schema):
    name:str
    value:float|None
    unit:str
    status:Status

class Secondary(Metric):
    numerator:int|None=None
    denominator:int|None=None
    operator:Literal['<=','>=']
    limit:float
    meets_limit:bool|None
    @model_validator(mode='after')
    def established(self):
        if self.status!='confirmed' and self.meets_limit is not None:
            raise ValueError('unsettled secondary must be null; bounds disabled')
        if self.meets_limit is not None and self.value is None:
            raise ValueError('missing value cannot establish limit')
        return self

class DecisionMetric(Schema):
    ad_variant_id:str
    scope:Scope
    spend_usd:float
    qualifying_outcomes:int|None
    primary:Metric
    secondary:Secondary

class Creative(Schema):
    source_id:str
    reason:str
    ad_variant_id:str|None
    element:str
    proposed_change:str
    reference:str

class Comparison(Schema):
    review_reason: Literal['MODEL_UNAVAILABLE', 'MODEL_DRAFT_INVALID_AFTER_REPAIR'] | None = None
    named_element: str | None = None
    source_quote: str | None = None
    control_ad_id: str | None = None
    scope_id: str | None = None
    treatment_overrides: dict[str, str] | None = None
    minimum_observations_per_arm: int | None = None
    status:Literal['analyzed','proposed']
    comparison_id:str|None
    arms:list[str]
    varied:list[str]
    held_fixed:list[str]
    finding:str|None=None
    decision_rule:str|None=None
    estimated_cost_usd:float|None=None
    available_for_test_usd:float|None=None
    fits_budget:bool|None=None
    fits_deadline:bool|None=None

class EvidenceRef(Schema):
    source_id:str
    detail:str

class OutputRow(Schema):
    case_id:str
    allocations_json:list[Allocation]
    unallocated_budget_usd:float
    decision_metrics_json:list[DecisionMetric]
    creative_recommendations_json:list[Creative]
    comparisons_json:list[Comparison]
    evidence_refs_json:list[EvidenceRef]
    rationale:str
    @model_validator(mode='after')
    def budget_nonnegative(self):
        if self.unallocated_budget_usd<0:raise ValueError('negative unallocated budget')
        return self
