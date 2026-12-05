# Quick Start Guide

## Using the Web Interface (Recommended for most users)

The web interface is the easiest way to use the Agentic Cloud Architect. No MCP server setup required.

### Prerequisites

1. Python 3.11 or later
2. Graphviz (for architecture diagrams)
3. Two model endpoints configured. To use VS Code models instead, follow [VS Code webview setup](./README.md#vs-code-webview-setup).

### Installation

```bash
# Linux/macOS
python3 architect.py install

# Windows Command Prompt
py architect.py install
```

This installs dependencies to `.architect-deps/` within the project directory.

### Running the Web Interface

```bash
# Linux/macOS
python3 architect.py web

# Windows Command Prompt
py architect.py web
```

The web server will start on `http://127.0.0.1:8000`. Open this URL in your browser.

If you see `Set LLM_MODEL and LLM_API_KEY before starting`, configure both endpoints in the server's terminal and restart the server. To use VS Code models instead, do not open this URL; follow the [VS Code webview setup](./README.md#vs-code-webview-setup) and run **Cloud Architect: Open with VS Code Models**.

The launcher accepts neither `--host` nor `--port`; this interface is local-only.

### Using the Web Interface

1. **Enter your business case** - Describe the workload and requirements
2. **Specify constraints** (optional):
   - Target regions / data residency
   - Compliance frameworks (GDPR, HIPAA, etc.)
   - Availability, RTO, and RPO requirements
3. **Click "Start assessment"**
4. **Answer clarification questions** if the agent needs more details
5. **Review the provider comparison** and select your preferred cloud provider
6. **Review the architecture design** including:
   - Recommended services and architecture diagram
   - Pricing estimates
   - Security and compliance review
7. **Optionally generate Terraform** - Request Terraform drafts (review before applying!)

### Output

All artifacts are saved to your chosen output directory:
- `architecture.png` - Visual architecture diagram
- `terraform.zip` - Terraform HCL drafts (if generated)
- `requirements.json` - Captured requirements
- `result.json` - Provider comparison, design, pricing evidence, and review

---

## Using the CLI

For an interactive terminal workflow:

```bash
# Linux/macOS
python3 architect.py run

# Windows Command Prompt
py architect.py run
```

The CLI will prompt you for:
1. Business case description
2. Output directory
3. Any clarification questions
4. Provider selection
5. Terraform generation confirmation

---

## Using the MCP Server (VS Code Integration)

For use with VS Code and GitHub Copilot:

1. Install the project:
   ```bash
   python3 architect.py install
   ```

2. Get the Python path:
   ```bash
   python3 -c "import sys; print(sys.executable)"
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

### Web server won't start

- Ensure port 8000 is not in use: `lsof -i :8000` (macOS/Linux)
- Stop the process using port 8000, or use the VS Code webview, which selects an available local port.

### Graphviz not found

Install Graphviz:
- **Ubuntu/Debian**: `sudo apt install graphviz`
- **macOS**: `brew install graphviz`
- **Windows**: `winget install --id Graphviz.Graphviz --exact`
- **Red Hat/Fedora**: `sudo dnf install graphviz`

Verify installation: `dot -V`

### Model configuration errors

Ensure your model endpoints are configured. See the main README for details on:
- Gemini API
- OpenAI
- Local Ollama

---

## Architecture

The project has three interfaces:

| Interface | Use Case | Command |
|-----------|----------|---------|
| **Web UI** | Interactive browser-based workflow | `architect.py web` |
| **CLI** | Terminal-based interactive workflow | `architect.py run` |
| **MCP Server** | VS Code/Copilot integration | `architect.py mcp` |

All three use the same underlying engine and produce identical results. Choose the one that fits your workflow best.

---

## Next Steps

- Read the main [README.md](./README.md) for detailed documentation
- Configure your preferred models (Gemini, OpenAI, Ollama)
- For VS Code users, see "IDE host-model quickstart" in the README
