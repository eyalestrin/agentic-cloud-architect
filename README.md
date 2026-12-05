# Agentic Cloud Architect

A local, requirements-first assistant with a CLI and browser interface. It compares AWS, Azure and Google Cloud on six common pillars, asks for provider approval, designs the selected architecture, looks up list-price candidates, and asks a second model to challenge the result. Terraform generation is optional and requires a separate affirmative action.

**Status and limitations:** This is a prototype, not an architecture audit, unbiasedness guarantee, cost quote, or production-ready infrastructure generator. Scores and generated recommendations are model judgments; independent model review does not prove correctness. Source indexes are not full offline copies of provider frameworks. Check the linked official documents, current service/region availability, security controls, compliance, prices and model output independently. Pricing APIs return candidate meters; an illustrative line estimate appears only when units match, and must be checked for SKU, tiers, usage and currency. No reliable total is asserted. AWS and Google pricing lookups may require cloud credentials; errors are shown in the results. Terraform is a draft and is **never applied or provider-initialized automatically**. HCL parsing and `terraform fmt -check` do not replace `terraform validate`, security scanning, or a manual review.

## Prerequisites

- Python 3.11 or later and pip. All subsequent `python` examples mean **`python3` on Linux/macOS** or **`py` in Windows Command Prompt**. Run `python3 --version` / `python3 -m pip --version` or `py --version` / `py -m pip --version` to check. Install pip or a compatible Python version using your OS's package manager or the official Python installer if necessary.
- Graphviz `dot` on PATH for PNG rendering. Install it using the commands below, reopen the terminal if needed, and run `dot -V`. Installing OS packages may require administrator privileges and configured package repositories.
- Internet access to the three cloud documentation sites, pricing APIs, your model endpoints, and (for the interface styling) Tailwind's CDN.
- Two distinct OpenAI-compatible chat-completions models supporting JSON-object responses. They may use different providers/endpoints; use genuinely independent providers where possible. Identical endpoint/model pairs are rejected, but different model names do not guarantee independence. Credentials must permit both models.
- Optional: Terraform CLI on PATH for formatting; the Google Cloud Billing Catalog API and Application Default Credentials for GCP pricing; AWS credentials with `pricing:GetProducts` for AWS Price List API access. Azure retail pricing is publicly accessible. AWS pricing uses the `us-east-1` pricing API endpoint regardless of deployment region.

Install Graphviz for the host OS:

| Platform | Command | Notes |
|---|---|---|
| Ubuntu | `sudo apt update && sudo apt install graphviz` | Install `python3` and `python3-pip` if needed. |
| Red Hat Enterprise Linux | `sudo dnf install graphviz` | Enable the appropriate Red Hat repositories; install Python 3.11+ and pip if needed. |
| macOS | `brew install graphviz` | Requires [Homebrew](https://brew.sh/). |
| Windows Command Prompt | `winget install --id Graphviz.Graphviz --exact` | Install [Python for Windows](https://www.python.org/downloads/windows/) and enable the Python launcher. Ensure the Graphviz `bin` directory is on PATH. |

On Ubuntu, run these as separate commands:

```sh
sudo apt update
sudo apt install graphviz
dot -V
```

Use the full `sudo apt install graphviz` command: `install graphviz` alone is not the package installer. When prompted, enter your Ubuntu user password; characters are not displayed while typing. If the password is rejected, check your keyboard layout and Caps Lock. If you have forgotten it or lack sudo access, contact your system administrator.

## Installation

Clone or download the project and run the matching command **from its root directory**:

```sh
# Ubuntu, Red Hat and macOS
python3 architect.py install
```

```bat
:: Windows Command Prompt
py architect.py install
```

The installer uses pip's `--target` to place dependencies in `.architect-deps/` inside this checkout. It does **not** create a virtual environment, change system Python, or require `--break-system-packages` or `sudo`. It downloads binary wheels only; installation fails explicitly if compatible wheels are unavailable for your Python or platform. The checkout must remain in place and writable. Use the same Python implementation, major/minor version and machine architecture for installation and execution; after changing them, uninstall and reinstall. To refresh dependencies, run `python3 architect.py uninstall` followed by `python3 architect.py install` (or use `py` on Windows). This removes only the recognized project-local dependencies before reinstalling.

For all remaining `python architect.py` examples, substitute **`python3`** on Linux/macOS or **`py`** in Windows Command Prompt, and run from the project root. The launcher loads the project-local dependencies; direct `python -m src.cli` does not use this installation.

Configure both models using environment variables in your shell. For example, in Linux/macOS:

```sh
export LLM_BASE_URL="https://api.openai.com/v1"
export LLM_MODEL="your-research-model"
export LLM_API_KEY="your-research-key"
export REVIEW_LLM_BASE_URL="https://your-second-openai-compatible-endpoint/v1"
export REVIEW_LLM_MODEL="your-review-model"
export REVIEW_LLM_API_KEY="your-review-key"
```

In Windows Command Prompt:

```bat
set "LLM_BASE_URL=https://api.openai.com/v1"
set "LLM_MODEL=your-research-model"
set "LLM_API_KEY=your-research-key"
set "REVIEW_LLM_BASE_URL=https://your-second-openai-compatible-endpoint/v1"
set "REVIEW_LLM_MODEL=your-review-model"
set "REVIEW_LLM_API_KEY=your-review-key"
```

These settings last for the current terminal session. An OpenAI-compatible endpoint is required; Anthropic's native Messages API is not supported directly. Never commit credentials or paste them into the form. Check endpoint privacy, data retention and cost policies. The full business case, constraints, architecture, retrieved source indexes and pricing evidence are transmitted to the configured model endpoints. Only supply information you are authorized to share.

## Usage

```sh
python architect.py
```

Enter the business case first, choose an output parent (default `~/agentic-cloud-architect` on Linux/macOS or `C:\Users\<username>\agentic-cloud-architect` on a typical Windows installation), and answer any clarification questions, including data residency and conventional versus creative design when missing. The default uses the current user's home directory, which may differ from these examples. Review the scored comparison, confirm or override the provider (an override needs a reason), and inspect the diagram, pricing evidence and independent review. Answer yes to generate Terraform only after accepting the results. A unique timestamp-and-UUID folder is created for every run. It contains `requirements.json`, `result.json`, `architecture.png`, and, if requested, `terraform/` and `terraform.zip`.

To refine a previous run:

```sh
python architect.py --requirements /path/to/previous/requirements.json
```

On Windows, for example: `py architect.py --requirements "C:\Users\yourname\agentic-cloud-architect\run-folder\requirements.json"`. Quote paths containing spaces. The previous prompt, fields and clarifications are retained; you can replace the business case. Edit a copy of the JSON to change other saved constraints before importing it. Each rerun creates a fresh output directory.

### Web interface quickstart

Set the environment variables above in the same terminal, then:

```sh
python architect.py web
```

Open <http://127.0.0.1:8000>. Fill in the business case and any known constraints, or import a previous `requirements.json`. Respond to clarification and provider-approval cards. Review the results before using the Terraform button. The browser streams progress using SSE. The server is designed **only for local single-user use**: it has no authentication and must not be exposed on a network or behind a public proxy. Sessions/checkpoints are held in memory and disappear on restart; output files remain on disk. The output path is interpreted on the server host.

## Use inside an AI assistant

The same workflow is available as a **local stdio MCP server** for VS Code with GitHub Copilot, Google Antigravity, Claude Code, Claude Desktop and AWS Kiro. This is a tool integration, not a native extension or a replacement for the host's own model. The MCP server independently calls the two configured OpenAI-compatible endpoints; a Copilot, Claude, Gemini or Kiro subscription **does not** provide those API credentials automatically. It uses the same Graphviz, pricing, skill files and Terraform tools as the CLI. The host model sees tool inputs and results as part of the chat; check its data-handling policies too.

### Common setup

1. Install the project and prerequisites as described above, in the environment where the host will run the server. Keep the checkout in place; the launcher uses its code and skill files. When dependencies change, uninstall and reinstall the project-local dependencies.
2. Set `LLM_MODEL`, `LLM_API_KEY`, `REVIEW_LLM_MODEL`, `REVIEW_LLM_API_KEY`, and, if needed, `LLM_BASE_URL` and `REVIEW_LLM_BASE_URL` for the **server process**, not just the chat session. The defaults for both base URLs are `https://api.openai.com/v1`. The model/endpoint combinations must differ. Configure AWS/GCP credentials separately when using their billing APIs.
3. Find the **absolute path of the same Python interpreter used for installation**:

   ```sh
   python3 -c "import sys; print(sys.executable)"
   ```

   In Windows Command Prompt use `py -c "import sys; print(sys.executable)"`. Use that full path as the MCP command. Also find the absolute path of this checkout's `architect.py` (for example with `pwd` on Linux/macOS or `cd` in Windows Command Prompt). Windows paths in JSON need doubled backslashes, for example `"C:\\Users\\you\\project\\architect.py"`, or use forward slashes.
4. Configure the host as described below, trust the local server, and enable its tools. For graphical apps, environment variables exported in a terminal might not reach the application. Start the app with those variables or use its private MCP environment configuration. A typical personal config entry is:

   ```json
   {
     "mcpServers": {
       "cloud-architect": {
         "command": "/absolute/path/to/python3",
         "args": ["/absolute/path/to/agentic-cloud-architect/architect.py", "mcp"],
         "env": {
           "LLM_MODEL": "your-research-model",
           "LLM_API_KEY": "your-research-key",
           "REVIEW_LLM_MODEL": "your-review-model",
           "REVIEW_LLM_API_KEY": "your-review-key",
           "LLM_BASE_URL": "https://api.openai.com/v1",
           "REVIEW_LLM_BASE_URL": "https://your-second-openai-compatible-endpoint/v1"
         }
       }
     }
   }
   ```

   Replace the placeholders. When adding to an existing configuration, merge only the `cloud-architect` entry into its existing `mcpServers` object; don't overwrite other servers. Some hosts support secure environment-variable references: prefer those where available. If a host requires literal keys in its personal config, that file contains plaintext secrets: restrict its permissions, never commit or share it, and remove the keys on uninstall. Do **not** put secrets in project-scoped configuration, chat, or a terminal command recorded in shell history. Keep tool approvals enabled; do not auto-approve this server.
5. In a new chat, request: **“Use the cloud-architect MCP tool `architect_status` to check the connection.”** Inspect the tool call and its `ready` response; a conversational answer alone does not confirm the integration.

### Connect each host

- **VS Code / GitHub Copilot:** Select the Copilot session target, open **Chat: Open Customizations → MCP Servers → Add Server**, choose **Command (stdio)**, and enter the Python command followed by the absolute path to `architect.py` and `mcp`. Choose a personal destination. Alternatively add the entry above to `~/.copilot/mcp-config.json` (or `$COPILOT_HOME/mcp-config.json`); the Copilot format also supports `"type": "stdio"` and `"tools": ["*"]`. The workspace `.mcp.json` is shareable, so never put credentials there. Use [VS Code's MCP guide](https://code.visualstudio.com/docs/agent-customization/mcp-servers) if the UI differs.
- **Google Antigravity:** In the IDE agent panel select **… → MCP Servers → Manage MCP Servers → View raw config** and merge the entry above into the personal `~/.gemini/config/mcp_config.json`, or use a workspace `.agents/mcp_config.json` without credentials. The app also exposes MCP management under **Customizations → Installed**. Add `"timeoutSeconds": 600` to the server entry if long-running architecture calls time out. See [Antigravity MCP documentation](https://antigravity.google/docs/mcp/).
- **Claude Code:** From a terminal where the model variables are set, register the server in user scope, substituting the interpreter path (quote paths with spaces):

  ```sh
  claude mcp add --scope user --transport stdio cloud-architect -- /absolute/path/to/python3 /absolute/path/to/agentic-cloud-architect/architect.py mcp
  claude mcp list
  ```

  On Windows, use the absolute Python executable path in double quotes. Open Claude Code and use `/mcp` to inspect the connection. Alternatively add the entry to a supported personal configuration. See [Claude Code MCP setup](https://code.claude.com/docs/en/mcp).
- **Claude Desktop:** Open **Settings → Developer → Edit Config**, merge the entry above, save, then fully quit and restart Claude Desktop. Its personal configuration is `~/Library/Application Support/Claude/claude_desktop_config.json` on macOS, `%APPDATA%\\Claude\\claude_desktop_config.json` on Windows, or `~/.config/Claude/claude_desktop_config.json` on Linux. Check the connector/tool list and approve the local server. See [connecting local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers).
- **AWS Kiro IDE:** Open the command palette and select **Kiro: Open user MCP config (JSON)**, then merge the entry above into `~/.kiro/settings/mcp.json`. Kiro can reference approved environment variables in its `env` fields; approve those variables when prompted. Keep `autoApprove` empty. Save to reconnect. For workspace-only setup use `.kiro/settings/mcp.json` without secrets. See [Kiro MCP configuration](https://kiro.dev/docs/mcp/configuration/).

### Run the workflow in chat

Ask the host: “Use cloud-architect to design a solution for my business case. Ask me for the case and output folder first; show me each approval step.” Supply the business case, the output parent or the home-directory default, and consent to sending the requirements to the configured model endpoints. Answer the questions the tool returns. The server then returns the weighted comparison; explicitly choose a provider and give a reason for overriding the recommendation. Review the result, independent-model critique, price candidates and PNG path before requesting Terraform. The generated `requirements.json`, `result.json`, diagram and optional Terraform ZIP are stored in the per-run output folder on the server host.

The tools require explicit confirmation fields before model data sharing, provider selection, and Terraform generation, but those fields are supplied by the host assistant and **cannot independently prove user consent**. Review and approve tool calls in the host, keep auto-approval disabled, and reject calls that don't reflect your wishes. Terraform is never applied. The model calls and reference/price lookups may take several minutes; some hosts need their MCP tool timeout increased.

Sessions are held in the MCP server process. If the host restarts or disconnects it, a paused session cannot be resumed; start a new one. Saved output files remain. This integration is tested with an MCP client and mocked models, not with every host application's UI or live provider account.

### Remove a host integration

Remove only the `cloud-architect` MCP entry from the same personal or workspace configuration used to install it, then restart/reconnect the host. In VS Code use **MCP Servers → Uninstall** or remove the entry; in Antigravity use **MCP Servers → Delete** or remove the entry; in Claude Desktop edit the Developer config; and in Kiro remove the entry from its MCP config. For Claude Code registered with the command above, run `claude mcp remove cloud-architect --scope user`. Remove any keys placed in host configuration and revoke/rotate them if exposed. These steps disconnect the integration but do not delete the Python package, checkout, credentials managed elsewhere, or output; see **Uninstall** below for those steps.

## Reference updates

```sh
python architect.py update-references
```

The updater fetches official AWS, Azure and Google Cloud framework and service catalog pages, writing attributed YAML-frontmatter Markdown **indexes** with page headings and links to `references/generated/`. The same update runs during each evaluation, so a failed update is reported rather than silently using stale information. These are entry-point indexes, not complete framework documentation or a comprehensive service inventory. Follow their official links for the full guidance, licensing and current details; the model sees the indexes, not the entire sites.

## Fetch service catalogs and prices

These are separate, on-demand CLI commands; neither needs LLM credentials, and neither changes the architecture workflow or its existing pricing lookup. They fetch **public billing catalog** entries from the provider APIs, not a complete list of all cloud products or region availability:

```sh
python architect.py fetch-services --provider aws
python architect.py fetch-services --provider azure
python architect.py fetch-services --provider gcp
```

AWS uses [DescribeServices](https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_pricing_DescribeServices.html) and returns price-list service codes and supported attribute names. GCP uses [Cloud Billing Catalog list services](https://cloud.google.com/billing/docs/reference/rest/v1/services/list) and returns service IDs and display names. Azure has no separate service-list endpoint in its Retail Prices API: its list is deduplicated from **all pages of retail price meters**, and can take a very long time and consume considerable bandwidth. These billing catalogs may omit non-billable products or offerings not exposed by the APIs. A service's presence does not establish availability in a particular region.

Use the returned identifier/name and an exact region code to fetch prices for one service:

```sh
python architect.py fetch-prices --provider aws --service AmazonEC2 --region us-east-1
python architect.py fetch-prices --provider azure --service "Virtual Machines" --region eastus
python architect.py fetch-prices --provider gcp --service "Compute Engine" --region us-central1
```

The AWS argument is a Price List `ServiceCode`; Azure requires the exact retail `serviceName` and ARM region name; GCP accepts a catalog display name or `services/...` ID. For GCP, region filtering uses the SKU's explicit `serviceRegions`: global, multi-region, or otherwise indirectly applicable SKUs may be excluded. AWS filtering uses the `regionCode` attribute and likewise can exclude products without that attribute. Empty results are reported as an error. For GCP's service-ID disambiguation, use the ID returned by `fetch-services`.

All pages are fetched. The default destination is `<home>/agentic-cloud-architect/catalogs/<provider>-services.jsonl` or `<provider>-prices.jsonl`. Use `--output /path/to/file.jsonl` on Linux/macOS or `--output "C:\path\to\file.jsonl"` on Windows to override it. The first JSON Lines record contains the provider, query and UTC retrieval time; subsequent records contain the unmodified provider price records, or normalized service identifiers. Files are replaced only after a successful complete fetch. Large services can produce very large price files. Re-running a command fetches current API data and replaces its destination; archives are the user's responsibility.

AWS requires credentials with `pricing:DescribeServices` and `pricing:GetProducts` permissions, and uses the `us-east-1` pricing API endpoint. GCP requires the Cloud Billing API enabled and Application Default Credentials (for example `gcloud auth application-default login` with an appropriate quota project); access and quotas depend on your project. Azure's public Retail Prices API requires no credentials. Check the provider's [AWS Price List](https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_pricing_GetProducts.html), [Azure Retail Prices](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices), and [GCP SKU API](https://cloud.google.com/billing/docs/reference/rest/v1/services.skus/list) documentation for access and pricing semantics. The API responses are list prices, not account-specific billing or total estimates; check units, tiers, effective dates, currency, discounts, taxes and applicability. GCP documents that latest SKU prices can be up to 12 hours old.

## Terraform review

Generated files are untrusted drafts. Inspect all modules, provider sources, state configuration, network exposure, IAM, secrets, encryption, quotas, regions and costs before running Terraform. To validate after review, from the output `terraform` folder run `terraform init -backend=false`, `terraform fmt -check`, and `terraform validate`; initialization can download and execute provider plugins. A security scanner such as Checkov is recommended. No cloud resources are created by this application.

## Development and tests

From the project root:

```sh
# Ubuntu, Red Hat and macOS
python3 architect.py install --test
dot -V
python3 architect.py test
```

```bat
:: Windows Command Prompt
py architect.py install --test
dot -V
py architect.py test
```

If you already installed without `--test`, run `architect.py uninstall` before reinstalling with `--test`; use the platform's Python command for both. The PNG test is skipped when `dot` is unavailable; installing Graphviz and verifying `dot -V` ensures it runs. The tests exercise filesystem paths with spaces, Unicode requirements, CLI startup, web workflow and catalog lookups. Model and pricing integrations are mocked; a successful test suite does not validate real credentials or live cloud/model APIs.

The GitHub Actions workflow runs the suite on GitHub-hosted Ubuntu, Windows and macOS runners with Python 3.11 and 3.12, plus a Red Hat UBI 10 container with its system Python. UBI is RHEL-derived but is not a full RHEL host installation. The workflow checks Graphviz before the suite, so the real PNG test cannot silently pass by skipping it. GitHub's `-latest` images are its current stable images, not necessarily the newest OS releases. Check the Actions results for the platforms actually tested; adding the workflow alone does not certify them.

## Uninstall

Run `python3 architect.py uninstall` on Linux/macOS or `py architect.py uninstall` in Windows Command Prompt. This removes only the recognized `.architect-deps/` directory; it refuses to remove an unrecognized directory or symlink. If you previously used the old editable pip or pipx installation, remove that separately using its original package manager. If desired, manually remove the project directory and individual generated run folders under your selected output parent. Delete only data you no longer need. Graphviz, Terraform, cloud SDK credentials, and other independently installed prerequisites are not removed automatically.
