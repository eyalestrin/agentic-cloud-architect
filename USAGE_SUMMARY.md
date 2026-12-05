# Usage Summary - Three Ways to Run

## ✅ What's Working Now

The Agentic Cloud Architect is **fully functional** with three separate interfaces that share the same underlying engine:

1. ✅ **Web Interface** - Browser-based (easiest)
2. ✅ **CLI** - Terminal-based 
3. ✅ **MCP Server** - VS Code + Copilot integration

**You no longer need to run architect.py and web separately.** Each is launched independently as a complete, standalone service.

---

## 🚀 Quick Start (Choose One)

### For Web Browser Users

```bash
# Step 1: One-time installation
python3 architect.py install

# Step 2: Configure your models (Gemini, Ollama, etc.)
# See SETUP_GUIDE.md for detailed instructions

# Step 3: Start the web server
python3 architect.py web

# Step 4: Open http://127.0.0.1:8000 in your browser
```

**No MCP configuration needed.** The web server works independently.

### For Terminal Users

```bash
# Install (once)
python3 architect.py install

# Configure models
# See SETUP_GUIDE.md

# Run interactive CLI
python3 architect.py run
```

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
| **QUICKSTART.md** | Fast introduction to web interface |
| **SETUP_GUIDE.md** | Step-by-step setup for all three interfaces |
| **USAGE_SUMMARY.md** | This file - quick reference |

---

## ⚙️ System Requirements

- **Python 3.11 or later** (`python3 --version`)
- **Graphviz** for diagrams (`dot -V` to verify)
- **Two different models** for research and review:
  - Gemini API (free tier), or
  - Local Ollama (no cloud), or
  - OpenAI-compatible endpoints

---

## 🔧 Architecture

```
architect.py (single launcher)
    ├── install      → Sets up .architect-deps/
    ├── uninstall    → Removes dependencies
    ├── web          → Starts FastAPI web server on http://127.0.0.1:8000
    ├── run          → Runs CLI workflow
    └── mcp          → Starts MCP server over stdio (for VS Code)
```

**Key point:** Each command is independent. The web server doesn't require MCP, and MCP doesn't require the web server.

---

## 🎯 Workflow by Interface

### Web Interface Workflow

1. Enter business case in browser form
2. Specify optional constraints
3. Answer clarification questions
4. Review and select provider
5. Review architecture design
6. Download artifacts (PNG diagram, JSON files)
7. Optionally request Terraform generation

**Output saved to:** Your chosen directory (defaults to `~/agentic-cloud-architect/`)

### CLI Workflow

Same steps as web, but via terminal prompts.

### VS Code MCP Workflow

1. Configure MCP server in VS Code (one-time)
2. Use `architect_status` to verify connection
3. Use in chat: "Use cloud-architect in host model mode..."
4. Chat handles all interaction (no browser needed)
5. Copilot provides approval prompts

---

## 📂 Generated Files

After running the agent, you'll find in your output directory:

| File | Type | Purpose |
|------|------|---------|
| `architecture.png` | PNG | Visual architecture diagram |
| `evaluation.json` | JSON | Detailed provider comparison with scores |
| `design.json` | JSON | Recommended architecture and services |
| `costs.json` | JSON | Pricing analysis and estimates |
| `review.json` | JSON | Security and compliance review |
| `terraform.zip` | ZIP | Terraform HCL drafts (if requested) |

---

## 🔐 Important Notes

- **Never auto-apply Terraform.** Always review generated HCL before running `terraform apply`.
- **Model review:** Results are model judgments, not architecture audits. Independent review is recommended.
- **Credentials:** Set via environment variables—never commit API keys to git.
- **Local storage:** Sessions are stored in memory. Restarting the server clears sessions.

---

## ❓ Common Questions

**Q: Do I need to run both web and MCP server?**
A: No. Choose one interface. They're independent and use the same backend.

**Q: Can I use the web interface without configuring MCP?**
A: Yes! The web interface works standalone. Just configure your models and run `python3 architect.py web`.

**Q: Why does the web interface need model configuration but MCP/VS Code doesn't?**
A: MCP host mode uses Copilot's own models. Web and CLI need explicit endpoint configuration.

**Q: Can I access the web interface from another machine?**
A: By default, only localhost. Use `--host 0.0.0.0` to allow network access (not recommended for public networks).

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
| "Address already in use" | Use different port: `python3 architect.py web --port 9000` |
| "No model configured" | Set environment variables (see SETUP_GUIDE.md) |
| "MCP server fails to load" | Check VS Code MCP configuration and trust prompt |

See **SETUP_GUIDE.md** for detailed troubleshooting.

---

## 📚 Next Steps

1. **Install:** `python3 architect.py install`
2. **Choose interface:**
   - Web: Read QUICKSTART.md
   - CLI: Run `python3 architect.py run`
   - VS Code: Read README.md "IDE host-model quickstart"
3. **Configure models:** Follow SETUP_GUIDE.md
4. **Run:** Use your chosen interface
5. **Review outputs:** Check your output directory for artifacts
6. **Optional Terraform:** Generate and review before applying

---

**All three interfaces work now. No MCP server needed for web or CLI.** 🎉
