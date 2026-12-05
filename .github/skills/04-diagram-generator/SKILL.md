---
name: diagram-generator
description: Render a provider architecture from structured components.
---
## Input Contract
Provider, component identifiers, icon modules/classes and directed edges.
## Guardrails / Anti-Bias Rules
Use only package-provided icons belonging to the selected provider. Do not output or execute Python code. Reject unknown nodes and icons.
## Decision Rubric
Represent data flows directionally; use clear labels.
## Structured Output Schema
Components and edges in the architecture schema.
