# Agentic Cloud Architect

A local, requirements-first assistant with a CLI and browser interface. It compares AWS, Azure and Google Cloud on six common pillars, asks for provider approval, designs the selected architecture, looks up list-price candidates, and asks a second model to challenge the result. Terraform generation is optional and requires a separate affirmative action.

**Status and limitations:** This is a prototype, not an architecture audit, unbiasedness guarantee, cost quote, or production-ready infrastructure generator. Scores and generated recommendations are model judgments; independent model review does not prove correctness. Source indexes are not full offline copies of provider frameworks. Check the linked official documents, current service/region availability, security controls, compliance, prices and model output independently. Pricing APIs return candidate meters; an illustrative line estimate appears only when units match, and must be checked for SKU, tiers, usage and currency. No reliable total is asserted. AWS and Google pricing lookups may require cloud credentials; errors are shown in the results. Terraform is a draft and is **never applied or provider-initialized automatically**. HCL parsing and `terraform fmt -check` do not replace `terraform validate`, security scanning, or a manual review.

## Prerequisites

- Python 3.11 or later and pip; the `python` command below means `python3` on Linux/macOS, or `py` on Windows. The executable's user scripts directory must be on PATH.
- Graphviz `dot` on PATH for PNG rendering. Install Graphviz for your platform, for example `sudo apt install graphviz` on Ubuntu, `sudo dnf install graphviz` on Red Hat, `brew install graphviz` on macOS, or `winget install Graphviz.Graphviz` on Windows. Reopen the terminal and run `dot -V`.
- Internet access to the three cloud documentation sites, pricing APIs, your model endpoints, and (for the interface styling) Tailwind's CDN.
- Two distinct OpenAI-compatible chat-completions models supporting JSON-object responses. They may use different providers/endpoints; use genuinely independent providers where possible. Identical endpoint/model pairs are rejected, but different model names do not guarantee independence. Credentials must permit both models.
- Optional: Terraform CLI on PATH for formatting; the Google Cloud Billing Catalog API and Application Default Credentials for GCP pricing; AWS credentials with `pricing:GetProducts` for AWS Price List API access. Azure retail pricing is publicly accessible. AWS pricing uses the `us-east-1` pricing API endpoint regardless of deployment region.

## Installation

From the project directory, without a virtual environment:

```sh
python -m pip install --user -e .
```

On systems that prohibit user installs into an externally managed Python, use `pipx install --editable .` (if supported by your pipx version), or install in an environment managed by your organization. A virtual environment is not required by the application, although pipx uses one internally. For Windows use `py -m pip install --user -e .`. If the `cloud-architect` script is not on PATH, use `python -m src.cli` from this directory.

Configure both models using environment variables in your shell. For example, in Linux/macOS:

```sh
export LLM_BASE_URL="https://api.openai.com/v1"
export LLM_MODEL="your-research-model"
export LLM_API_KEY="your-research-key"
export REVIEW_LLM_BASE_URL="https://your-second-openai-compatible-endpoint/v1"
export REVIEW_LLM_MODEL="your-review-model"
export REVIEW_LLM_API_KEY="your-review-key"
```

In Windows Command Prompt, use `set LLM_BASE_URL=https://api.openai.com/v1` and similarly `set NAME=value` for the other five variables. An OpenAI-compatible endpoint is required; Anthropic's native Messages API is not supported directly. Never commit credentials or paste them into the form. Check endpoint privacy, data retention and cost policies. The full business case, constraints, architecture, retrieved source indexes and pricing evidence are transmitted to the configured model endpoints. Only supply information you are authorized to share.

## Usage

```sh
python -m src.cli
```

Enter the business case first, choose an output parent (default `~/agentic-cloud-architect`), and answer any clarification questions, including data residency and conventional versus creative design when missing. Review the scored comparison, confirm or override the provider (an override needs a reason), and inspect the diagram, pricing evidence and independent review. Answer yes to generate Terraform only after accepting the results. A unique timestamp-and-UUID folder is created for every run. It contains `requirements.json`, `result.json`, `architecture.png`, and, if requested, `terraform/` and `terraform.zip`.

To refine a previous run:

```sh
python -m src.cli --requirements /path/to/previous/requirements.json
```

The previous prompt, fields and clarifications are retained; you can replace the business case. Edit a copy of the JSON to change other saved constraints before importing it. Each rerun creates a fresh output directory.

### Web interface quickstart

Set the environment variables above in the same terminal, then:

```sh
python -m uvicorn src.web.server:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. Fill in the business case and any known constraints, or import a previous `requirements.json`. Respond to clarification and provider-approval cards. Review the results before using the Terraform button. The browser streams progress using SSE. The server is designed **only for local single-user use**: it has no authentication and must not be exposed on a network or behind a public proxy. Sessions/checkpoints are held in memory and disappear on restart; output files remain on disk. The output path is interpreted on the server host.

## Reference updates

```sh
python -m src.cli update-references
```

The updater fetches official AWS, Azure and Google Cloud framework and service catalog pages, writing attributed YAML-frontmatter Markdown **indexes** with page headings and links to `references/generated/`. The same update runs during each evaluation, so a failed update is reported rather than silently using stale information. These are entry-point indexes, not complete framework documentation or a comprehensive service inventory. Follow their official links for the full guidance, licensing and current details; the model sees the indexes, not the entire sites.

## Fetch service catalogs and prices

These are separate, on-demand CLI commands; neither needs LLM credentials, and neither changes the architecture workflow or its existing pricing lookup. They fetch **public billing catalog** entries from the provider APIs, not a complete list of all cloud products or region availability:

```sh
python -m src.cli fetch-services --provider aws
python -m src.cli fetch-services --provider azure
python -m src.cli fetch-services --provider gcp
```

AWS uses [DescribeServices](https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_pricing_DescribeServices.html) and returns price-list service codes and supported attribute names. GCP uses [Cloud Billing Catalog list services](https://cloud.google.com/billing/docs/reference/rest/v1/services/list) and returns service IDs and display names. Azure has no separate service-list endpoint in its Retail Prices API: its list is deduplicated from **all pages of retail price meters**, and can take a very long time and consume considerable bandwidth. These billing catalogs may omit non-billable products or offerings not exposed by the APIs. A service's presence does not establish availability in a particular region.

Use the returned identifier/name and an exact region code to fetch prices for one service:

```sh
python -m src.cli fetch-prices --provider aws --service AmazonEC2 --region us-east-1
python -m src.cli fetch-prices --provider azure --service "Virtual Machines" --region eastus
python -m src.cli fetch-prices --provider gcp --service "Compute Engine" --region us-central1
```

The AWS argument is a Price List `ServiceCode`; Azure requires the exact retail `serviceName` and ARM region name; GCP accepts a catalog display name or `services/...` ID. For GCP, region filtering uses the SKU's explicit `serviceRegions`: global, multi-region, or otherwise indirectly applicable SKUs may be excluded. AWS filtering uses the `regionCode` attribute and likewise can exclude products without that attribute. Empty results are reported as an error. For GCP's service-ID disambiguation, use the ID returned by `fetch-services`.

All pages are fetched. The default destination is `~/agentic-cloud-architect/catalogs/<provider>-services.jsonl` or `<provider>-prices.jsonl`; use `--output /path/to/file.jsonl` to override it. The first JSON Lines record contains the provider, query and UTC retrieval time; subsequent records contain the unmodified provider price records, or normalized service identifiers. Files are replaced only after a successful complete fetch. Large services can produce very large price files. Re-running a command fetches current API data and replaces its destination; archives are the user's responsibility.

AWS requires credentials with `pricing:DescribeServices` and `pricing:GetProducts` permissions, and uses the `us-east-1` pricing API endpoint. GCP requires the Cloud Billing API enabled and Application Default Credentials (for example `gcloud auth application-default login` with an appropriate quota project); access and quotas depend on your project. Azure's public Retail Prices API requires no credentials. Check the provider's [AWS Price List](https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_pricing_GetProducts.html), [Azure Retail Prices](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices), and [GCP SKU API](https://cloud.google.com/billing/docs/reference/rest/v1/services.skus/list) documentation for access and pricing semantics. The API responses are list prices, not account-specific billing or total estimates; check units, tiers, effective dates, currency, discounts, taxes and applicability. GCP documents that latest SKU prices can be up to 12 hours old.

## Terraform review

Generated files are untrusted drafts. Inspect all modules, provider sources, state configuration, network exposure, IAM, secrets, encryption, quotas, regions and costs before running Terraform. To validate after review, from the output `terraform` folder run `terraform init -backend=false`, `terraform fmt -check`, and `terraform validate`; initialization can download and execute provider plugins. A security scanner such as Checkov is recommended. No cloud resources are created by this application.

## Development and tests

Install the test extra with `python -m pip install --user -e '.[test]'`, then run `python -m pytest`. Model and pricing integrations are mocked in tests; actual end-to-end operation requires valid credentials, endpoints, Graphviz and network access.

## Uninstall

Run `python -m pip uninstall agentic-cloud-architect` (or `pipx uninstall agentic-cloud-architect` if installed with pipx). If desired, manually remove the project directory and individual generated run folders under your selected output parent. Delete only data you no longer need. Graphviz, Terraform, cloud SDK credentials, and other independently installed prerequisites are not removed automatically.
