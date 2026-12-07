# Quick Start Guide

## Using the VS Code Webview

The graphical interface runs inside VS Code. No MCP server or separate model endpoints are required.

### Prerequisites

1. Python 3.11 or later ([install from VS Code PowerShell](./SETUP_GUIDE.md#install-python-on-windows-with-powershell))
2. Graphviz (for architecture diagrams)
3. VS Code with at least two models available to extensions.
4. Node.js 22 or later and npm to build the extension ([install from VS Code PowerShell](./SETUP_GUIDE.md#install-nodejs-on-windows-with-powershell)).

For what the agent can and cannot provide with or without credentials, credential-leak risks, and AWS CLI and Google Cloud CLI installation, see [Secure cloud API access](./README.md#secure-cloud-api-access). Azure retail price lookups do not need credentials.

### Installation

```bash
# Linux/macOS
python3 architect.py install

# Windows PowerShell or Command Prompt (Python 3.12)
py -3.12 architect.py install
```

This installs dependencies to `.architect-deps/` within the project directory. If you use another supported Python version, select the same interpreter for installation and execution; see [Installation](./README.md#installation).

### Opening the VS Code Webview

1. Open this project folder in VS Code.
2. Build a fresh VSIX using [VS Code webview setup](./README.md#vs-code-webview-setup); an existing VSIX may be stale. Then select **Extensions → ... → Install from VSIX...** and choose `vscode-extension/agentic-cloud-architect-0.1.2.vsix`. In a remote workspace, install it on the workspace host when prompted. Building the VSIX does not install the extension in VS Code.
3. Open the Command Palette (`Ctrl+Shift+P` on Windows/Linux, `Cmd+Shift+P` on macOS) and run **Cloud Architect: Open with VS Code Models**.
4. Approve access if prompted, then select two different available models in the webview.

See [VS Code webview setup](./README.md#vs-code-webview-setup) for remote workspaces and Python settings.

If the command is missing, search for `Cloud Architect` in the Command Palette and check that **Agentic Cloud Architect** is installed and enabled on the workspace host, then run **Developer: Reload Window**. Use **Developer: Show Running Extensions** to verify activation.

### Using the VS Code Webview

1. **Enter your business case** - Describe the workload and requirements
2. **Specify constraints** (optional):
   - Target regions / data residency
   - Compliance frameworks (GDPR, HIPAA, etc.)
   - Availability, RTO, and RPO requirements
3. **Click "Start assessment"**
4. **Answer clarification questions** if the agent needs more details
5. **Review the scored provider comparison and independent critique**; continue with the recommended provider or optionally choose another with a reason
6. **Review the architecture design** including:
   - Recommended services and architecture diagram
   - Pricing estimates
   - Security and compliance review
7. **Optionally generate Terraform** - Request Terraform drafts (review before applying!)

The orchestrator uses the research model for provider specialists and the review model to challenge both the comparison and the selected design. Provider catalog, region and pricing checks are targeted and may be incomplete or unavailable; inspect their reported limitations. See [Orchestration and evidence](./README.md#orchestration-and-evidence).

### Output

All artifacts are saved in a timestamped run folder inside your chosen output directory. If you leave the output directory blank, the default parent folder is:

- **Windows:** `%USERPROFILE%\agentic-cloud-architect` (typically `C:\Users\<your-username>\agentic-cloud-architect`)
- **macOS:** `~/agentic-cloud-architect` (typically `/Users/<your-username>/agentic-cloud-architect`)
- **Linux:** `~/agentic-cloud-architect` (typically `/home/<your-username>/agentic-cloud-architect`)

Each run gets its own timestamped subfolder containing files such as:
- `architecture.png` - Visual architecture diagram
- `analysis.pdf` - Printable report of the requirements, comparison, selected design, pricing evidence, and reviews
- `terraform.zip` - Terraform HCL drafts (if generated)
- `requirements.json` - Captured requirements
- `result.json` - Provider comparison, design, pricing evidence, and review

The output parent can be changed when starting an assessment.

See the main README's [sample architecture and review](./README.md#example-output-architecture-and-review) for an example diagram and guidance on interpreting the two model roles.

Timestamped run folders created at the repository root are ignored by Git. For other locations, prefer an output parent outside the repository. See [Protecting generated results](./README.md#protecting-generated-results) before committing.

---

## Using the MCP Server (VS Code Integration)

For use with VS Code and GitHub Copilot:

1. Install the project:
   ```bash
   # Linux/macOS
   python3 architect.py install
   # Windows PowerShell or Command Prompt (Python 3.12)
   py -3.12 architect.py install
   ```

2. Get the Python path:
   ```bash
   # Linux/macOS
   python3 -c "import sys; print(sys.executable)"
   # Windows PowerShell or Command Prompt (Python 3.12)
   py -3.12 -c "import sys; print(sys.executable)"
   ```

3. In VS Code:
   - Open Command Palette (`Ctrl+Shift+P`)
   - Run **Chat: Open Customizations**
   - Select **MCP Servers** → **Add Server**
   - Choose **Command (stdio)**
   - Enter the launch command:
     ```
     "/path/to/python3" "/path/to/agentic-cloud-architect/architect.py" mcp
     ```
   - Name it `cloud-architect`
   - Accept the trust prompt

4. In a new Copilot chat:
   ```
   Use cloud-architect in host model mode. First ask me for my business case...
   ```

---

## Troubleshooting

### "Module not found" or dependency errors

Reinstall dependencies:
```bash
python3 architect.py uninstall
python3 architect.py install
```

### VS Code webview won't start

- Check that the extension is installed on the workspace host and at least two models are available to extensions. See [VS Code webview setup](./README.md#vs-code-webview-setup).
- If the notification says `Python was not found` or `server exited (9009)`, install the fresh 0.1.2 VSIX and reload VS Code. In PowerShell, verify `py -3.12 --version` and run `py -3.12 architect.py install`; if using another Python, set **Cloud Architect: Python** to its full executable path and install dependencies with that interpreter.

### Connection reset during an assessment

If the error identifies an official reference, check network and proxy access to its URL and retry. Reference downloads retry transient connection failures automatically. See [connection reset troubleshooting](./README.md#connection-reset-while-fetching-official-references) for a diagnostic command and next steps.

### Graphviz not found

Install Graphviz:
- **Ubuntu/Debian**: `sudo apt install graphviz`
- **macOS**: `brew install graphviz`
- **Windows**: `winget install --id Graphviz.Graphviz --exact`
- **Red Hat/Fedora**: `sudo dnf install graphviz`

Verify installation: `dot -V`

On Windows, the agent can also detect standard Graphviz installations if `dot` is missing from its PATH. For custom paths or VS Code environment issues, see [Graphviz troubleshooting](./README.md#graphviz-not-found).

On Ubuntu, `install` on its own is a file-copying utility, not the
package manager. For the "missing destination file operand" error, see
[Graphviz troubleshooting](./README.md#graphviz-not-found).

### Model configuration errors

For MCP endpoint mode, ensure your model endpoints are configured. See the main README for details on:
- Gemini API
- OpenAI
- Local Ollama

---

## Architecture

The project has two interfaces:

| Interface | Use Case | Command |
|-----------|----------|---------|
| **VS Code webview** | Graphical workflow with VS Code models | Command Palette: `Cloud Architect: Open with VS Code Models` |
| **MCP Server** | VS Code/Copilot integration | `architect.py mcp` |

Both use the same underlying engine; results can differ with the chosen models.

---

## Next Steps

- Read the main [README.md](./README.md) for detailed documentation
- For MCP endpoint mode, configure your preferred model endpoints.
- For VS Code users, see "IDE host-model quickstart" in the README
