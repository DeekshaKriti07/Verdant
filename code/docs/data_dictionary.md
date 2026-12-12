# Data dictionary — introspected SQLite schemas

## ab_tests.sqlite / ab_tests (210 rows)

| Column | Type | NOT NULL | Primary key |
|---|---|---|---|
| comparison_id | TEXT | True | True |
| arm_id | TEXT | True | True |
| delivery_id | TEXT | True | True |
| assignment_method | TEXT | True | False |
| changed_element | TEXT | True | False |
| held_fixed | TEXT | True | False |
| reported_on | TEXT | True | False |

## ad_limits.sqlite / ad_limits (792 rows)

| Column | Type | NOT NULL | Primary key |
|---|---|---|---|
| limit_id | TEXT | True | True |
| scope_id | TEXT | True | False |
| ad_id | TEXT | True | False |
| max_spend_usd | REAL | False | False |
| remaining_capacity | INTEGER | False | False |
| effective_on | TEXT | True | False |
| reported_on | TEXT | True | False |
| reason | TEXT | True | False |

## ads.sqlite / ads (221 rows)

| Column | Type | NOT NULL | Primary key |
|---|---|---|---|
| ad_id | TEXT | True | True |
| campaign_id | TEXT | True | False |
| ad_copy | TEXT | False | False |
| cta | TEXT | False | False |
| media_path | TEXT | True | False |
| ad_source | TEXT | True | False |
| brand | TEXT | True | False |

## case_scopes.sqlite / case_scopes (1239 rows)

| Column | Type | NOT NULL | Primary key |
|---|---|---|---|
| scope_id | TEXT | True | True |
| case_id | TEXT | False | False |
| country | TEXT | True | False |
| region | TEXT | False | False |
| audience | TEXT | True | False |
| platform | TEXT | True | False |
| channel | TEXT | True | False |
| device | TEXT | False | False |
| os | TEXT | False | False |
| language | TEXT | False | False |
| age_band | TEXT | False | False |
| eligible | INTEGER | False | False |
| max_spend_usd | REAL | False | False |

## delivery_report.sqlite / delivery_report (2155 rows)

| Column | Type | NOT NULL | Primary key |
|---|---|---|---|
| delivery_id | TEXT | True | True |
| scope_id | TEXT | True | False |
| delivery_date | TEXT | True | False |
| impressions | INTEGER | True | False |
| clicks | INTEGER | True | False |
| interactions | INTEGER | False | False |
| video_starts | INTEGER | False | False |
| spend_usd | REAL | True | False |
| ad_id | TEXT | True | False |

## outcome_reports.sqlite / outcome_reports (4571 rows)

| Column | Type | NOT NULL | Primary key |
|---|---|---|---|
| report_id | TEXT | True | True |
| delivery_id | TEXT | True | False |
| event | TEXT | True | False |
| stage | TEXT | True | False |
| count | INTEGER | False | False |
| reported_on | TEXT | True | False |
| settles_on | TEXT | False | False |
| measurement_definition | TEXT | False | False |

## secondary_reports.sqlite / secondary_reports (2193 rows)

| Column | Type | NOT NULL | Primary key |
|---|---|---|---|
| report_id | TEXT | True | True |
| delivery_id | TEXT | True | False |
| metric | TEXT | True | False |
| numerator | INTEGER | False | False |
| denominator | INTEGER | False | False |
| window_days | INTEGER | True | False |
| reported_on | TEXT | True | False |
| settles_on | TEXT | False | False |

## video_segment_metrics.sqlite / video_segment_metrics (594 rows)

| Column | Type | NOT NULL | Primary key |
|---|---|---|---|
| segment_report_id | TEXT | True | True |
| delivery_id | TEXT | True | False |
| segment_start_ms | INTEGER | True | False |
| segment_end_ms | INTEGER | True | False |
| playbacks_at_start | INTEGER | True | False |
| playbacks_at_end | INTEGER | True | False |
| cta_clicks | INTEGER | False | False |
| reported_on | TEXT | True | False |
