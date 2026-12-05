# Quick Start Guide

## Using the Web Interface (Recommended for most users)

The web interface is the easiest way to use the Agentic Cloud Architect. No MCP server setup required.

### Prerequisites

1. Python 3.11 or later
2. Graphviz (for architecture diagrams)
3. Two model endpoints configured (or use host mode in VS Code)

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

**Optional flags:**
- `--host 0.0.0.0` - Listen on all network interfaces (not recommended for public networks)
- `--port 9000` - Use a different port (default: 8000)

Example:
```bash
python3 architect.py web --port 9000
```

### Using the Web Interface

1. **Enter your business case** - Describe the workload and requirements
2. **Specify constraints** (optional):
   - Target regions / data residency
   - Compliance frameworks (GDPR, HIPAA, etc.)
   - Availability, RTO, and RPO requirements
3. **Click "Start Architecture Review"**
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
- `evaluation.json` - Detailed provider comparison
- `design.json` - Recommended architecture design
- `costs.json` - Pricing analysis
- `review.json` - Security/compliance critique

---

## Using the CLI

For non-interactive or scripted workflows:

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
- Use a different port: `python3 architect.py web --port 9000`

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
