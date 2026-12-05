# Getting Started with Agentic Cloud Architect

## 🎯 Choose Your Interface

This project has **three independent ways** to run. Pick the one that fits your needs:

### Option 1: 🌐 Web Interface (Easiest)
**Perfect for:** Users who want a modern browser interface

```bash
python3 architect.py web
# → Open http://127.0.0.1:8000
```

✓ No MCP configuration needed
✓ Full-featured interface in your browser
✓ Real-time progress updates
✓ Works on any device that can reach localhost:8000

**[→ See QUICKSTART.md for detailed walkthrough](./QUICKSTART.md)**

---

### Option 2: 💻 CLI (Terminal-based)
**Perfect for:** Terminal power users, scripting, automation

```bash
python3 architect.py run
```

✓ Interactive prompts in terminal
✓ Perfect for headless environments
✓ Easy to script and automate

**[→ See SETUP_GUIDE.md for instructions](./SETUP_GUIDE.md)**

---

### Option 3: 🤖 MCP Server (VS Code Integration)
**Perfect for:** VS Code users with GitHub Copilot

```bash
# Configure in VS Code (one-time setup)
# Then use in Copilot chat
```

✓ Integrates directly with VS Code chat
✓ Can use Copilot's models (host mode)
✓ Approval prompts via chat

**[→ See README.md "IDE host-model quickstart" section](./README.md#ide-host-model-quickstart)**

---

## 🚀 5-Minute Quick Start

### 1. Install (One-time)
```bash
python3 architect.py install
```

### 2. Install Graphviz (One-time)
Needed for generating architecture diagrams.

**Pick your OS:**
```bash
# Ubuntu/Debian
sudo apt install graphviz

# macOS (needs Homebrew)
brew install graphviz

# Windows (needs WinGet)
winget install --id Graphviz.Graphviz --exact

# Red Hat/Fedora
sudo dnf install graphviz
```

Verify: `dot -V`

### 3. Configure Models (One-time)
Choose one option:

**Option A: Free Gemini (Recommended)**
```bash
# Get API key from https://aistudio.google.com/apikey

export LLM_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai"
export LLM_MODEL="gemini-4-hydrogen"
export LLM_API_KEY="your-api-key-here"
export REVIEW_LLM_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai"
export REVIEW_LLM_MODEL="gemini-3.8-flash"
export REVIEW_LLM_API_KEY="your-api-key-here"
```

**Option B: Local Ollama (No cloud)**
```bash
# Install from https://ollama.com
# Start with: ollama serve

export LLM_BASE_URL="http://127.0.0.1:11434/v1"
export LLM_MODEL="neural-chat"
export LLM_API_KEY="ollama"
export REVIEW_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export REVIEW_LLM_MODEL="openchat"
export REVIEW_LLM_API_KEY="ollama"
```

**[→ Full setup options in SETUP_GUIDE.md](./SETUP_GUIDE.md#model-configuration)**

### 4. Run (Pick One)

**Web Interface:**
```bash
python3 architect.py web
# Open http://127.0.0.1:8000
```

**CLI:**
```bash
python3 architect.py run
```

**MCP/VS Code:**
See [README.md IDE section](./README.md#ide-host-model-quickstart)

### 5. Use It!

1. Enter your **business case** (what you're trying to build)
2. Specify optional **constraints** (regions, compliance, availability)
3. Answer **clarification questions**
4. Review the **provider comparison** and pick your preferred cloud
5. Review the **architecture design**
6. Download the **diagram** and review the saved result JSON
7. *(Optional)* Request **Terraform generation**

---

## 📁 What Gets Generated

After running, you'll find in your output directory:

| File | What it is |
|------|-----------|
| `architecture.png` | Visual diagram of your architecture |
| `requirements.json` | Captured requirements |
| `result.json` | Comparison, design, pricing evidence, and review |
| `terraform.zip` | *(Optional)* Terraform HCL files |

---

## ⚠️ Important

**NEVER auto-apply Terraform.** Always:
1. Review the generated HCL files
2. Understand what they'll create
3. Test in non-production first
4. Only then run `terraform apply`

The generated code is a draft, not production-ready infrastructure.

---

## ❓ Common Questions

**Q: Do I need to run both web and MCP?**
A: No. They're independent. Use one or the other.

**Q: Can I use the web interface without configuring models?**
A: The standalone browser needs endpoints configured. The [VS Code webview](./README.md#vs-code-webview-setup) can use models available to VS Code without separate endpoint credentials.

**Q: What if I don't have an API key?**
A: Local Ollama is an option for model inference; the workflow still accesses cloud documentation and pricing services.

**Q: Where are my files saved?**
A: Wherever you specify during the workflow (defaults to ~/agentic-cloud-architect/).

---

## 🔗 Next Steps

1. **Choose your interface** (web, CLI, or VS Code)
2. **Follow its setup guide:**
   - Web: [QUICKSTART.md](./QUICKSTART.md)
   - CLI/MCP: [SETUP_GUIDE.md](./SETUP_GUIDE.md)
   - VS Code: [README.md](./README.md#ide-host-model-quickstart)
3. **Configure your models**
4. **Run and enjoy!**

---

**Questions or issues?** Check SETUP_GUIDE.md troubleshooting section.

**Want the full story?** See [README.md](./README.md) for complete documentation.

---

**Pick your interface above and get started! 🚀**
