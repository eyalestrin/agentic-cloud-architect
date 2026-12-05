# Getting Started with Agentic Cloud Architect

## 🎯 Choose Your Interface

This project has **two independent interfaces**. Pick the one that fits your needs:

### Option 1: VS Code Webview
**Perfect for:** Users who want a graphical interface with VS Code models

✓ No MCP configuration needed
✓ Runs inside VS Code
✓ Real-time progress updates

**[→ See QUICKSTART.md for detailed walkthrough](./QUICKSTART.md)**

---

### Option 2: 🤖 MCP Server (VS Code Integration)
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

### 3. Configure Models

For the VS Code webview, install the extension and select two available VS Code models as described in [VS Code webview setup](./README.md#vs-code-webview-setup). For MCP endpoint mode, configure [model endpoints](./SETUP_GUIDE.md#model-configuration).

### 4. Run (Pick One)

**VS Code webview:** Run **Cloud Architect: Open with VS Code Models** in the Command Palette.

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

**Q: Do I need to use both the webview and MCP?**
A: No. They're independent. Use one or the other.

**Q: Can I use the VS Code webview without configuring model endpoints?**
A: The [VS Code webview](./README.md#vs-code-webview-setup) uses models available to VS Code without separate endpoint credentials.

**Q: What if I don't have an API key?**
A: Local Ollama is an option for model inference; the workflow still accesses cloud documentation and pricing services.

**Q: Where are my files saved?**
A: Wherever you specify during the workflow (defaults to ~/agentic-cloud-architect/).

---

## 🔗 Next Steps

1. **Choose your interface** (VS Code webview or MCP)
2. **Follow its setup guide:**
   - VS Code webview: [QUICKSTART.md](./QUICKSTART.md)
   - Setup: [SETUP_GUIDE.md](./SETUP_GUIDE.md)
   - MCP: [README.md](./README.md#ide-host-model-quickstart)
3. **Configure your models**
4. **Run and enjoy!**

---

**Questions or issues?** Check SETUP_GUIDE.md troubleshooting section.

**Want the full story?** See [README.md](./README.md) for complete documentation.

---

**Pick your interface above and get started! 🚀**
