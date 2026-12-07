# Agentic Cloud Architect

A local, requirements-first assistant with a VS Code webview and MCP integration. It orchestrates provider-specific analysis and evidence tasks, compares AWS, Azure and Google Cloud on six common pillars, and uses a second model to challenge the comparison before provider approval and the selected design afterward. Terraform generation is optional and requires a separate affirmative action.

**Quick Start:** See [QUICKSTART.md](./QUICKSTART.md) for the fastest way to get started with the VS Code webview.

**Having issues?** Check the [Troubleshooting](#troubleshooting) section below, or see [TROUBLESHOOTING_EMPTY_RESPONSE.md](./TROUBLESHOOTING_EMPTY_RESPONSE.md) for detailed guides.

Choose your approach:
- **VS Code webview** - Select VS Code models in the interface; see [VS Code webview setup](#vs-code-webview-setup)
- **VS Code + Copilot** (most integrated) - Configure the MCP server and use in chat - see [IDE host-model quickstart](#ide-host-model-quickstart)

**Status and limitations:** This is a prototype, not an architecture audit, unbiasedness guarantee, cost quote, or production-ready infrastructure generator. Scores and generated recommendations are model judgments; independent model review does not prove correctness. Source indexes are not full offline copies of provider frameworks. Check the linked official documents, current service/region availability, security controls, compliance, prices and model output independently. Pricing APIs return candidate meters; an illustrative line estimate appears only when units match, and must be checked for SKU, tiers, usage and currency. No reliable total is asserted. AWS and Google pricing lookups may require cloud credentials; errors are shown in the results. Terraform is a draft and is **never applied or provider-initialized automatically**. HCL parsing and `terraform fmt -check` do not replace `terraform validate`, security scanning, or a manual review.

## Prerequisites

- Python 3.11 or later and pip. Run `python3 --version` / `python3 -m pip --version` on Linux/macOS or `py --version` / `py -m pip --version` on Windows to check. For installation from the VS Code PowerShell terminal, see [Install Python on Windows with PowerShell](./SETUP_GUIDE.md#install-python-on-windows-with-powershell).
- Graphviz `dot` for PNG rendering. Install it using the commands below and run `dot -V`; on Windows the agent can also find standard Graphviz installations when they are absent from its PATH. See [Graphviz troubleshooting](#graphviz-not-found). Installing OS packages may require administrator privileges and configured package repositories.
- Internet access to the three cloud documentation sites, pricing APIs, and remote model endpoints when used. Local Ollama inference does not require an internet connection once the models are downloaded.
- MCP endpoint mode needs two OpenAI-compatible chat-completions models supporting JSON-object responses and the appropriate credentials. The VS Code webview uses available VS Code models instead; MCP host mode requires a host that supports model sampling and supplies two distinct reported model IDs. Different IDs do not guarantee independent review. Model responses may be raw JSON or a single Markdown JSON code block; they must still pass schema validation.
- Optional: Terraform CLI on PATH for formatting; the Google Cloud Billing Catalog API and Application Default Credentials for GCP catalog and pricing; AWS credentials with `pricing:DescribeServices`, `pricing:GetProducts`, and `ec2:DescribeRegions` for AWS evidence. Azure retail pricing is publicly accessible. See [Secure cloud API access](#secure-cloud-api-access) for credential setup. AWS pricing uses the `us-east-1` pricing API endpoint regardless of deployment region. Unavailable evidence is reported rather than silently replaced.

Install Graphviz for the host OS:

| Platform | Command | Notes |
|---|---|---|
| Ubuntu | [See Ubuntu commands below](#ubuntu-graphviz-installation) | Install `python3` and `python3-pip` if needed. |
| Red Hat Enterprise Linux | `sudo dnf install graphviz` | Enable the appropriate Red Hat repositories; install Python 3.11+ and pip if needed. |
| macOS | `brew install graphviz` | Requires [Homebrew](https://brew.sh/). |
| Windows Command Prompt | `winget install --id Graphviz.Graphviz --exact` | Install [Python for Windows](https://www.python.org/downloads/windows/) and enable the Python launcher. Ensure the Graphviz `bin` directory is on PATH. |

### Ubuntu Graphviz installation

Run each line as a complete command:

```sh
sudo apt update
sudo apt install graphviz
dot -V
```

Use the full `sudo apt install graphviz` command: `install` on its own is not the package installer. When prompted, enter your Ubuntu user password; characters are not displayed while typing. If the password is rejected, check your keyboard layout and Caps Lock. If you have forgotten it or lack sudo access, contact your system administrator.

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

The installer uses pip's `--target` to place dependencies in `.architect-deps/` inside this checkout. It does **not** create a virtual environment, change system Python, or require `--break-system-packages` or `sudo`. Do not create a virtual environment for this project: the launcher rejects virtual-environment interpreters for all commands, including uninstall and tests. Use a non-virtual-environment interpreter even if a virtual environment is active. It downloads binary wheels only; installation fails explicitly if compatible wheels are unavailable for your Python or platform. The checkout must remain in place and writable. Use the same Python implementation, major/minor version and machine architecture for installation and execution; after changing them, uninstall and reinstall. To refresh dependencies, run `python3 architect.py uninstall` followed by `python3 architect.py install` (or use `py` on Windows). This removes only the recognized project-local dependencies before reinstalling.

Run commands from the project root. Examples using `python3` are for Linux/macOS; use `py` in Windows Command Prompt. The launcher loads the project-local dependencies; direct `python3 -m src.cli` (or `py -m src.cli` on Windows) does not use this installation.

## Running the Agent

After installation, choose an interface:

### VS Code webview

The graphical interface runs inside VS Code; follow [VS Code webview setup](#vs-code-webview-setup). It does not require separate endpoint credentials or an MCP server.

### VS Code with MCP (IDE Integration)

Integrate with GitHub Copilot and VS Code—see [IDE host-model quickstart](#ide-host-model-quickstart) below.

## Choose how to run the agent

| How you run it | Model setup |
|---|---|
| **VS Code webview** | Select two available VS Code language models in the webview; see [setup](#vs-code-webview-setup). |
| **VS Code with Copilot** (host mode, MCP) | **No separate model endpoint or API key.** Follow the [IDE host-model quickstart](#ide-host-model-quickstart); skip the endpoint sections below. |
| **MCP endpoint mode** | Configure two model endpoints and their credentials, following [Choose model endpoints](#choose-model-endpoints). |

### VS Code webview setup

This mode opens the existing workflow inside VS Code and uses the VS Code Language Model API. It does not need `LLM_API_KEY` or an MCP server. It requires VS Code 1.90 or later, a trusted workspace, and at least two distinct models made available to extensions by VS Code. The models available to an extension may differ from the chat picker. VS Code may request model-access consent; account policies, quotas and charges apply.

1. If not already installed, install the project dependencies and Graphviz as described above, in the environment where the workspace runs. Open this project folder in VS Code. For a remote workspace, build and install the extension in the appropriate remote environment.
2. Install Node.js 22 or later and npm; for Windows PowerShell, see [Install Node.js on Windows with PowerShell](./SETUP_GUIDE.md#install-nodejs-on-windows-with-powershell). In the VS Code terminal, change to the project root (the folder containing `architect.py` and `vscode-extension`), replacing the example path below with your actual project path. Then build a fresh VSIX. VSIX files are not tracked by Git, and an existing file may be stale:

   ```sh
   # Linux/macOS
   cd /path/to/agentic-cloud-architect
   npm ci --prefix vscode-extension
   npm run package --prefix vscode-extension
   ```

   ```powershell
   # Windows PowerShell
   Set-Location -LiteralPath 'C:\path\to\agentic-cloud-architect'
   npm.cmd ci --prefix vscode-extension
   npm.cmd run package --prefix vscode-extension
   ```

   `npm ci` installs build dependencies, and `npm run package` creates the VSIX; neither installs the extension in VS Code. If `npm ci` reports a missing lockfile, check that the terminal is in the project root and that `vscode-extension/package-lock.json` exists. The lockfile is tracked in the repository; if it is missing, restore it from the correct checkout before retrying.

3. Open the Extensions view, select **... → Install from VSIX...**, and choose `vscode-extension/agentic-cloud-architect-0.1.2.vsix`. This also updates an older installation. In a remote workspace, install it on the workspace host when prompted. Reload VS Code if requested.
4. On Windows, bare `python` and `python3` settings use `py -3` to avoid Microsoft Store app execution aliases. Install the project dependencies with that same Python version (`py -3 architect.py install`). If you used another interpreter, set **Cloud Architect: Python** to its absolute path in VS Code settings.
5. Open the Command Palette (`Ctrl+Shift+P` on Windows/Linux, `Cmd+Shift+P` on macOS), run **Cloud Architect: Open with VS Code Models**, and approve VS Code's access request if shown. Select different research and review models in the webview. Review the data-sharing notice before starting.

If the command is missing, search for `Cloud Architect` in the Command Palette and check that **Agentic Cloud Architect** is installed and enabled for the current window, including on the remote workspace host if applicable. Build and install the fresh VSIX as in steps 2–3, then run **Developer: Reload Window**. **Developer: Show Running Extensions** can confirm that the extension activated. The command appears independently of model availability; model access is checked after opening it.

Closing the webview stops its local Python server and model bridge. Both listen only on loopback and use a temporary token; they are not intended to isolate mutually untrusted processes running as the same OS user. Inputs and generated architecture are sent to the selected model providers. Model responses must match the requested JSON schema; invalid responses and unavailable models are reported, not silently replaced. Different model IDs do not guarantee independent review. This integration is tested with mock VS Code model responses, not a live Copilot account.

### IDE host-model quickstart

1. Install the project and Graphviz as described above, then open the project folder in VS Code. If you previously uninstalled the project dependencies, run the installation command again. Sign in to GitHub Copilot and select the **Copilot** session target. In a remote workspace or container, install the prerequisites where the MCP server will run.
2. In the VS Code terminal, find the absolute path of the **same Python interpreter used to install the project**:

   ```sh
   python3 -c "import sys; print(sys.executable)"
   ```

   On Windows Command Prompt, use `py -c "import sys; print(sys.executable)"`. Also find the absolute path of `architect.py` in your project folder. Use paths on the machine or remote environment where the server runs.
3. Open the Command Palette (`Ctrl+Shift+P` on Windows/Linux, `Cmd+Shift+P` on macOS), run **Chat: Open Customizations**, select **MCP Servers**, then **Add Server** in the **User** group. Choose **Command (stdio)** and enter the launch command, replacing both paths with your own:

   ```text
   "/absolute/path/to/python3" "/absolute/path/to/agentic-cloud-architect/architect.py" mcp
   ```

   On Windows, use the absolute path to the Python executable and the project file, for example `"C:\path\to\python.exe" "C:\path\to\agentic-cloud-architect\architect.py" mcp`. Name the server `cloud-architect`, select **Global → Copilot Global**, and review the server trust prompt. Host mode needs no `env` section or separate Gemini, Ollama, or OpenAI credentials, but must be explicitly requested in step 6. If the UI differs, see [VS Code's MCP guide](https://code.visualstudio.com/docs/agent-customization/mcp-servers) and [other host setup options](#connect-each-host).
4. Start a new Copilot chat and ask: **“Use the cloud-architect MCP tool `architect_status` to check the connection.”** Expand the tool call and verify it returns `status: ready`. This confirms the server connection, **not** whether the host supports model sampling.
5. To select the model for the **chat conversation**, use the model picker in the chat input field. Available models depend on your account and organization settings. This picker does **not** guarantee which models the host uses for the agent's separate research and review sampling requests.
6. In chat, enter:

   > Use cloud-architect in host model mode. First ask me for my business case, then ask for any missing residency and technology constraints, my output folder, and my preferred research and review models. Show each approval step.

   Give two distinct model preferences available to your host. Research handles requirements, provider specialists, comparison, architecture and optional Terraform; the review model critiques the comparison and the resulting design. These are two workflow roles, not a separate selection for every task. Inspect the `start_architecture` call: `model_source` must be `host`, and both `research_model_hint` and `review_model_hint` must contain your preferences. Confirm data sharing only if you agree, and approve tool and sampling requests only after reviewing them.
7. Answer the returned questions, review the scored comparison, evidence and first critique, and confirm the recommended provider or choose an alternative with a reason. Review the diagram, pricing evidence, second critique and reported model IDs before deciding whether to request Terraform. If the host reports the same ID for both roles, the run stops; restart with different preferences or use endpoint mode. Different IDs do not guarantee independent models.

The host chooses the actual models; preferences are hints, not guaranteed selections. A compatible sampling-capable host is required. This integration has been tested with mock MCP clients, **not** with a live VS Code/Copilot account, and may not be available in your session. See [host-mode limitations](#use-inside-an-ai-assistant).

MCP host mode is available **only through the MCP integration**; the VS Code webview uses the Language Model API instead. The host's own access, policies, quotas and possible charges apply; no separate API key is required by this agent in host mode.

## Choose model endpoints

**Skip this section when using the VS Code webview or IDE host mode.** These instructions apply only to MCP endpoint mode.

MCP endpoint mode needs a research model and a review model. You can use Gemini for both, local Ollama for both, or Gemini for one and Ollama for the other. The same endpoint/model pair is rejected; two model names on the same endpoint are accepted, but do not guarantee independent review or unbiased results. No OpenAI subscription is required for these choices. MCP host mode is an alternative; see [Use inside an AI assistant](#use-inside-an-ai-assistant).

The application requests Chat Completions with JSON-object mode and validates the returned object against its schema. Model access, JSON-mode behavior, response quality and free-tier limits vary; the examples below have not been tested end-to-end with live provider accounts or local models. If a response fails validation, try a different compatible model; always review the results.

### Option 1: Gemini API

1. Sign in to [Google AI Studio](https://aistudio.google.com/) and create a Gemini API key on the [API keys page](https://aistudio.google.com/apikey). Select your project, for example **Default Gemini project**; if a key name is requested, choose a descriptive name such as `cloud-architect`. Copy the actual secret **API key value**, not the key name, project name, project ID or project number. Keep it private; do not paste it into chat or commit it. See [Google's API key instructions](https://aistudio.google.com/docs/api-key).
2. Check [Gemini pricing](https://aistudio.google.com/docs/pricing) and your account's eligibility and rate limits. Selected models have a limited free tier; paid-tier usage may incur charges. Google states that free-tier content may be used to improve its products. Review the [terms](https://aistudio.google.com/docs/terms) before sending business information.
3. Configure two different model IDs available to your account. The examples below use `gemini-4-hydrogen` and `gemini-3.8-flash`; check current availability and pricing. Both use Google's [OpenAI-compatible endpoint](https://aistudio.google.com/docs/openai), not an OpenAI API key.

For Gemini in both stages, set these agent-specific variables:

| Variable | Value |
|---|---|
| `LLM_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai` |
| `LLM_MODEL` | Research model ID, for example `gemini-4-hydrogen` |
| `LLM_API_KEY` | The secret Gemini API key value from AI Studio |
| `REVIEW_LLM_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai` |
| `REVIEW_LLM_MODEL` | A different review model ID, for example `gemini-3.8-flash` |
| `REVIEW_LLM_API_KEY` | The same Gemini API key, if it can access the review model |

The project is associated with the key in Google AI Studio; the agent does not require the project name or ID as a model environment variable. The agent reads `LLM_API_KEY` and `REVIEW_LLM_API_KEY`, not `GEMINI_API_KEY` automatically. If Gemini is used only for research and Ollama for review, put the Gemini key in `LLM_API_KEY` and use the Ollama placeholder `ollama` for `REVIEW_LLM_API_KEY` instead.

On Ubuntu, Red Hat or macOS, in a terminal:

```sh
export LLM_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai"
export LLM_MODEL="gemini-4-hydrogen"
export REVIEW_LLM_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai"
export REVIEW_LLM_MODEL="gemini-3.8-flash"
LLM_API_KEY="$(python3 -c 'import getpass; print(getpass.getpass("Gemini API key: "))')"
export LLM_API_KEY
export REVIEW_LLM_API_KEY="$LLM_API_KEY"
```

When prompted for `Gemini API key:`, paste the secret key value and press Enter. It will not be displayed; the last command copies it into the review variable without asking again.

In Windows Command Prompt:

```bat
set "LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai"
set "LLM_MODEL=gemini-4-hydrogen"
set "REVIEW_LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai"
set "REVIEW_LLM_MODEL=gemini-3.8-flash"
set /p "LLM_API_KEY=Gemini API key: "
set "REVIEW_LLM_API_KEY=%LLM_API_KEY%"
```

The Windows prompt displays the key as you type; use a private screen or your organization's secret-management method. These commands reuse the same key for both models. Run the agent from the same terminal; settings are not automatically available in another terminal or graphical application.

### Option 2: local Ollama

1. Install Ollama using its official instructions for [Linux](https://docs.ollama.com/linux) (Ubuntu or Red Hat), [macOS](https://docs.ollama.com/macos), or [Windows](https://docs.ollama.com/windows). This is separate from the agent's installation and does not require a Python virtual environment. Check Ollama's OS, hardware, disk and model requirements.
2. Start the Ollama application or service. If no server is running, `ollama serve` starts it in a terminal; leave that terminal open and use another for the commands below. On Windows and macOS the application normally starts the server. Run `ollama list` to check the connection.
3. Download two **local**, non-cloud models. For example, on any supported OS:

   ```sh
   ollama pull qwen3:8b
   ollama pull gemma3:4b
   ollama list
   ```

   These downloads require several GB of disk space and additional memory to run. Choose models and sizes suitable for your hardware; smaller models may produce less reliable results. Keep Ollama running while using the agent. Its [OpenAI-compatible API](https://docs.ollama.com/api/openai-compatibility) supports JSON mode.

On Ubuntu, Red Hat or macOS, configure the models in the terminal where you run the agent:

```sh
export LLM_BASE_URL="http://localhost:11434/v1"
export LLM_MODEL="qwen3:8b"
export LLM_API_KEY="ollama"
export REVIEW_LLM_BASE_URL="http://localhost:11434/v1"
export REVIEW_LLM_MODEL="gemma3:4b"
export REVIEW_LLM_API_KEY="ollama"
```

In Windows Command Prompt:

```bat
set "LLM_BASE_URL=http://localhost:11434/v1"
set "LLM_MODEL=qwen3:8b"
set "LLM_API_KEY=ollama"
set "REVIEW_LLM_BASE_URL=http://localhost:11434/v1"
set "REVIEW_LLM_MODEL=gemma3:4b"
set "REVIEW_LLM_API_KEY=ollama"
```

`ollama` is a non-secret placeholder required by the agent; the local Ollama server ignores the API key. Keep the server bound to localhost. Local inference does not send prompts to a remote model provider, but the agent still accesses cloud documentation and pricing APIs. Ensure the model's context capacity is sufficient for the workflow; slow local inference can exceed the agent's 180-second request timeout.

To mix the options, configure Gemini for research as above, then replace only `REVIEW_LLM_BASE_URL`, `REVIEW_LLM_MODEL` and `REVIEW_LLM_API_KEY` with the Ollama review settings. Install Ollama and pull `gemma3:4b` first. The review receives the architecture and other workflow data locally; the research stage still sends its inputs to Gemini.

Downloaded Ollama models and Ollama itself are separate from this project. To remove an example model, run `ollama rm qwen3:8b` or `ollama rm gemma3:4b`; do so only if no other application needs it. For uninstalling Ollama, consult its OS-specific instructions above. The agent's uninstall command does not remove Ollama or its models.

### Obtain OpenAI API access (optional)

OpenAI is one option, not a requirement: the app can instead use other OpenAI-compatible Chat Completions endpoints that support JSON-object output. A GitHub Copilot or ChatGPT subscription does not automatically provide API access. OpenAI API billing is separate from ChatGPT billing and API calls can incur charges.

To use OpenAI for **both** stages:

1. Sign in or create an account on the [OpenAI API platform](https://platform.openai.com/). Select an organization and project, or ask your organization's administrator for access.
2. Check [API billing](https://platform.openai.com/settings/organization/billing/overview) and add a payment method or credits if required for your account. Review [API pricing](https://developers.openai.com/api/docs/pricing) and your organization's [project spending controls](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform) before running the agent.
3. On the [API keys page](https://platform.openai.com/api-keys), create a secret key for a project that can access your chosen models. Copy it securely when shown; the full key is only displayed on creation. One key can be used for both stages if it has access to both models. Never share it, commit it, or put it in chat.
4. Choose **two different model IDs** from the [OpenAI model list](https://developers.openai.com/api/docs/models). Each must support Chat Completions with JSON-object mode (`response_format: {"type": "json_object"}`). Check availability to your project and current pricing. For example, `gpt-6.1-terra` and `gpt-6-luna` are documented as supporting Chat Completions and structured output; access and JSON-object behavior must still be verified for your account. Different models from the same provider are not fully independent; a second provider may offer a more independent review.
5. In the environment-variable examples below, use `https://api.openai.com/v1` for **both** base URLs, put the two model IDs in `LLM_MODEL` and `REVIEW_LLM_MODEL`, and put the key in both `LLM_API_KEY` and `REVIEW_LLM_API_KEY`. If using a different review provider, use that provider's compatible URL, model ID and key instead. The app reads these variable names, **not** `OPENAI_API_KEY` automatically. It rejects identical URL/model pairs and requires a nonempty key for each stage.

For Ubuntu Bash, you can enter one OpenAI key without displaying it or saving the typed key in shell history:

```bash
export LLM_BASE_URL="https://api.openai.com/v1"
export REVIEW_LLM_BASE_URL="https://api.openai.com/v1"
export LLM_MODEL="gpt-6.1-terra"
export REVIEW_LLM_MODEL="gpt-6-luna"
read -r -s -p "OpenAI API key: " LLM_API_KEY; echo
export LLM_API_KEY
export REVIEW_LLM_API_KEY="$LLM_API_KEY"
```

Run the agent in that same terminal. This example sends both stages to OpenAI and is not a guarantee of an unbiased review. Environment variables are available to the process and may be exposed to processes with sufficient access; use your organization's secret-management practices. If you enter literal keys in shell commands, they can be stored in shell history.

If authentication fails, check the key and project permissions; if a model is unavailable, check its ID and project access; if quota or billing errors occur, check API billing and limits. See [OpenAI's API-key guidance](https://help.openai.com/en/articles/4936850-where-do-i-find-my-openai-api-key) and [API billing guidance](https://help.openai.com/en/articles/9039756-billing-settings-in-chatgpt-vs-platform).

### Configure model environment variables

For other compatible providers, use these templates to configure both models in your shell. Replace every placeholder with the values for your providers; do not run the templates unchanged or after one of the examples above, since they overwrite the existing settings. Avoid typing literal keys into commands saved in shell history. For example, in Linux/macOS:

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

These settings last for the current terminal session. In endpoint mode, an OpenAI-compatible endpoint is required; Anthropic's native Messages API is not supported directly. Never commit credentials or paste them into the form. Check endpoint privacy, data retention and cost policies. The full business case, constraints, architecture, retrieved source indexes and pricing evidence are transmitted to the configured model endpoints. Only supply information you are authorized to share.

### VS Code webview quickstart

Open the [VS Code webview](#vs-code-webview-setup), select two models, and enter the business case and constraints or import a previous `requirements.json`. Respond to clarification and provider-approval cards, then review the results before requesting Terraform. Sessions are held in memory and disappear when the view closes; output files remain on the workspace host.

### Orchestration and evidence

The LangGraph orchestrator runs small, sequential tasks, not separate processes or independently hosted agents:

1. The requirements task collects and clarifies the business case; the reference task refreshes official framework and catalog indexes.
2. AWS, Azure and GCP specialist tasks use the selected research model to propose preliminary services and pricing queries. Separate deterministic service, region and pricing tasks query each provider. These preliminary proposals are not approved architecture designs.
3. The research model compares providers using the same requirement-based normalized pillar weights, and separately grades each provider against each of the AWS, Azure and Google Cloud frameworks. Framework grades are supplemental, can be unavailable when evidence is insufficient, and are not added to the weighted recommendation. The selected review model independently challenges the comparison and preliminary services; the research model then revises the assessment in light of that critique, retaining the original weights. Review the scores, recommendation, critique, model IDs and evidence; continue with the recommended provider or optionally override it with a reason. Tied providers are all recommendations, with the first preselected in the webview.
4. The research model designs only the approved provider, selecting diagram icons from the installed provider icon catalog; separate diagram and pricing tasks run, followed by a second challenge from the review model. Where no exact icon exists, a provider icon may represent the service. If the installed package lacks a Google Cloud Identity Platform icon, the IAM icon is used as a generic identity symbol and the substitution is reported. Terraform uses the research model for the approved provider only after a separate explicit request. Generated Terraform is never applied or initialized automatically.

The webview's model-list task queries the models available to VS Code extensions. MCP host mode instead uses model preferences supplied to the host; it cannot enumerate the host's available models. The host chooses actual models and must report distinct IDs.

Each assessment uses **targeted, bounded** lookups for at most five preliminary pricing queries per provider, rather than downloading complete provider catalogs. AWS service evidence uses Price List service codes and EC2 region data; Azure uses Retail Prices; GCP uses Billing Catalog services and SKUs. AWS and GCP service matching scans at most 1,000 catalog entries, and Azure/GCP region checks examine at most 100 meters or SKUs per query/service. These are incomplete billing/EC2 observations, not complete lists or proof that a service is available in a region. Empty matches, missing credentials, errors and reference refresh failures are reported in the evidence; the workflow continues with qualified conclusions and never uses stale reference indexes after a failed refresh. The selected design's component prices are looked up separately. For full available billing catalog exports, use [Fetch service catalogs and prices](#fetch-service-catalogs-and-prices).

Additional model and API calls can increase runtime, model charges, and cloud API usage. The proposed service identifiers and regions are sent to the corresponding provider APIs; requirements and collected evidence are sent to the selected models. Review provider permissions, quotas, data-sharing policies, and costs before running.

### Secure cloud API access

Cloud credentials are separate from model credentials. The agent uses the standard AWS and Google credential chains **in the process running the project**, not credentials supplied in chat. AWS credentials are needed for its pricing catalog and EC2 region checks; Google credentials are needed for its Billing Catalog checks. The Azure Retail Prices API used here is public: **do not provide Azure credentials** or run `az login` for these lookups. The agent does not retrieve account-specific bills or negotiated prices.

#### What changes with cloud credentials

**Disclaimer:** Cloud credentials improve access to specific evidence; they do not make the agent's answers complete, verified, or suitable as an audit or cost quote. The workflow can continue when cloud evidence is unavailable and may report **insufficient evidence**. Model access, an internet connection and successful provider reference downloads are still needed where applicable.

| Information | Without cloud provider credentials | With the required credentials and permissions |
|---|---|---|
| Requirements, comparison and design | The agent can clarify requirements, propose services and designs, compare providers, and review assumptions using the chosen models and available public reference indexes. These are model-generated judgments, not verified account facts. | The same workflow can incorporate the additional evidence below; credentials do not guarantee a defensible framework score or verify a design. |
| AWS | Public reference indexes may be available, but this implementation's AWS catalog, price and EC2 region calls fail without usable AWS credentials. | The agent can query bounded samples of Price List services and candidate list prices, and check proposed EC2 region codes and opt-in status. This does not establish service availability in a region. |
| Azure | It can query public Retail Prices service, region and candidate price records without credentials. | No additional Azure evidence is enabled by providing credentials: this implementation does not use them. A retail-price observation does not establish service availability. |
| Google Cloud | Public reference indexes may be available, but this implementation's Billing Catalog service, SKU, region and price calls require usable Google credentials. | The agent can query bounded samples of Billing Catalog services, SKU regions and candidate list prices, subject to API access and quotas. Missing SKUs or regions are not proof of unavailability. |
| Cost and account details | Azure candidate public list prices may be available; AWS and Google candidates are unavailable without their credentials. | AWS and Google candidate public list prices can also be available. The agent does **not** retrieve actual account resources, usage, bills, private prices or negotiated discounts. It does not produce a reliable total cost. |

The agent may calculate an illustrative line cost only when a candidate's unit matches the supplied quantity; it still requires verification of the correct SKU, usage period, tiers, currency, discounts and taxes. Authentication cannot correct missing workload requirements, an unmatched service or region, failed references, network errors, or incomplete bounded samples. Credentials may already be supplied implicitly by the local environment or an attached workload identity; check the process environment and identity rather than assuming no access.

#### Credential leakage and secure storage

**Treat cached tokens as secrets.** Someone who obtains an AWS SSO session token or Google ADC refresh token may be able to act as that identity until access is revoked or expires. Short-lived access reduces exposure but does not eliminate it; a Google ADC refresh token can obtain new access tokens. A compromised workstation or another process running as the same OS user can also use available credentials.

Prefer your organization's federated sign-in and short-lived credentials over long-lived access keys or service-account key files. Use a dedicated, least-privilege identity, require MFA where supported, and follow your organization's access and device policies. Never paste credentials into chat, the requirements form, source files, workspace configuration, logs, or shell commands. Restrict access to your OS account and local credential caches; other processes running as your user may be able to use them.

- Keep AWS SSO cache files under your user's `.aws` directory and the local ADC file in your user's Google Cloud configuration directory, outside the repository. On Windows these are normally `%USERPROFILE%\.aws\sso\cache` and `%APPDATA%\gcloud\application_default_credentials.json`; configurations can override their locations.
- Use a separate OS account, restrictive file and directory permissions, device encryption, and your organization's approved backup and endpoint-security policies. Do not copy caches into shared folders, containers, images, CI artifacts, screenshots or backups accessible to others. Encryption at rest does not protect against a process already running as your user.
- For unattended workloads, use a scoped workload identity or attached role/service account rather than a downloaded long-lived key. If a static secret is unavoidable, use an organization-approved secret manager with restricted access, auditing and rotation; never commit it or put it in a shareable project configuration. Do not assume a secret manager prevents misuse by an authorized process.
- If exposure is suspected, promptly notify your security team, revoke the affected sessions or credentials and rotate any exposed static keys through the provider, then review provider audit logs and access. Removing a leaked file or Git commit alone does not revoke the credential. Sign-out or revocation can affect other applications sharing that identity.

#### Install the cloud CLIs

Install the AWS CLI v2 and Google Cloud CLI on the machine or remote workspace where authentication will run. They are used for the interactive setup below; the agent itself uses Python cloud SDKs. Install only what you need, using your organization's approved software installation process.

**Windows:**

1. Download the [AWS CLI v2 Windows MSI](https://awscli.amazonaws.com/AWSCLIV2.msi), run it, and follow the installer prompts. See the [official AWS installation instructions](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) for supported systems and troubleshooting.
2. Download the [Google Cloud CLI Windows installer](https://dl.google.com/dl/cloudsdk/channels/rapid/GoogleCloudSDKInstaller.exe), run it, and follow the prompts. The installer is signed by Google LLC and can install its own bundled Python. See the [official Google Cloud CLI installation instructions](https://cloud.google.com/sdk/docs/install-sdk).
3. Open a new PowerShell terminal and verify the commands are available:

   ```powershell
   aws --version
   gcloud --version
   ```

   Check that AWS reports `aws-cli/2`. If a command is not found, restart the terminal or VS Code and check the installer's PATH guidance. Installation or PATH changes may require administrator approval.

**Linux and macOS:** Follow the platform-specific [AWS CLI v2 instructions](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) and [Google Cloud CLI instructions](https://cloud.google.com/sdk/docs/install-sdk), including their installer verification and prerequisites. Open a new terminal if required, then run `aws --version` and `gcloud --version`. For a remote workspace or container, install and authenticate in the environment where the agent runs, subject to your organization's security policies.

#### AWS: IAM Identity Center

1. Ask your AWS administrator for an IAM Identity Center permission set allowing `pricing:DescribeServices`, `pricing:GetProducts`, and `ec2:DescribeRegions`, with no write permissions. Confirm any organization policies and region restrictions also permit the calls. Install AWS CLI v2 on the machine or remote workspace that runs the agent.
2. Configure and sign in to a named profile. The interactive configuration asks for your organization's start URL, SSO region, account, and role; obtain these from your administrator. Use a new profile name to avoid overwriting an existing configuration.

   ```powershell
   aws configure sso --profile cloud-architect
   aws sso login --profile cloud-architect
   ```

3. Make that profile available to the **agent process** as `AWS_PROFILE=cloud-architect`. For a command started in the same PowerShell session, use:

   ```powershell
   $env:AWS_PROFILE = 'cloud-architect'
   ```

   For the VS Code webview, start VS Code with that environment after fully exiting existing VS Code instances, or use your organization's approved per-user environment setup and restart VS Code. For MCP, set the non-secret profile name in the host's **personal** server environment configuration, then restart/reconnect the server. An environment variable set only in an already-open VS Code terminal does not change the environment of the running extension or MCP server. For remote workspaces, configure and sign in in the environment where the Python process runs. Other AWS credential settings, including static credential environment variables, can take precedence; remove conflicting settings using your organization's approved procedure.

The CLI stores cached SSO tokens locally, so this avoids static access keys but does not eliminate sensitive local credential material. Protect the cache and reauthenticate when the session expires. On an AWS-hosted workload, prefer an appropriately scoped instance or task role instead of an interactive profile or access keys. See [AWS CLI IAM Identity Center configuration](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html) and the [Boto3 credential chain](https://boto3.amazonaws.com/v1/documentation/api/latest/guide/credentials.html).

#### Google Cloud: Application Default Credentials

1. Ask your Google Cloud administrator for access to a project with the Cloud Billing API enabled, an appropriate quota project and permissions for the catalog and quota usage. Install the Google Cloud CLI on the machine or remote workspace running the agent.
2. Sign in using Application Default Credentials (ADC), using your organization's approved federated account and MFA:

   ```powershell
   gcloud auth application-default login
   ```

   For an external identity provider, first follow your organization's [federated gcloud sign-in procedure](https://cloud.google.com/iam/docs/workforce-log-in-gcloud). If required, set an approved quota project with `gcloud auth application-default set-quota-project PROJECT_ID`. This is distinct from ordinary `gcloud auth login`. ADC uses a local credential file containing sensitive refresh-token material: protect the file and OS account, and never copy or commit it. An existing `GOOGLE_APPLICATION_CREDENTIALS` setting takes precedence over the local ADC file; check for conflicting configuration without displaying its contents.

For Google Cloud-hosted workloads, prefer an attached service account with minimal permissions; for supported external workloads, prefer Workload Identity Federation over a service-account key file. See [Application Default Credentials](https://cloud.google.com/docs/authentication/application-default-credentials) and [Cloud Billing access permissions](https://cloud.google.com/billing/docs/how-to/billing-access).

#### Check access and interpret results

Start a new assessment after authenticating and inspect `reference_status` and `provider_evidence` in the result, including each provider's service/region `error` and pricing `status`. After the design stage, `costs` contains the selected design's component pricing. The completed `result.json` and printable `analysis.pdf` are saved in a timestamped run folder under the chosen output directory. The PDF summarizes requirements, provider comparison, selected design, pricing evidence, and reviews, and includes the architecture diagram when available. If no output directory is chosen, the default parent is `%USERPROFILE%\agentic-cloud-architect` on Windows (typically `C:\Users\<your-username>\agentic-cloud-architect`), `~/agentic-cloud-architect` on macOS (typically `/Users/<your-username>/agentic-cloud-architect`), or `~/agentic-cloud-architect` on Linux (typically `/home/<your-username>/agentic-cloud-architect`). Review and redact sensitive details before sharing results or errors. To test the same catalog paths independently from the project root on Windows, run:

```powershell
py architect.py fetch-services --provider aws
py architect.py fetch-services --provider gcp
```

These commands write catalog files and check service-list access only; they do not prove region or price lookups work. The profile and ADC must be available to the process running each command. For other platforms and targeted price checks, see [Fetch service catalogs and prices](#fetch-service-catalogs-and-prices). An assessment's AWS region lookup also requires `ec2:DescribeRegions`.

Authentication alone does not guarantee complete evidence: lookups are bounded, service or region matches can be missing, and reference downloads or permissions may fail. Prices are public list-price candidates, not a verified total; check the SKU, usage, tiers, discounts and taxes. When access is no longer needed, use your organization's approved sign-out and revocation procedures. AWS SSO logout and Google ADC revocation may also affect other applications using the same login or credentials.

### Example output: architecture and review

This representative generated diagram shows a conventional WordPress design on AWS: Route 53 directs HTTPS traffic to an Application Load Balancer, which routes to WordPress EC2 instances across two Availability Zones; the instances use a Multi-AZ RDS for MySQL database and supporting storage, secrets, egress and monitoring services.

![Sample generated AWS architecture for WordPress](./docs/images/sample-wordpress-architecture.png)

The workflow uses two AI model roles: a research role that analyzes requirements, compares providers and designs the approved architecture, and a distinct review role that challenges the comparison and preliminary service choices before approval, then critiques the resulting design. The research role revises its comparison in light of the first critique; these are sequential workflow roles, not two separate autonomous processes. In this example, the reviewer calls out ambiguous traffic volume and availability requirements, unverified regional assumptions, and unavailable pricing evidence. Treat the result as a proposal to investigate, not a validated design: review its assumptions and sources, and verify current service availability, security, sizing and costs. Different model IDs do not guarantee independent or correct conclusions.

### Protecting generated results

The repository's `.gitignore` excludes timestamped run folders created directly in the repository root. For other output locations, set **Output parent directory** to a folder outside the repository; nested output folders are not covered by this rule. By default, the output parent is `%USERPROFILE%\agentic-cloud-architect` on Windows or `~/agentic-cloud-architect` on macOS and Linux. This default may itself be inside your repository if the repository is located in that folder.

Check `git status --short` before committing and `git ls-files -- path/to/result-folder` to check whether a folder is already tracked. Ignore rules do not remove files already staged or committed. If needed, use `git rm -r --cached -- path/to/result-folder` to stop tracking a specific folder without deleting its local files, then review the staged changes. This does not remove data from existing commits or remote history, and force-adding ignored files can still include them.

## Use inside an AI assistant

The same workflow is available as a **local stdio MCP server** for VS Code with GitHub Copilot, Google Antigravity, Claude Code, Claude Desktop and AWS Kiro. This is a tool integration, not a native extension. Choose either:

- **Endpoint mode (default):** the server calls the two configured OpenAI-compatible endpoints. An IDE subscription does not automatically supply their API credentials.
- **Host mode:** the server requests research and review completions from a sampling-capable MCP host. No separate model endpoint or API key is configured in the server. The host's own model access, policies, approvals, quotas and possible subscription or premium-request charges still apply.

Host mode is available only if the connected host advertises MCP sampling and supports the negotiated protocol's sampling flow; simply having an IDE subscription is not enough. VS Code documents [Copilot sampling support](https://code.visualstudio.com/api/extension-guides/ai/mcp#sampling), but actual availability depends on the session, host and account. Other listed hosts may not support it. MCP sampling is deprecated in newer protocol revisions and may be removed; use endpoint mode if it is unavailable. Host mode was tested with mock MCP clients, not a live Copilot or other IDE account.

The host controls model selection: the research and review names you give are **preferences**, not guaranteed choices. The server records the actual IDs reported by the host, fails if the host reports the same ID for both stages or changes the research model during the session, and does not silently fall back to another endpoint. Different IDs may still be aliases for the same underlying model and do not prove independence. The host must return a JSON object matching the requested schema; invalid or truncated responses fail. Check results and model identities yourself.

Both MCP modes use the same Graphviz, pricing, skill files and Terraform tools as the webview. The host model sees tool inputs and results as part of the chat; check its data-handling policies too.

### Common setup

1. Install the project and prerequisites as described above, in the environment where the host will run the server. Keep the checkout in place; the launcher uses its code and skill files. When dependencies change, uninstall and reinstall the project-local dependencies.
2. For **endpoint mode**, set `LLM_MODEL`, `LLM_API_KEY`, `REVIEW_LLM_MODEL`, `REVIEW_LLM_API_KEY`, and, if needed, `LLM_BASE_URL` and `REVIEW_LLM_BASE_URL` for the **server process**, not just the chat session. The defaults for both base URLs are `https://api.openai.com/v1`. The model/endpoint combinations must differ. For **host mode**, these model variables are not needed. Configure AWS/GCP credentials separately when using their billing APIs in either mode.
3. Find the **absolute path of the same Python interpreter used for installation**:

   ```sh
   python3 -c "import sys; print(sys.executable)"
   ```

   In Windows Command Prompt use `py -c "import sys; print(sys.executable)"`. Use that full path as the MCP command. Also find the absolute path of this checkout's `architect.py` (for example with `pwd` on Linux/macOS or `cd` in Windows Command Prompt). Windows paths in JSON need doubled backslashes, for example `"C:\\Users\\you\\project\\architect.py"`, or use forward slashes.
4. Configure the host as described below, trust the local server, and enable its tools. For graphical apps, environment variables exported in a terminal might not reach the application. The following personal configuration is sufficient for **host mode**:

   ```json
   {
     "mcpServers": {
       "cloud-architect": {
         "command": "/absolute/path/to/python3",
         "args": ["/absolute/path/to/agentic-cloud-architect/architect.py", "mcp"]
       }
     }
   }
   ```

   For **endpoint mode**, start the app with the variables or use its private MCP environment configuration. A typical personal config entry is:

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
- **Claude Code:** Register the server in user scope, substituting the interpreter path (quote paths with spaces). Set model variables in the terminal first only if using endpoint mode:

  ```sh
  claude mcp add --scope user --transport stdio cloud-architect -- /absolute/path/to/python3 /absolute/path/to/agentic-cloud-architect/architect.py mcp
  claude mcp list
  ```

  On Windows, use the absolute Python executable path in double quotes. Open Claude Code and use `/mcp` to inspect the connection. Alternatively add the entry to a supported personal configuration. See [Claude Code MCP setup](https://code.claude.com/docs/en/mcp).
- **Claude Desktop:** Open **Settings → Developer → Edit Config**, merge the entry above, save, then fully quit and restart Claude Desktop. Its personal configuration is `~/Library/Application Support/Claude/claude_desktop_config.json` on macOS, `%APPDATA%\\Claude\\claude_desktop_config.json` on Windows, or `~/.config/Claude/claude_desktop_config.json` on Linux. Check the connector/tool list and approve the local server. See [connecting local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers).
- **AWS Kiro IDE:** Open the command palette and select **Kiro: Open user MCP config (JSON)**, then merge the entry above into `~/.kiro/settings/mcp.json`. Kiro can reference approved environment variables in its `env` fields; approve those variables when prompted. Keep `autoApprove` empty. Save to reconnect. For workspace-only setup use `.kiro/settings/mcp.json` without secrets. See [Kiro MCP configuration](https://kiro.dev/docs/mcp/configuration/).

### Run the workflow in chat

For host mode, ask: **“Use cloud-architect in host model mode. Ask me for my business case, output folder, and research and review model preferences. Show each approval step.”** After providing your preferences, inspect the `start_architecture` tool call: it must include `model_source: "host"`, `research_model_hint` and `review_model_hint`. Approve sampling requests in the host when prompted. The host chooses the actual models; inspect the reported research model at each approval gate. If it cannot provide different reported IDs, the run stops. Restart with different preferences or use endpoint mode. Do not enter API keys in chat.

For endpoint mode, ask the host to use cloud-architect with configured endpoints; `model_source` defaults to `"endpoints"`. In either mode, supply the business case and output parent or home-directory default, and consent to sharing the data with the selected model services. Answer the questions the tool returns. The server then returns the weighted comparison; confirm the recommended provider or choose an alternative and give a reason. Review the result, reported models, critique, price candidates and PNG path before requesting Terraform. The generated `requirements.json`, `result.json`, `analysis.pdf`, diagram and optional Terraform ZIP are stored in the per-run output folder on the server host.

The tools require explicit confirmation fields before model data sharing, provider selection, and Terraform generation, but those fields are supplied by the host assistant and **cannot independently prove user consent**. Review and approve tool calls in the host, keep auto-approval disabled, and reject calls that don't reflect your wishes. Terraform is never applied. The model calls and reference/price lookups may take several minutes; some hosts need their MCP tool timeout increased.

Sessions are held in the MCP server process. If the host restarts or disconnects it, a paused session cannot be resumed; start a new one. Saved output files remain. This integration is tested with an MCP client and mocked models, not with every host application's UI or live provider account.

### Remove a host integration

Remove only the `cloud-architect` MCP entry from the same personal or workspace configuration used to install it, then restart/reconnect the host. In VS Code use **MCP Servers → Uninstall** or remove the entry; in Antigravity use **MCP Servers → Delete** or remove the entry; in Claude Desktop edit the Developer config; and in Kiro remove the entry from its MCP config. For Claude Code registered with the command above, run `claude mcp remove cloud-architect --scope user`. Remove any keys placed in host configuration and revoke/rotate them if exposed. These steps disconnect the integration but do not delete the Python package, checkout, credentials managed elsewhere, or output; see **Uninstall** below for those steps.

## Reference updates

```sh
python3 architect.py update-references
```

The updater fetches official AWS, Azure and Google Cloud framework and service catalog pages, writing attributed YAML-frontmatter Markdown **indexes** with page headings and links to `references/generated/`. The same update runs during each evaluation; a failed update is reported and the assessment continues without reference indexes rather than silently using stale information. The standalone command reports the failure and exits. These are entry-point indexes, not complete framework documentation or a comprehensive service inventory. Follow their official links for the full guidance, licensing and current details; the model sees the indexes, not the entire sites.

Reference downloads retry transient connection failures up to three total attempts, with 1- and 2-second pauses. If they still fail, the error identifies the source and URL. HTTP error responses are reported without retries.

## Fetch service catalogs and prices

These are separate, on-demand CLI commands; neither needs LLM credentials, and neither changes the architecture workflow or its existing pricing lookup. They fetch **public billing catalog** entries from the provider APIs, not a complete list of all cloud products or region availability:

```sh
python3 architect.py fetch-services --provider aws
python3 architect.py fetch-services --provider azure
python3 architect.py fetch-services --provider gcp
```

AWS uses [DescribeServices](https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_pricing_DescribeServices.html) and returns price-list service codes and supported attribute names. GCP uses [Cloud Billing Catalog list services](https://cloud.google.com/billing/docs/reference/rest/v1/services/list) and returns service IDs and display names. Azure has no separate service-list endpoint in its Retail Prices API: its list is deduplicated from **all pages of retail price meters**, and can take a very long time and consume considerable bandwidth. These billing catalogs may omit non-billable products or offerings not exposed by the APIs. A service's presence does not establish availability in a particular region.

Use the returned identifier/name and an exact region code to fetch prices for one service:

```sh
python3 architect.py fetch-prices --provider aws --service AmazonEC2 --region us-east-1
python3 architect.py fetch-prices --provider azure --service "Virtual Machines" --region eastus
python3 architect.py fetch-prices --provider gcp --service "Compute Engine" --region us-central1
```

The AWS argument is a Price List `ServiceCode`; Azure requires the exact retail `serviceName` and ARM region name; GCP accepts a catalog display name or `services/...` ID. For GCP, region filtering uses the SKU's explicit `serviceRegions`: global, multi-region, or otherwise indirectly applicable SKUs may be excluded. AWS filtering uses the `regionCode` attribute and likewise can exclude products without that attribute. Empty results are reported as an error. For GCP's service-ID disambiguation, use the ID returned by `fetch-services`.

All pages are fetched. The default destination is `<home>/agentic-cloud-architect/catalogs/<provider>-services.jsonl` or `<provider>-prices.jsonl`. Use `--output /path/to/file.jsonl` on Linux/macOS or `--output "C:\path\to\file.jsonl"` on Windows to override it. The first JSON Lines record contains the provider, query and UTC retrieval time; subsequent records contain the unmodified provider price records, or normalized service identifiers. Files are replaced only after a successful complete fetch. Large services can produce very large price files. Re-running a command fetches current API data and replaces its destination; archives are the user's responsibility.

AWS requires credentials with `pricing:DescribeServices` and `pricing:GetProducts` permissions, and uses the `us-east-1` pricing API endpoint. GCP requires the Cloud Billing API enabled and Application Default Credentials (for example `gcloud auth application-default login` with an appropriate quota project); access and quotas depend on your project. Azure's public Retail Prices API requires no credentials. Check the provider's [AWS Price List](https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_pricing_GetProducts.html), [Azure Retail Prices](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices), and [GCP SKU API](https://cloud.google.com/billing/docs/reference/rest/v1/services.skus/list) documentation for access and pricing semantics. The API responses are list prices, not account-specific billing or total estimates; check units, tiers, effective dates, currency, discounts, taxes and applicability. GCP documents that latest SKU prices can be up to 12 hours old.

## Troubleshooting

### Connection reset while fetching official references

An error such as `ConnectError: [Errno 104] Connection reset by peer` can occur when a provider, proxy, firewall, or network drops a connection. If the error identifies an official reference, check the named URL from the machine or remote workspace running the project, verify its network and proxy/firewall settings, and retry later. You can test all reference downloads independently from the project root:

```sh
python3 architect.py update-references
```

On Windows Command Prompt use `py architect.py update-references`. This updates the local indexes and reports any failed source; it does not test model access. After resolving the connection issue, start a new assessment in the webview to refresh its evidence. A failed refresh does not fall back to stale indexes. Connection resets can also originate elsewhere; if the message does not identify a reference, inspect the full error and the operation that failed.

### VS Code webview won't start

**Problem:** The "Cloud Architect: Open with VS Code Models" command is missing or fails.

**Solutions:**
1. **If the notification says `Python was not found` or `server exited (9009)`:**
   - In a VS Code PowerShell terminal, run `py -3.12 --version` (or the Python version used to install the project dependencies).
   - If it works, run `py -3.12 architect.py install` from the project folder, build/install the fresh `0.1.2` VSIX above, then run **Developer: Reload Window**.
   - If you installed Python another way, set **Cloud Architect: Python** to its full `python.exe` path and install dependencies with that same interpreter.

2. **Check extension installation:**
   - Open Extensions view (`Ctrl+Shift+X` / `Cmd+Shift+X`)
   - Search for "Agentic Cloud Architect"
   - Ensure it's installed and enabled
   - For remote workspaces, verify it's enabled on the workspace host

3. **Build and install the extension:**
   Install Node.js and npm first; on Windows, see [the PowerShell instructions](./SETUP_GUIDE.md#install-nodejs-on-windows-with-powershell). Change to the project root (the folder containing `architect.py` and `vscode-extension`), replacing the example path with your project path. On Linux/macOS, run:
   ```sh
   cd /path/to/agentic-cloud-architect
   npm ci --prefix vscode-extension
   npm run package --prefix vscode-extension
   ```
   On Windows PowerShell, run:
   ```powershell
   Set-Location -LiteralPath 'C:\path\to\agentic-cloud-architect'
   npm.cmd ci --prefix vscode-extension
   npm.cmd run package --prefix vscode-extension
   ```
   If `npm ci` reports a missing lockfile, verify the project root and that `vscode-extension/package-lock.json` exists; restore the tracked lockfile from the correct checkout if necessary. Then open Extensions → **... → Install from VSIX...** → `vscode-extension/agentic-cloud-architect-0.1.2.vsix`

3. **Reload VS Code:**
   - Run **Developer: Reload Window** or restart VS Code
   - Search for `Cloud Architect` in the Command Palette; check **Developer: Show Running Extensions** to confirm the extension activated

4. **Check Python configuration:**
   - On Windows or if `python3` wasn't used for installation, set **Cloud Architect: Python** in VS Code settings to the full Python path
   - Run `python3 architect.py install` to verify dependencies are installed

### VS Code model returned an empty response

**Problem:** Error message: `ValueError: VS Code model returned an empty response. Try again.`

**What's happening:** A selected language model timed out, crashed, or became overloaded. The system automatically retries 3 times before showing this error.

**Solutions (in order of likelihood):**
1. **Try again** - Most transient failures clear up on retry
2. **Switch models** - Select different research/review models (they may be overloaded)
3. **Restart VS Code** - Refresh model connections: close and reopen VS Code
4. **Check internet** - Verify your connection is stable and model requests are allowed

**For detailed help:** See [TROUBLESHOOTING_EMPTY_RESPONSE.md](./TROUBLESHOOTING_EMPTY_RESPONSE.md) for root cause analysis and advanced solutions.

### Model selection fails

**Problem:** VS Code doesn't provide two distinct models, or model access approval is needed.

**Solutions:**
1. **Check model availability:**
   - Open VS Code and check that at least two models are available
   - Different model IDs must be used for research and review
   - Some models may not be available to extensions (different from chat picker)

2. **Grant permissions:**
   - When prompted, approve VS Code's access request for model usage
   - Your model provider's consent and quota policies apply

3. **Try endpoint mode:**
   - Configure `LLM_MODEL`, `LLM_API_KEY`, `REVIEW_LLM_MODEL`, `REVIEW_LLM_API_KEY`
   - Use external API endpoints instead of VS Code models
   - See [Choose model endpoints](#choose-model-endpoints) section

### MCP connection issues

**Problem:** MCP server won't start or connection fails.

**Check the connection:**
1. **Verify dependencies are installed:**
   ```sh
   python3 architect.py install
   ```

2. **Check environment variables** (endpoint mode only):
   ```sh
   echo $LLM_MODEL $LLM_API_KEY $REVIEW_LLM_MODEL $REVIEW_LLM_API_KEY
   ```
   All four must be set for endpoint mode.

3. **Test MCP server:**
   - Ask your host: **"Use the cloud-architect MCP tool `architect_status` to check the connection."**
   - Inspect the tool call response; a conversational answer doesn't confirm the connection

4. **Host-specific issues:**
   - **VS Code/Copilot:** Requires recent VS Code version with model sampling support
   - **Claude Code:** Use `/mcp` to check registered servers
   - **Claude Desktop:** Check `Settings → Developer` and restart after config changes

**For detailed help:** See [SETUP_GUIDE.md](./SETUP_GUIDE.md#troubleshooting) troubleshooting section.

### Python installation or dependencies

**Problem:** "Module not found" error or missing packages.

**Solutions:**
1. **Reinstall dependencies:**
   ```sh
   python3 architect.py uninstall
   python3 architect.py install
   ```

2. **Verify Python version:**
   ```sh
   python3 --version  # Should be 3.11 or later
   ```

3. **Check dependencies installed:**
   ```sh
   python3 architect.py --help
   ```
   If this works, dependencies are correct.

4. **Windows-specific:**
   - Use `py` instead of `python3`: `py architect.py install`
   - Ensure Python is on PATH: `py --version`

### Graphviz not found

**Problem:** `ExecutableNotFound: failed to execute WindowsPath('dot')`, `dot: command not found`, or diagram generation fails.

If Ubuntu reports `install: missing destination file operand after 'graphviz'`,
the `install` file-copying utility was invoked instead of the package manager.
Run these commands separately:

```sh
sudo apt update
sudo apt install graphviz
dot -V
```

The last command should print the Graphviz version. If sudo access is unavailable,
contact your system administrator.

**Solutions:**
1. **Install Graphviz** (see [Prerequisites](#prerequisites) section for your OS)

2. **Verify installation:**
   ```sh
   dot -V
   ```

3. **On Windows:** If `dot -V` fails, first check whether the standard installation works:

   ```powershell
   & 'C:\Program Files\Graphviz\bin\dot.exe' -V
   ```

   If it is not installed, install Graphviz using the Windows command above. The agent checks `Graphviz\bin` under `ProgramFiles` and `ProgramFiles(x86)`, and `Programs\Graphviz\bin` under `LOCALAPPDATA`, when `dot` is absent from its PATH. It adds a detected directory only to the agent process's PATH; it does not change Windows settings or make `dot` available in other terminals. Close and reopen the webview or restart the MCP server to load the updated code, then start a new assessment.

   For a custom installation, add its actual `bin` directory to the PATH of the **process running the agent**. For example, in PowerShell, replace the path below with your installation, then launch the agent from that session:

   ```powershell
   $env:Path += ';C:\path\to\Graphviz\bin'
   dot -V
   ```

   An environment change in an existing VS Code terminal does not update the already-running extension or MCP server. Fully exit VS Code and start it from the configured environment, or use your organization's approved per-user PATH settings and restart VS Code. For remote workspaces, install and configure Graphviz on the machine or container running Python. Do not add untrusted or shared-writable directories to PATH.

### Pricing API errors

**Problem:** AWS, Azure, or GCP pricing lookup fails.

**AWS errors:**
- **"Access Denied"**: Credentials lack `pricing:GetProducts` permission
- **"Service not found"**: Check the service code is correct (use `architect.py fetch-services --provider aws`)

**GCP errors:**
- **"Cloud Billing API not enabled"**: Enable in [Google Cloud Console](https://console.cloud.google.com/apis/api/cloudbilling.googleapis.com)
- **"Quota exceeded"**: Check your project's quota in Cloud Billing API
- **"Application Default Credentials not found"**: Run `gcloud auth application-default login`

**Azure:**
- Azure Retail Prices API is public; no credentials needed
- If lookup fails, check your internet connection

### Workflow gets stuck waiting for input

**Problem:** The workflow seems to hang asking for clarification or provider confirmation.

**Solutions:**
1. **Check for modal dialogs:**
   - In VS Code webview: Look for question prompts in the interface
   - In chat (MCP mode): The host waits for your approval/response

2. **For VS Code webview:**
   - Provide the requested information and click "Continue"
   - If the button is unresponsive, restart the workflow

3. **For MCP chat mode:**
   - Respond to the approval request
   - Don't approve automatically; review options carefully

### Generated Terraform fails to validate

**Problem:** `terraform validate` or `terraform init` fails on generated files.

**Solutions:**
1. **Review the generated files** - The HCL is a draft and may need adjustment:
   - Check provider configuration
   - Verify resource names and attributes
   - Review IAM policies and network settings

2. **Run proper validation:**
   ```sh
   cd terraform/
   terraform init -backend=false
   terraform fmt -check
   terraform validate
   ```

3. **Use a security scanner:**
   ```sh
   checkov -d terraform/
   ```

4. **Never auto-apply** - Always review generated infrastructure before `terraform apply`

### Still having issues?

**Where to get help:**
1. **Quick start:** [QUICKSTART.md](./QUICKSTART.md)
2. **Setup details:** [SETUP_GUIDE.md](./SETUP_GUIDE.md#troubleshooting)
3. **Empty response error:** [TROUBLESHOOTING_EMPTY_RESPONSE.md](./TROUBLESHOOTING_EMPTY_RESPONSE.md)
4. **GitHub Issues:** [Submit an issue](https://github.com/eyalestrin/agentic-cloud-architect/issues) with:
   - Error message
   - Which interface you used (webview, MCP, endpoint)
   - Steps to reproduce
   - Your Python and OS version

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

If you already installed without `--test`, run `architect.py uninstall` before reinstalling with `--test`; use the platform's Python command for both. The PNG test is skipped when `dot` is unavailable; installing Graphviz and verifying `dot -V` ensures it runs. The tests exercise filesystem paths with spaces, Unicode requirements, launcher commands, the webview workflow and catalog lookups. Model and pricing integrations are mocked; a successful test suite does not validate real credentials or live cloud/model APIs.

On Windows, the installer includes `pywin32` for the MCP SDK's stdio transport and activates its package paths. If you already installed dependencies, uninstall and reinstall to pick up this Windows-specific dependency.

The GitHub Actions workflow runs the suite on GitHub-hosted Ubuntu, Windows and macOS runners with Python 3.11 and 3.12, plus a Red Hat UBI 10 container with its system Python. UBI is RHEL-derived but is not a full RHEL host installation. The workflow checks Graphviz before the suite, so the real PNG test cannot silently pass by skipping it. GitHub's `-latest` images are its current stable images, not necessarily the newest OS releases. Check the Actions results for the platforms actually tested; adding the workflow alone does not certify them.

## Uninstall

Run `python3 architect.py uninstall` on Linux/macOS or `py architect.py uninstall` in Windows Command Prompt. This removes only the recognized `.architect-deps/` directory; it refuses to remove an unrecognized directory or symlink. If you previously used the old editable pip or pipx installation, remove that separately using its original package manager. If desired, manually remove the project directory and individual generated run folders under your selected output parent. Delete only data you no longer need. Graphviz, Terraform, cloud SDK credentials, and other independently installed prerequisites are not removed automatically.
