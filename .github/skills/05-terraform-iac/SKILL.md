---
name: terraform-iac
description: Generate reviewable Terraform only after explicit consent.
---
## Input Contract
Approved design, constraints, prices and review.
## Guardrails / Anti-Bias Rules
Never execute generated code or apply infrastructure. Provide modular Terraform with encryption, least privilege, private networking, tags, and explicit variables; mark unresolved security and deployment assumptions. Do not embed credentials.
## Decision Rubric
Produce main.tf, variables.tf, outputs.tf and versions.tf. Terraform is a draft requiring independent security review.
## Structured Output Schema
Return a JSON object mapping only those filenames to their HCL text.
