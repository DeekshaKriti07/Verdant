# Verified offline corrections

Run: `code/runs/20261213T040356Z-54238bbb`. Live model contribution remains unmeasured.

## Raw creative before/after

### case_36
Before: `06d1256` creative generator, replayed against this case and allocations.
```json
[
  {
    "ad_variant_id": "ad_09",
    "element": "catalog copy",
    "reference": "Apple Watch Series 12. Buy now & save 5% with Target Circle Card. Restrictions apply. See Target.com/CircleCard for details. Available at Target",
    "proposed_change": "For Twin Cities, test a shorter opening for “Apple Watch Series 12. Buy now & save 5% with Target Circle Card. Restrictions apply. See Target.com/CircleCard for details. Available at Target” against this control; compare net fulfilled featured apple unit. Review against the request: We can run one more $125 block for Target."
  }
]
```
After: current pipeline CSV.
```json
[]
```

### case_71
Before: `06d1256` creative generator, replayed against this case and allocations.
```json
[
  {
    "ad_variant_id": "ad_201",
    "element": "original video opening",
    "reference": "media/jbl/soundgear-sisters-training-1022795287549995.mp4, 31700–33011 ms (video-segment_558)",
    "proposed_change": "For California, compare a new opening with the control frames at 31700, 33011 ms. Keep offer and CTA fixed. Review against the request: JBL has one California open-ear placement."
  }
]
```
After: current pipeline CSV.
```json
[
  {
    "source_id": "video-segment_558",
    "reason": "Requested creative comparison grounded in original video opening; validate using retained_eligible_soundgear_clips_order.",
    "ad_variant_id": "ad_201",
    "element": "original video opening",
    "proposed_change": "For California, compare a new opening with the control frames at 31700, 33011 ms. Keep offer and CTA fixed; judge the edit using retained eligible soundgear clips order.",
    "reference": "media/jbl/soundgear-sisters-training-1022795287549995.mp4, 31700–33011 ms (video-segment_558)"
  }
]
```

## Five seeded random and three difficult rows

Raw current CSV JSON follows. This inspection is not a blind-gold exercise or live semantic judgment.

### case_222
```json
{
  "case_id": "case_222",
  "allocations_json": [
    {
      "ad_variant_id": "ad_50",
      "scope": {
        "scope_id": "scope_171"
      },
      "allocation_usd": 125.0
    }
  ],
  "unallocated_budget_usd": "0.0",
  "decision_metrics_json": [
    {
      "ad_variant_id": "ad_50",
      "scope": {
        "scope_id": "scope_171"
      },
      "spend_usd": 742.62,
      "qualifying_outcomes": 84,
      "primary": {
        "name": "net_value",
        "value": 1441.38,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "late_gift_delivery_rate",
        "value": 7.14,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 18,
        "denominator": 252,
        "operator": "<=",
        "limit": 8.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_159",
      "scope": {
        "scope_id": "scope_171"
      },
      "spend_usd": 742.62,
      "qualifying_outcomes": 138,
      "primary": {
        "name": "net_value",
        "value": 2845.38,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "late_gift_delivery_rate",
        "value": null,
        "unit": "percent",
        "status": "pending",
        "numerator": null,
        "denominator": null,
        "operator": "<=",
        "limit": 8.0,
        "meets_limit": null
      }
    }
  ],
  "creative_recommendations_json": [],
  "comparisons_json": [
    {
      "review_reason": null,
      "named_element": null,
      "source_quote": null,
      "control_ad_id": null,
      "scope_id": null,
      "treatment_overrides": null,
      "minimum_observations_per_arm": null,
      "status": "analyzed",
      "comparison_id": "ab-test_222",
      "arms": [
        "arm_01",
        "arm_02"
      ],
      "varied": [
        "copy"
      ],
      "held_fixed": [
        "CTA",
        "media",
        "country",
        "region",
        "audience",
        "platform",
        "channel",
        "device",
        "os",
        "language",
        "age_band"
      ],
      "finding": "arm_01, ad_50 at scope_171: spend=742.62 USD, qualifying outcomes=84; net_value=1441.38 USD (confirmed); late_gift_delivery_rate=7.14 percent (18/252) (confirmed), limit <= 8.0, meets_limit=True. This pair is funded by rollout evidence. arm_02, ad_159 at scope_171: spend=742.62 USD, qualifying outcomes=138; net_value=2845.38 USD (confirmed); late_gift_delivery_rate=None percent (None/None) (pending), limit <= 8.0, meets_limit=None. This pair is outside the rollout allocation. Treat observed differences as descriptive evidence about the tested versions.",
      "decision_rule": null,
      "estimated_cost_usd": null,
      "available_for_test_usd": null,
      "fits_budget": null,
      "fits_deadline": null
    }
  ],
  "evidence_refs_json": [
    {
      "source_id": "case_222",
      "detail": "Structured request objective, budget and cutoff"
    },
    {
      "source_id": "delivery_590",
      "detail": "Delivery input: 742.62 USD; ad_50 @ scope_171"
    },
    {
      "source_id": "outcome-report_1236",
      "detail": "retained_eligible_playset_order: 84; published 2026-12-15"
    },
    {
      "source_id": "secondary-report_681",
      "detail": "late_gift_delivery_rate: 18/252; published 2026-12-18"
    },
    {
      "source_id": "scope_171",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "delivery_591",
      "detail": "Delivery input: 742.62 USD; ad_159 @ scope_171"
    },
    {
      "source_id": "outcome-report_1238",
      "detail": "retained_eligible_playset_order: 138; published 2026-12-15"
    },
    {
      "source_id": "secondary-report_682",
      "detail": "late_gift_delivery_rate: None/226; published 2026-12-18"
    },
    {
      "source_id": "ab-test_222",
      "detail": "Published test design with native arm identities"
    }
  ],
  "rationale": "[needs_review=true] ad_50 at scope_171 (Northeast, instagram_feed, Gift shoppers browsing the Calico Critters playsets): $125.00. Confirmed net_value 1441.38 USD; late_gift_delivery_rate was 7.14% against <= 8%. Held candidates: ad_159 @ scope_171: LIMIT_UNESTABLISHED. Rollout budget left: $0.00. Reconsider held placements when the qualifying outcome and secondary reports mature, the protected metric clears its limit, or the applicable caps change."
}
```

### case_265
```json
{
  "case_id": "case_265",
  "allocations_json": [
    {
      "ad_variant_id": "ad_33",
      "scope": {
        "scope_id": "scope_808"
      },
      "allocation_usd": 75.0
    },
    {
      "ad_variant_id": "ad_34",
      "scope": {
        "scope_id": "scope_809"
      },
      "allocation_usd": 35.0
    }
  ],
  "unallocated_budget_usd": "40.0",
  "decision_metrics_json": [
    {
      "ad_variant_id": "ad_34",
      "scope": {
        "scope_id": "scope_808"
      },
      "spend_usd": 554.58,
      "qualifying_outcomes": 126,
      "primary": {
        "name": "cost_per_outcome",
        "value": 4.4,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "eligible_case_return_rate",
        "value": 8.51,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 36,
        "denominator": 423,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_33",
      "scope": {
        "scope_id": "scope_808"
      },
      "spend_usd": 554.58,
      "qualifying_outcomes": 180,
      "primary": {
        "name": "cost_per_outcome",
        "value": 3.08,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "eligible_case_return_rate",
        "value": 7.55,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 108,
        "denominator": 1431,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_34",
      "scope": {
        "scope_id": "scope_809"
      },
      "spend_usd": 589.23,
      "qualifying_outcomes": 99,
      "primary": {
        "name": "cost_per_outcome",
        "value": 5.95,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "eligible_case_return_rate",
        "value": 7.76,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 162,
        "denominator": 2088,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": true
      }
    }
  ],
  "creative_recommendations_json": [],
  "comparisons_json": [],
  "evidence_refs_json": [
    {
      "source_id": "case_265",
      "detail": "Structured request objective, budget and cutoff"
    },
    {
      "source_id": "delivery_1557",
      "detail": "Delivery input: 554.58 USD; ad_34 @ scope_808"
    },
    {
      "source_id": "outcome-report_3276",
      "detail": "retained_eligible_stack_case_order: 126; published 2025-11-27"
    },
    {
      "source_id": "secondary-report_1626",
      "detail": "eligible_case_return_rate: 36/423; published 2025-11-30"
    },
    {
      "source_id": "scope_808",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "delivery_1558",
      "detail": "Delivery input: 554.58 USD; ad_33 @ scope_808"
    },
    {
      "source_id": "outcome-report_3278",
      "detail": "retained_eligible_stack_case_order: 180; published 2025-11-27"
    },
    {
      "source_id": "secondary-report_1627",
      "detail": "eligible_case_return_rate: 108/1431; published 2025-11-29"
    },
    {
      "source_id": "delivery_1559",
      "detail": "Delivery input: 589.23 USD; ad_34 @ scope_809"
    },
    {
      "source_id": "outcome-report_3280",
      "detail": "retained_eligible_stack_case_order: 99; published 2025-11-27"
    },
    {
      "source_id": "secondary-report_1628",
      "detail": "eligible_case_return_rate: 162/2088; published 2025-11-30"
    },
    {
      "source_id": "scope_809",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "ad-limit_239",
      "detail": "Published and effective ad/scope limit; structured fields only"
    },
    {
      "source_id": "ad-limit_238",
      "detail": "Published and effective ad/scope limit; structured fields only"
    }
  ],
  "rationale": "ad_33 at scope_808 (Mumbai, instagram_feed, iPhone owners who opened the Stack case fit guide): $75.00. Confirmed cost_per_outcome 3.08 USD; eligible_case_return_rate was 7.55% against <= 10%. ad_34 at scope_809 (Delhi NCR, instagram_feed, iPhone owners who opened the Stack case fit guide): $35.00. Confirmed cost_per_outcome 5.95 USD; eligible_case_return_rate was 7.76% against <= 10%. Held candidates: ad_34 @ scope_808: CAP_BOUND. Rollout budget left: $40.00. Reconsider held placements when the qualifying outcome and secondary reports mature, the protected metric clears its limit, or the applicable caps change."
}
```

### case_224
```json
{
  "case_id": "case_224",
  "allocations_json": [
    {
      "ad_variant_id": "ad_98",
      "scope": {
        "scope_id": "scope_1399"
      },
      "allocation_usd": 75.0
    }
  ],
  "unallocated_budget_usd": "55.0",
  "decision_metrics_json": [
    {
      "ad_variant_id": "ad_97",
      "scope": {
        "scope_id": "scope_1398"
      },
      "spend_usd": 880.64,
      "qualifying_outcomes": 160,
      "primary": {
        "name": "cost_per_outcome",
        "value": 5.5,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "seven_day_uninstall_rate",
        "value": 7.69,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 24,
        "denominator": 312,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_98",
      "scope": {
        "scope_id": "scope_1399"
      },
      "spend_usd": 880.64,
      "qualifying_outcomes": 104,
      "primary": {
        "name": "cost_per_outcome",
        "value": 8.47,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "seven_day_uninstall_rate",
        "value": 6.76,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 35,
        "denominator": 518,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_99",
      "scope": {
        "scope_id": "scope_1398"
      },
      "spend_usd": 880.64,
      "qualifying_outcomes": 224,
      "primary": {
        "name": "cost_per_outcome",
        "value": 3.93,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "seven_day_uninstall_rate",
        "value": 15.0,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 48,
        "denominator": 320,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": false
      }
    }
  ],
  "creative_recommendations_json": [
    {
      "source_id": "ad_98",
      "reason": "Requested creative comparison grounded in catalog copy; validate using fulfilled_first_app_order_from_new_install.",
      "ad_variant_id": "ad_98",
      "element": "catalog copy",
      "proposed_change": "For Texas, test a shorter opening for “Shopping PUMA on your phone? Open the app to browse what’s available and place your first app order.” against this control; compare fulfilled first app order from new install after the reports settle.",
      "reference": "Shopping PUMA on your phone? Open the app to browse what’s available and place your first app order."
    }
  ],
  "comparisons_json": [],
  "evidence_refs_json": [
    {
      "source_id": "case_224",
      "detail": "Structured request objective, budget and cutoff"
    },
    {
      "source_id": "delivery_2397",
      "detail": "Delivery input: 880.64 USD; ad_97 @ scope_1398"
    },
    {
      "source_id": "outcome-report_5030",
      "detail": "fulfilled_first_app_order_from_new_install: 160; published 2026-10-07"
    },
    {
      "source_id": "secondary-report_2408",
      "detail": "seven_day_uninstall_rate: 24/312; published 2026-10-12"
    },
    {
      "source_id": "scope_1398",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "delivery_2398",
      "detail": "Delivery input: 880.64 USD; ad_98 @ scope_1399"
    },
    {
      "source_id": "outcome-report_5032",
      "detail": "fulfilled_first_app_order_from_new_install: 104; published 2026-10-07"
    },
    {
      "source_id": "secondary-report_2409",
      "detail": "seven_day_uninstall_rate: 35/518; published 2026-10-10"
    },
    {
      "source_id": "scope_1399",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "delivery_2399",
      "detail": "Delivery input: 880.64 USD; ad_99 @ scope_1398"
    },
    {
      "source_id": "outcome-report_5034",
      "detail": "fulfilled_first_app_order_from_new_install: 224; published 2026-10-07"
    },
    {
      "source_id": "secondary-report_2410",
      "detail": "seven_day_uninstall_rate: 48/320; published 2026-10-11"
    },
    {
      "source_id": "ad-limit_522",
      "detail": "Published and effective ad/scope limit; structured fields only"
    },
    {
      "source_id": "ad-limit_523",
      "detail": "Published and effective ad/scope limit; structured fields only"
    },
    {
      "source_id": "ad_98",
      "detail": "Catalog creative used as the control reference"
    }
  ],
  "rationale": "[needs_review=true] ad_98 at scope_1399 (Texas, instagram_feed, Mobile shoppers checking early access in the PUMA app): $75.00. Confirmed cost_per_outcome 8.47 USD; seven_day_uninstall_rate was 6.76% against <= 10%. Held candidates: ad_99 @ scope_1398: LIMIT_VIOLATED, ad_97 @ scope_1398: REVIEW_PENDING. Rollout budget left: $55.00. Reconsider held placements when the qualifying outcome and secondary reports mature, the protected metric clears its limit, or the applicable caps change."
}
```

### case_585
```json
{
  "case_id": "case_585",
  "allocations_json": [
    {
      "ad_variant_id": "ad_118",
      "scope": {
        "scope_id": "scope_1035"
      },
      "allocation_usd": 75.0
    },
    {
      "ad_variant_id": "ad_118",
      "scope": {
        "scope_id": "scope_1036"
      },
      "allocation_usd": 35.0
    }
  ],
  "unallocated_budget_usd": "40.0",
  "decision_metrics_json": [
    {
      "ad_variant_id": "ad_118",
      "scope": {
        "scope_id": "scope_1035"
      },
      "spend_usd": 838.11,
      "qualifying_outcomes": 234,
      "primary": {
        "name": "cost_per_outcome",
        "value": 3.58,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "eligible_soundgear_clips_return_rate",
        "value": 6.67,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 22,
        "denominator": 330,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_117",
      "scope": {
        "scope_id": "scope_1035"
      },
      "spend_usd": 838.11,
      "qualifying_outcomes": 156,
      "primary": {
        "name": "cost_per_outcome",
        "value": 5.37,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "eligible_soundgear_clips_return_rate",
        "value": 7.59,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 55,
        "denominator": 725,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_118",
      "scope": {
        "scope_id": "scope_1036"
      },
      "spend_usd": 890.5,
      "qualifying_outcomes": 117,
      "primary": {
        "name": "cost_per_outcome",
        "value": 7.61,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "eligible_soundgear_clips_return_rate",
        "value": 7.28,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 55,
        "denominator": 755,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": true
      }
    }
  ],
  "creative_recommendations_json": [],
  "comparisons_json": [],
  "evidence_refs_json": [
    {
      "source_id": "case_585",
      "detail": "Structured request objective, budget and cutoff"
    },
    {
      "source_id": "delivery_1885",
      "detail": "Delivery input: 838.11 USD; ad_118 @ scope_1035"
    },
    {
      "source_id": "outcome-report_3964",
      "detail": "retained_eligible_soundgear_clips_order: 234; published 2026-07-05"
    },
    {
      "source_id": "secondary-report_1954",
      "detail": "eligible_soundgear_clips_return_rate: 22/330; published 2026-07-06"
    },
    {
      "source_id": "scope_1035",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "delivery_1886",
      "detail": "Delivery input: 838.11 USD; ad_117 @ scope_1035"
    },
    {
      "source_id": "outcome-report_3966",
      "detail": "retained_eligible_soundgear_clips_order: 156; published 2026-07-05"
    },
    {
      "source_id": "secondary-report_1955",
      "detail": "eligible_soundgear_clips_return_rate: 55/725; published 2026-07-07"
    },
    {
      "source_id": "delivery_1887",
      "detail": "Delivery input: 890.5 USD; ad_118 @ scope_1036"
    },
    {
      "source_id": "outcome-report_3968",
      "detail": "retained_eligible_soundgear_clips_order: 117; published 2026-07-05"
    },
    {
      "source_id": "secondary-report_1956",
      "detail": "eligible_soundgear_clips_return_rate: 55/755; published 2026-07-08"
    },
    {
      "source_id": "scope_1036",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "ad-limit_458",
      "detail": "Published and effective ad/scope limit; structured fields only"
    },
    {
      "source_id": "ad-limit_459",
      "detail": "Published and effective ad/scope limit; structured fields only"
    }
  ],
  "rationale": "ad_118 at scope_1035 (California, instagram_stories, JBL shoppers who opened the clips fit guide): $75.00. Confirmed cost_per_outcome 3.58 USD; eligible_soundgear_clips_return_rate was 6.67% against <= 10%. ad_118 at scope_1036 (Florida, instagram_stories, JBL shoppers who opened the clips fit guide): $35.00. Confirmed cost_per_outcome 7.61 USD; eligible_soundgear_clips_return_rate was 7.28% against <= 10%. Held candidates: ad_117 @ scope_1035: CAP_BOUND. Rollout budget left: $40.00. Reconsider held placements when the qualifying outcome and secondary reports mature, the protected metric clears its limit, or the applicable caps change."
}
```

### case_374
```json
{
  "case_id": "case_374",
  "allocations_json": [
    {
      "ad_variant_id": "ad_33",
      "scope": {
        "scope_id": "scope_305"
      },
      "allocation_usd": 88.0
    },
    {
      "ad_variant_id": "ad_34",
      "scope": {
        "scope_id": "scope_306"
      },
      "allocation_usd": 82.0
    }
  ],
  "unallocated_budget_usd": "37.0",
  "decision_metrics_json": [
    {
      "ad_variant_id": "ad_33",
      "scope": {
        "scope_id": "scope_305"
      },
      "spend_usd": 100.0,
      "qualifying_outcomes": 20,
      "primary": {
        "name": "cost_per_outcome",
        "value": 5.0,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "eligible_case_return_rate",
        "value": 6.38,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 3,
        "denominator": 47,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_34",
      "scope": {
        "scope_id": "scope_306"
      },
      "spend_usd": 100.0,
      "qualifying_outcomes": 14,
      "primary": {
        "name": "cost_per_outcome",
        "value": 7.14,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "eligible_case_return_rate",
        "value": 6.82,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 3,
        "denominator": 44,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_34",
      "scope": {
        "scope_id": "scope_305"
      },
      "spend_usd": 100.0,
      "qualifying_outcomes": 27,
      "primary": {
        "name": "cost_per_outcome",
        "value": 3.7,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "eligible_case_return_rate",
        "value": 12.73,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 7,
        "denominator": 55,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": false
      }
    }
  ],
  "creative_recommendations_json": [],
  "comparisons_json": [
    {
      "review_reason": "MODEL_UNAVAILABLE",
      "named_element": null,
      "source_quote": null,
      "control_ad_id": "ad_33",
      "scope_id": "scope_305",
      "treatment_overrides": {},
      "minimum_observations_per_arm": null,
      "status": "proposed",
      "comparison_id": null,
      "arms": [
        "Control ad_33",
        "Review required for treatment of ad_33"
      ],
      "varied": [],
      "held_fixed": [
        "offer",
        "audience",
        "placement",
        "dates",
        "equal arm spend",
        "CTA label",
        "copy",
        "media"
      ],
      "finding": "needs_review=MODEL_UNAVAILABLE; proposed treatment is unverified.",
      "decision_rule": "needs_review=MODEL_UNAVAILABLE. No switching decision authorized pending a verified treatment.",
      "estimated_cost_usd": 56.0,
      "available_for_test_usd": 37.0,
      "fits_budget": false,
      "fits_deadline": null
    }
  ],
  "evidence_refs_json": [
    {
      "source_id": "case_374",
      "detail": "Structured request objective, budget and cutoff"
    },
    {
      "source_id": "delivery_777",
      "detail": "Delivery input: 100.0 USD; ad_33 @ scope_305"
    },
    {
      "source_id": "outcome-report_1553",
      "detail": "retained_eligible_stack_case_order: 20; published 2026-05-09"
    },
    {
      "source_id": "secondary-report_846",
      "detail": "eligible_case_return_rate: 3/47; published 2026-05-09"
    },
    {
      "source_id": "scope_305",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "delivery_778",
      "detail": "Delivery input: 100.0 USD; ad_34 @ scope_306"
    },
    {
      "source_id": "outcome-report_1555",
      "detail": "retained_eligible_stack_case_order: 14; published 2026-05-09"
    },
    {
      "source_id": "secondary-report_847",
      "detail": "eligible_case_return_rate: 3/44; published 2026-05-09"
    },
    {
      "source_id": "scope_306",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "delivery_779",
      "detail": "Delivery input: 100.0 USD; ad_34 @ scope_305"
    },
    {
      "source_id": "outcome-report_1557",
      "detail": "retained_eligible_stack_case_order: 27; published 2026-05-09"
    },
    {
      "source_id": "secondary-report_848",
      "detail": "eligible_case_return_rate: 7/55; published 2026-05-09"
    },
    {
      "source_id": "ad-limit_37",
      "detail": "Published and effective ad/scope limit; structured fields only"
    },
    {
      "source_id": "ad_33",
      "detail": "Delivered control selected for a proposed comparison"
    }
  ],
  "rationale": "[needs_review=true] ad_33 at scope_305 (Mumbai, facebook_feed, shoppers with compatible iPhones): $88.00. Confirmed cost_per_outcome 5 USD; eligible_case_return_rate was 6.38% against <= 10%. ad_34 at scope_306 (Delhi NCR, facebook_feed, shoppers with compatible iPhones): $82.00. Confirmed cost_per_outcome 7.14 USD; eligible_case_return_rate was 6.82% against <= 10%. Held candidates: ad_34 @ scope_305: LIMIT_VIOLATED. Rollout budget left: $37.00. Reconsider held placements when the qualifying outcome and secondary reports mature, the protected metric clears its limit, or the applicable caps change."
}
```

### case_36
```json
{
  "case_id": "case_36",
  "allocations_json": [
    {
      "ad_variant_id": "ad_09",
      "scope": {
        "scope_id": "scope_1379"
      },
      "allocation_usd": 125.0
    }
  ],
  "unallocated_budget_usd": "0.0",
  "decision_metrics_json": [
    {
      "ad_variant_id": "ad_09",
      "scope": {
        "scope_id": "scope_1379"
      },
      "spend_usd": 1340.64,
      "qualifying_outcomes": 280,
      "primary": {
        "name": "net_value",
        "value": 4819.36,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "late_gift_fulfillment_rate",
        "value": 3.61,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 42,
        "denominator": 1162,
        "operator": "<=",
        "limit": 6.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_11",
      "scope": {
        "scope_id": "scope_1379"
      },
      "spend_usd": 1340.64,
      "qualifying_outcomes": 224,
      "primary": {
        "name": "net_value",
        "value": 4259.36,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "late_gift_fulfillment_rate",
        "value": 3.85,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 28,
        "denominator": 728,
        "operator": "<=",
        "limit": 6.0,
        "meets_limit": true
      }
    }
  ],
  "creative_recommendations_json": [],
  "comparisons_json": [],
  "evidence_refs_json": [
    {
      "source_id": "case_36",
      "detail": "Structured request objective, budget and cutoff"
    },
    {
      "source_id": "delivery_2372",
      "detail": "Delivery input: 1340.64 USD; ad_09 @ scope_1379"
    },
    {
      "source_id": "outcome-report_4980",
      "detail": "net_fulfilled_featured_apple_unit: 280; published 2026-12-06"
    },
    {
      "source_id": "secondary-report_2383",
      "detail": "late_gift_fulfillment_rate: 42/1162; published 2026-12-04"
    },
    {
      "source_id": "scope_1379",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "delivery_2373",
      "detail": "Delivery input: 1340.64 USD; ad_11 @ scope_1379"
    },
    {
      "source_id": "outcome-report_4982",
      "detail": "net_fulfilled_featured_apple_unit: 224; published 2026-12-06"
    },
    {
      "source_id": "secondary-report_2384",
      "detail": "late_gift_fulfillment_rate: 28/728; published 2026-12-05"
    }
  ],
  "rationale": "ad_09 at scope_1379 (Twin Cities, instagram_feed, Holiday shoppers browsing Apple gifts at Target): $125.00. Confirmed net_value 4819.36 USD; late_gift_fulfillment_rate was 3.61% against <= 6%. Held candidates: ad_11 @ scope_1379: BUDGET_EXHAUSTED. Rollout budget left: $0.00. Reconsider held placements when the qualifying outcome and secondary reports mature, the protected metric clears its limit, or the applicable caps change."
}
```

### case_55
```json
{
  "case_id": "case_55",
  "allocations_json": [
    {
      "ad_variant_id": "ad_47",
      "scope": {
        "scope_id": "scope_338"
      },
      "allocation_usd": 60.0
    }
  ],
  "unallocated_budget_usd": "60.0",
  "decision_metrics_json": [
    {
      "ad_variant_id": "ad_46",
      "scope": {
        "scope_id": "scope_338"
      },
      "spend_usd": 266.9,
      "qualifying_outcomes": 0,
      "primary": {
        "name": "cost_per_outcome",
        "value": null,
        "unit": "USD",
        "status": "unavailable"
      },
      "secondary": {
        "name": "failed_guide_delivery_rate",
        "value": 5.52,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 40,
        "denominator": 725,
        "operator": "<=",
        "limit": 8.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_47",
      "scope": {
        "scope_id": "scope_338"
      },
      "spend_usd": 316.95,
      "qualifying_outcomes": 60,
      "primary": {
        "name": "cost_per_outcome",
        "value": 5.28,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "failed_guide_delivery_rate",
        "value": 5.31,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 30,
        "denominator": 565,
        "operator": "<=",
        "limit": 8.0,
        "meets_limit": true
      }
    }
  ],
  "creative_recommendations_json": [],
  "comparisons_json": [
    {
      "review_reason": "MODEL_UNAVAILABLE",
      "named_element": null,
      "source_quote": null,
      "control_ad_id": "ad_47",
      "scope_id": "scope_338",
      "treatment_overrides": {},
      "minimum_observations_per_arm": null,
      "status": "proposed",
      "comparison_id": null,
      "arms": [
        "Control ad_47",
        "Review required for treatment of ad_47"
      ],
      "varied": [],
      "held_fixed": [
        "offer",
        "audience",
        "placement",
        "dates",
        "equal arm spend",
        "CTA label",
        "copy",
        "media"
      ],
      "finding": "needs_review=MODEL_UNAVAILABLE; proposed treatment is unverified.",
      "decision_rule": "needs_review=MODEL_UNAVAILABLE. No switching decision authorized pending a verified treatment.",
      "estimated_cost_usd": null,
      "available_for_test_usd": 60.0,
      "fits_budget": null,
      "fits_deadline": null
    }
  ],
  "evidence_refs_json": [
    {
      "source_id": "case_55",
      "detail": "Structured request objective, budget and cutoff"
    },
    {
      "source_id": "delivery_828",
      "detail": "Delivery input: 266.9 USD; ad_46 @ scope_338"
    },
    {
      "source_id": "outcome-report_1661",
      "detail": "unique_confirmed_ai_factory_guide_download: 0; published 2026-08-19"
    },
    {
      "source_id": "secondary-report_897",
      "detail": "failed_guide_delivery_rate: 40/725; published 2026-08-11"
    },
    {
      "source_id": "scope_338",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "delivery_829",
      "detail": "Delivery input: 316.95 USD; ad_47 @ scope_338"
    },
    {
      "source_id": "outcome-report_1659",
      "detail": "unique_confirmed_ai_factory_guide_download: 60; published 2026-08-11"
    },
    {
      "source_id": "secondary-report_898",
      "detail": "failed_guide_delivery_rate: 30/565; published 2026-08-11"
    },
    {
      "source_id": "ad-limit_72",
      "detail": "Published and effective ad/scope limit; structured fields only"
    },
    {
      "source_id": "ad_47",
      "detail": "Delivered control selected for a proposed comparison"
    }
  ],
  "rationale": "[needs_review=true] ad_47 at scope_338 (Northeast, facebook_feed, Infrastructure teams pricing their first DGX deployment): $60.00. Confirmed cost_per_outcome 5.28 USD; failed_guide_delivery_rate was 5.31% against <= 8%. Held candidates: ad_46 @ scope_338: EVIDENCE_GAP. Rollout budget left: $60.00. Reconsider held placements when the qualifying outcome and secondary reports mature, the protected metric clears its limit, or the applicable caps change."
}
```

### case_85
```json
{
  "case_id": "case_85",
  "allocations_json": [
    {
      "ad_variant_id": "ad_97",
      "scope": {
        "scope_id": "scope_213"
      },
      "allocation_usd": 130.0
    }
  ],
  "unallocated_budget_usd": "0.0",
  "decision_metrics_json": [
    {
      "ad_variant_id": "ad_97",
      "scope": {
        "scope_id": "scope_213"
      },
      "spend_usd": 476.84,
      "qualifying_outcomes": 84,
      "primary": {
        "name": "cost_per_outcome",
        "value": 5.68,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "seven_day_uninstall_rate",
        "value": 9.47,
        "unit": "percent",
        "status": "confirmed",
        "numerator": 63,
        "denominator": 665,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": true
      }
    },
    {
      "ad_variant_id": "ad_174",
      "scope": {
        "scope_id": "scope_213"
      },
      "spend_usd": 476.84,
      "qualifying_outcomes": 147,
      "primary": {
        "name": "cost_per_outcome",
        "value": 3.24,
        "unit": "USD",
        "status": "confirmed"
      },
      "secondary": {
        "name": "seven_day_uninstall_rate",
        "value": null,
        "unit": "percent",
        "status": "pending",
        "numerator": null,
        "denominator": null,
        "operator": "<=",
        "limit": 10.0,
        "meets_limit": null
      }
    }
  ],
  "creative_recommendations_json": [],
  "comparisons_json": [
    {
      "review_reason": null,
      "named_element": null,
      "source_quote": null,
      "control_ad_id": null,
      "scope_id": null,
      "treatment_overrides": null,
      "minimum_observations_per_arm": null,
      "status": "analyzed",
      "comparison_id": "ab-test_85",
      "arms": [
        "arm_01",
        "arm_02"
      ],
      "varied": [
        "copy"
      ],
      "held_fixed": [
        "CTA",
        "media",
        "country",
        "region",
        "audience",
        "platform",
        "channel",
        "device",
        "os",
        "language",
        "age_band"
      ],
      "finding": "arm_01, ad_97 at scope_213: spend=476.84 USD, qualifying outcomes=84; cost_per_outcome=5.68 USD (confirmed); seven_day_uninstall_rate=9.47 percent (63/665) (confirmed), limit <= 10.0, meets_limit=True. This pair is funded by rollout evidence. arm_02, ad_174 at scope_213: spend=476.84 USD, qualifying outcomes=147; cost_per_outcome=3.24 USD (confirmed); seven_day_uninstall_rate=None percent (None/None) (pending), limit <= 10.0, meets_limit=None. This pair is outside the rollout allocation. Treat observed differences as descriptive evidence about the tested versions.",
      "decision_rule": null,
      "estimated_cost_usd": null,
      "available_for_test_usd": null,
      "fits_budget": null,
      "fits_deadline": null
    }
  ],
  "evidence_refs_json": [
    {
      "source_id": "case_85",
      "detail": "Structured request objective, budget and cutoff"
    },
    {
      "source_id": "delivery_654",
      "detail": "Delivery input: 476.84 USD; ad_97 @ scope_213"
    },
    {
      "source_id": "outcome-report_1364",
      "detail": "fulfilled_first_app_order_from_new_install: 84; published 2026-10-10"
    },
    {
      "source_id": "secondary-report_748",
      "detail": "seven_day_uninstall_rate: 63/665; published 2026-10-16"
    },
    {
      "source_id": "scope_213",
      "detail": "Eligibility and scope spending limit"
    },
    {
      "source_id": "delivery_655",
      "detail": "Delivery input: 476.84 USD; ad_174 @ scope_213"
    },
    {
      "source_id": "outcome-report_1366",
      "detail": "fulfilled_first_app_order_from_new_install: 147; published 2026-10-10"
    },
    {
      "source_id": "secondary-report_749",
      "detail": "seven_day_uninstall_rate: None/791; published 2026-10-16"
    },
    {
      "source_id": "ab-test_85",
      "detail": "Published test design with native arm identities"
    }
  ],
  "rationale": "[needs_review=true] ad_97 at scope_213 (Colorado, instagram_feed, Mobile shoppers checking early access in the PUMA app): $130.00. Confirmed cost_per_outcome 5.68 USD; seven_day_uninstall_rate was 9.47% against <= 10%. Held candidates: ad_174 @ scope_213: LIMIT_UNESTABLISHED. Rollout budget left: $0.00. Reconsider held placements when the qualifying outcome and secondary reports mature, the protected metric clears its limit, or the applicable caps change."
}
```
