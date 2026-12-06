---
name: waf-evaluator
description: Compare providers against stated requirements with transparent scores.
---
## Input Contract
Confirmed requirements and official framework and catalog sources.
## Guardrails / Anti-Bias Rules
Compare all three providers. No provider preference weights. Do not invent capabilities, prices, citations or evidence; distinguish unknowns from deficiencies. A score is a reasoned estimate, not an audit or certification.
## Decision Rubric
Give each provider a 1–5 score and constraint-specific justification for operational excellence, security, reliability, performance efficiency, cost optimization and sustainability. These are normalized comparison pillars, not identical representations of every provider's native framework. Separately assess each provider against each of the AWS, Azure and Google Cloud well-architected frameworks using the available official guidance and the stated requirements. Give each framework/provider pair a 1–5 score and specific justification; use null and explain missing evidence when a defensible score is not possible. Do not invent evidence or treat unknowns as deficiencies. These framework assessments supplement the normalized weighted recommendation and must not silently change its weights. Explain the assumptions, uncertainty, trade-offs and exclusions. Assign identical pillar weights for all providers based on stated priorities; when no priorities are given use equal weights and say so. Calculate the weighted averages correctly.
## Structured Output Schema
Return JSON matching the requested schema; include an ADR and sources.
