# Complete Setup Guide

This guide explains how to set up and run the Agentic Cloud Architect for different use cases.

## Table of Contents

1. [Web Interface Setup (Recommended)](#web-interface-setup-recommended)
2. [CLI Setup](#cli-setup)
3. [VS Code MCP Integration](#vs-code-mcp-integration)
4. [Model Configuration](#model-configuration)
5. [Troubleshooting](#troubleshooting)

---

## Web Interface Setup (Recommended)

The web interface is the **easiest way** to get started. No MCP configuration needed.

### 1. Install Dependencies

```bash
# Linux/macOS
python3 architect.py install

# Windows Command Prompt
py architect.py install
```

This command:
- Installs all dependencies to `.architect-deps/` within the project
- Does NOT require a virtual environment
- Does NOT modify your system Python
- Takes 2-5 minutes depending on your internet connection

### 2. Install Graphviz

Required for generating architecture diagrams.

```bash
# Ubuntu/Debian
sudo apt install graphviz

# macOS (requires Homebrew)
brew install graphviz

# Windows (requires WinGet or manual install)
winget install --id Graphviz.Graphviz --exact

# Red Hat/Fedora
sudo dnf install graphviz
```

Verify installation:
```bash
dot -V
```

### 3. Configure Your Models

You need **two different models**: one for research and analysis, one for independent review.

Choose from:
- **Gemini API** (free tier available)
- **Local Ollama** (no cloud connectivity needed)
- **OpenAI-compatible endpoints**

See [Model Configuration](#model-configuration) section below.

### 4. Run the Web Server

```bash
# Linux/macOS
python3 architect.py web

# Windows Command Prompt
py architect.py web
```

The server starts on `http://127.0.0.1:8000`

The launcher is local-only and does not accept `--host` or `--port`. For VS Code models instead of endpoint credentials, see [VS Code webview setup](./README.md#vs-code-webview-setup).

### 5. Use the Web Interface

Open your browser to `http://127.0.0.1:8000` and:

1. Enter your **business problem** (20+ characters)
2. Optionally specify:
   - Target regions / data residency
   - Compliance frameworks (GDPR, HIPAA, etc.)
   - Availability/RTO/RPO requirements
3. Click "Start Architecture Review"
4. Answer any clarification questions
5. Review and select your preferred cloud provider
6. Review the generated architecture design
7. Optionally request Terraform generation

All artifacts are saved to your chosen output directory.

---

## CLI Setup

For terminal-based workflows:

```bash
# Linux/macOS
python3 architect.py run

# Windows Command Prompt
py architect.py run
```

The CLI will:
1. Ask for your business case
2. Ask for the output directory
3. Ask clarification questions
4. Present provider comparison
5. Ask you to select a provider
6. Show the final design
7. Optionally generate Terraform

---

## VS Code MCP Integration

For users with GitHub Copilot in VS Code who want to use the agent through chat.

### Prerequisites

- VS Code with GitHub Copilot extension
- Copilot subscription
- Python 3.11+ installed
- Agentic Cloud Architect installed

### Setup Steps

1. **Get Python and project paths:**

   In VS Code terminal:
   ```bash
   python3 -c "import sys; print(sys.executable)"
   ```

   Also note your project path, e.g., `/home/user/agentic-cloud-architect`

2. **Configure MCP Server:**

   - Open Command Palette: `Ctrl+Shift+P` (Windows/Linux) or `Cmd+Shift+P` (macOS)
   - Run: **Chat: Open Customizations**
   - Select: **MCP Servers**
   - Click: **Add Server**
   - Choose: **Command (stdio)**
   - Enter the launch command:

     ```
     "/path/to/python3" "/path/to/agentic-cloud-architect/architect.py" mcp
     ```

     Example on macOS:
     ```
     "/usr/local/bin/python3" "/Users/jane/agentic-cloud-architect/architect.py" mcp
     ```

     Example on Windows:
     ```
     "C:\Python312\python.exe" "C:\Users\jane\agentic-cloud-architect\architect.py" mcp
     ```

   - Server name: `cloud-architect`
   - Select scope: **Global → Copilot Global**
   - Review and accept the trust prompt

3. **Test the connection:**

   In a new Copilot chat, ask:
   ```
   Use the cloud-architect MCP tool `architect_status` to check the connection.
   ```

   You should see the tool call succeed and return:
   ```json
   {"status": "ready", "server": "agentic-cloud-architect"}
   ```

4. **Use Host Mode (Optional):**

   For integrated experience without separate model configuration:
   ```
   Use cloud-architect in host model mode. First ask me for my business case...
   ```

   Host mode uses Copilot's own models for analysis and review. Skip model configuration steps.

---

## Model Configuration

### Option 1: Gemini API (Free Tier Available)

1. **Get API Key:**
   - Go to [Google AI Studio](https://aistudio.google.com/)
   - Click "Create API Key"
   - Copy the secret key (not the key name or project ID)

2. **Set Environment Variables:**

   **Linux/macOS:**
   ```bash
   export LLM_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai"
   export LLM_MODEL="gemini-4-hydrogen"
   export REVIEW_LLM_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai"
   export REVIEW_LLM_MODEL="gemini-3.8-flash"
   export LLM_API_KEY="your-api-key-here"
   export REVIEW_LLM_API_KEY="your-api-key-here"
   ```

   **Windows Command Prompt:**
   ```bat
   set "LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai"
   set "LLM_MODEL=gemini-4-hydrogen"
   set "REVIEW_LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai"
   set "REVIEW_LLM_MODEL=gemini-3.8-flash"
   set "LLM_API_KEY=your-api-key-here"
   set "REVIEW_LLM_API_KEY=your-api-key-here"
   ```

3. **Run from same terminal:**

   ```bash
   python3 architect.py web
   # or
   python3 architect.py run
   ```

### Option 2: Local Ollama (No API Key Needed)

1. **Install Ollama:**
   - Download from [ollama.com](https://ollama.com)
   - Follow platform-specific instructions

2. **Start Ollama:**

   ```bash
   ollama serve
   ```

   (Leave this terminal open)

3. **Download Two Different Models:**

   In another terminal:
   ```bash
   ollama pull neural-chat
   ollama pull openchat
   ```

   Or use any two available models from [ollama.com/library](https://ollama.com/library)

4. **Set Environment Variables:**

   **Linux/macOS:**
   ```bash
   export LLM_BASE_URL="http://127.0.0.1:11434/v1"
   export LLM_MODEL="neural-chat"
   export REVIEW_LLM_BASE_URL="http://127.0.0.1:11434/v1"
   export REVIEW_LLM_MODEL="openchat"
   export LLM_API_KEY="ollama"
   export REVIEW_LLM_API_KEY="ollama"
   ```

   **Windows Command Prompt:**
   ```bat
   set "LLM_BASE_URL=http://127.0.0.1:11434/v1"
   set "LLM_MODEL=neural-chat"
   set "REVIEW_LLM_BASE_URL=http://127.0.0.1:11434/v1"
   set "REVIEW_LLM_MODEL=openchat"
   set "LLM_API_KEY=ollama"
   set "REVIEW_LLM_API_KEY=ollama"
   ```

5. **Run the agent:**

   ```bash
   python3 architect.py web
   # or
   python3 architect.py run
   ```

### Option 3: Mixed Setup (e.g., Gemini + Ollama)

You can use different providers for research and review:

```bash
export LLM_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai"
export LLM_MODEL="gemini-4-hydrogen"
export LLM_API_KEY="your-gemini-key"

export REVIEW_LLM_BASE_URL="http://127.0.0.1:11434/v1"
export REVIEW_LLM_MODEL="openchat"
export REVIEW_LLM_API_KEY="ollama"
```

---

## Troubleshooting

### Issue: "Module not found" or missing dependencies

**Solution:**
```bash
python3 architect.py uninstall
python3 architect.py install
```

### Issue: "dot: command not found" (Graphviz missing)

**Solution:** See "Install Graphviz" section above for your OS.

### Issue: Web server won't start / "Address already in use"

**Solution:** Stop the process using port 8000, or use the VS Code webview, which selects an available local port.

### Issue: Model configuration errors / "RuntimeError: No model configured"

**Solution:**
1. Check environment variables are set:
   ```bash
   echo $LLM_MODEL
   ```

2. For Gemini: Verify API key from [aistudio.google.com/apikey](https://aistudio.google.com/apikey)

3. For Ollama: Ensure `ollama serve` is running in another terminal

4. Run from the same terminal where you set variables (they don't persist across terminal sessions)

### Issue: "Local same-origin access only" error in web interface

**Solution:** Only access the standalone web interface on `localhost` or `127.0.0.1`; remote access is not supported.

### Issue: Web interface loads but can't create sessions

**Solution:**
1. Check environment variables are set correctly
2. Try a simple request: `curl http://127.0.0.1:8000/`
3. Check browser console (F12) for detailed error messages

### Issue: MCP server appears connected but tools fail

**Solution:**
1. For host mode, Copilot must support model sampling (requires recent VS Code version)
2. Check that you're using two **different** model IDs for research and review
3. See VS Code logs: **Help → Toggle Developer Tools**

---

## Next Steps

- **Web users:** Start with QUICKSTART.md for a detailed walkthrough
- **CLI users:** Try `python3 architect.py run` and follow the prompts
- **MCP users:** See main README section on "IDE host-model quickstart"
- **Terraform:** Always review generated Terraform before applying. Never auto-apply.

---

## Support

For issues or questions:
1. Check the main [README.md](./README.md) for detailed documentation
2. Review this setup guide's troubleshooting section
3. Check if Graphviz and Python 3.11+ are installed
4. Verify model endpoints are configured correctly
