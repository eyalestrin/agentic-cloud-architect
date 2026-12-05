# Project instructions

Use Python 3.11+ type hints and Pydantic v2 for model output. Keep reasoning separate from execution. Never execute model-generated code or Terraform automatically. Compare providers using only explicit requirements and transparent weights; do not hardcode a provider preference. Clearly report missing evidence and validation failures.

Do not create or install Python virtual environments. Use a non-virtual-environment Python interpreter and the project launcher for dependency installation and execution. Check MCP connectivity through the actual MCP tool, not by calling its Python function directly.
