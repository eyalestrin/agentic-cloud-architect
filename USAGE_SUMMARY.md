# Usage Summary - Two Ways to Run

## ✅ What's Working Now

The Agentic Cloud Architect has two interfaces that share the same underlying engine:

1. ✅ **VS Code webview** - Graphical workflow with VS Code models
2. ✅ **MCP Server** - VS Code + Copilot integration

---

## 🚀 Quick Start (Choose One)

### For VS Code Webview Users

Install the extension as described in [VS Code webview setup](./README.md#vs-code-webview-setup), then run **Cloud Architect: Open with VS Code Models** and select two models. No MCP configuration is needed.

### For VS Code Users

```bash
# Install (once)
python3 architect.py install

# Configure MCP server in VS Code (one-time setup)
# See README.md section "IDE host-model quickstart"

# Use in Copilot chat with no additional model setup (host mode)
```

---

## 📋 Documentation

| Document | Purpose |
|----------|---------|
| **README.md** | Complete documentation with all options and details |
| **QUICKSTART.md** | Fast introduction to the VS Code webview |
| **SETUP_GUIDE.md** | Step-by-step setup for both interfaces |
| **USAGE_SUMMARY.md** | This file - quick reference |

---

## ⚙️ System Requirements

- **Python 3.11 or later** (`python3 --version`)
- **Graphviz** for diagrams (`dot -V` to verify)
- **Two different models** for research and review: VS Code models for the webview, or compatible endpoints for MCP endpoint mode.

---

## 🔧 Architecture

```
architect.py (single launcher)
    ├── install      → Sets up .architect-deps/
    ├── uninstall    → Removes dependencies
    └── mcp          → Starts MCP server over stdio (for VS Code)
```

**Key point:** The VS Code webview does not require MCP, and MCP does not require the webview.

---

## 🎯 Workflow by Interface

### VS Code Webview Workflow

1. Enter the business case in the VS Code webview
2. Specify optional constraints
3. Answer clarification questions
4. Review and select provider
5. Review architecture design
6. Download the PNG diagram; JSON results are saved in the output directory
7. Optionally request Terraform generation

**Output saved to:** Your chosen directory (defaults to `~/agentic-cloud-architect/`)

### VS Code MCP Workflow

1. Configure MCP server in VS Code (one-time)
2. Use `architect_status` to verify connection
3. Use in chat: "Use cloud-architect in host model mode..."
4. Chat handles all interaction
5. Copilot provides approval prompts

---

## 📂 Generated Files

After running the agent, you'll find in your output directory:

| File | Type | Purpose |
|------|------|---------|
| `architecture.png` | PNG | Visual architecture diagram |
| `requirements.json` | JSON | Captured requirements |
| `result.json` | JSON | Comparison, design, pricing evidence, and review |
| `terraform.zip` | ZIP | Terraform HCL drafts (if requested) |

---

## 🔐 Important Notes

- **Never auto-apply Terraform.** Always review generated HCL before running `terraform apply`.
- **Model review:** Results are model judgments, not architecture audits. Independent review is recommended.
- **Credentials:** Set via environment variables—never commit API keys to git.
- **Local storage:** Sessions are stored in memory. Restarting the server clears sessions.

---

## ❓ Common Questions

**Q: Do I need to use both the webview and MCP server?**
A: No. Choose one interface. They're independent and use the same backend.

**Q: Can I use the VS Code webview without configuring MCP?**
A: Yes. Use the [VS Code webview](./README.md#vs-code-webview-setup); it does not require MCP.

**Q: Does the webview require endpoint credentials?**
A: No. It uses models available to VS Code extensions. MCP endpoint mode needs endpoint configuration.

**Q: Where are my architecture diagrams saved?**
A: In the output directory you specify (defaults to ~/agentic-cloud-architect/session-{uuid}/)

**Q: Can I use OpenAI instead of Gemini or Ollama?**
A: Yes, if it supports OpenAI-compatible chat completions endpoints. See SETUP_GUIDE.md for configuration.

---

## 🧹 Cleanup

```bash
# Remove all dependencies (safe - won't affect your data)
python3 architect.py uninstall

# Then reinstall when needed
python3 architect.py install
```

---

## 📞 Troubleshooting Quick Links

| Issue | Solution |
|-------|----------|
| "Module not found" | Run `python3 architect.py install` |
| "dot: command not found" | Install Graphviz for your OS |
| Webview won't start | Check extension installation and model access in VS Code. |
| "No model configured" | Set environment variables (see SETUP_GUIDE.md) |
| "MCP server fails to load" | Check VS Code MCP configuration and trust prompt |

See **SETUP_GUIDE.md** for detailed troubleshooting.

---

## 📚 Next Steps

1. **Install:** `python3 architect.py install`
2. **Choose interface:**
   - Webview: Read QUICKSTART.md
   - VS Code: Read README.md "IDE host-model quickstart"
3. **Choose models:** Use the webview's model selectors, or configure endpoints before starting MCP endpoint mode.
4. **Run:** Use your chosen interface
5. **Review outputs:** Check your output directory for artifacts
6. **Optional Terraform:** Generate and review before applying

---

**No MCP server is needed for the VS Code webview.**
