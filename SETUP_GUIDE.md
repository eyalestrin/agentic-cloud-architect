# Complete Setup Guide

This guide explains how to set up and run the Agentic Cloud Architect for different use cases.

## Table of Contents

1. [VS Code Webview Setup (Recommended)](#vs-code-webview-setup-recommended)
2. [VS Code MCP Integration](#vs-code-mcp-integration)
3. [Model Configuration](#model-configuration)
4. [Troubleshooting](#troubleshooting)

---

## VS Code Webview Setup (Recommended)

The graphical interface runs inside VS Code. No MCP configuration or separate model endpoints are needed.

AWS and Google Cloud evidence and pricing require separate cloud access. See [Secure cloud API access](./README.md#secure-cloud-api-access) for capabilities and limitations with and without credentials, CLI installation, credential-leak risks, and least-privilege identity-based setup. Azure retail pricing does not require credentials.

### Install Python on Windows with PowerShell

The project requires Python 3.11 or later. In VS Code, open **Terminal → New Terminal** and select a PowerShell profile. Install Python 3.12 with the Windows Package Manager (`winget`) by running this command in the terminal:

```powershell
winget install --id Python.Python.3.12 --exact --source winget
```

If WinGet is unavailable, install Python 3.12 from [python.org](https://www.python.org/downloads/windows/) and enable the Python launcher in the installer. Restart VS Code after installation, then verify Python and pip in a new PowerShell terminal:

```powershell
py -3.12 --version
py -3.12 -m pip --version
```

Use `py -3.12` for the project installation below and subsequent project commands, including uninstall and reinstall. To find the interpreter path for the VS Code **Cloud Architect: Python** setting or MCP configuration, run:

```powershell
py -3.12 -c "import sys; print(sys.executable)"
```

The project also supports other Python versions starting with 3.11. If using another version, select it consistently for installation and execution; see [Installation](./README.md#installation).

### 1. Install Dependencies

```bash
# Linux/macOS
python3 architect.py install

# Windows PowerShell or Command Prompt (Python 3.12)
py -3.12 architect.py install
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
sudo apt update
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

On Ubuntu, `install` on its own copies files and is not the package manager.
If you see `install: missing destination file operand after 'graphviz'`, use
the full `sudo apt install graphviz` command above.

### Install Node.js on Windows with PowerShell

Building the VS Code extension requires Node.js 22 or later and npm. In the VS Code PowerShell terminal, install Node.js LTS (which includes npm) with WinGet:

```powershell
winget install --id OpenJS.NodeJS.LTS --exact --source winget
```

If WinGet is unavailable, install the LTS release from [nodejs.org](https://nodejs.org/). Restart VS Code after installation so its terminal receives the updated PATH, then verify:

```powershell
node --version
npm.cmd --version
```

If either command is still not recognized, check that Node.js was installed and its installation directory is on PATH, then restart VS Code again. On a remote workspace, install Node.js in the environment where the extension is built. Using `npm.cmd` in PowerShell avoids a possible execution-policy error from `npm.ps1`; it does not require changing the execution policy.

### 3. Open the VS Code Webview

Install the extension as described in [VS Code webview setup](./README.md#vs-code-webview-setup), run **Cloud Architect: Open with VS Code Models** from the Command Palette, and select two available models.

### 4. Use the VS Code Webview

In the VS Code webview:

1. Enter your **business problem** (20+ characters)
2. Optionally specify:
   - Target regions / data residency
   - Compliance frameworks (GDPR, HIPAA, etc.)
   - Availability/RTO/RPO requirements
3. Click "Start assessment"
4. Answer any clarification questions
5. Review and select your preferred cloud provider
6. Review the generated architecture design
7. Optionally request Terraform generation

All artifacts, including the printable `analysis.pdf` report, are saved in a timestamped run folder inside your chosen output directory. If you leave the output directory blank, the default parent is `%USERPROFILE%\agentic-cloud-architect` on Windows (typically `C:\Users\<your-username>\agentic-cloud-architect`), `~/agentic-cloud-architect` on macOS (typically `/Users/<your-username>/agentic-cloud-architect`), or `~/agentic-cloud-architect` on Linux (typically `/home/<your-username>/agentic-cloud-architect`). You can choose a different output parent when starting an assessment.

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

   In a Linux/macOS VS Code terminal:
   ```bash
   python3 -c "import sys; print(sys.executable)"
   ```

   In Windows PowerShell, use `py -3.12 -c "import sys; print(sys.executable)"` if you installed dependencies with Python 3.12. Otherwise, select the interpreter you used for installation.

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

This section applies to MCP endpoint mode, not the VS Code webview.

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

3. Configure the MCP server to receive these variables, then use endpoint mode as described in [Connect each host](./README.md#connect-each-host).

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

5. Configure the MCP server to receive these variables, then use endpoint mode as described in [Connect each host](./README.md#connect-each-host).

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

On Windows, if MCP reports `No module named 'pywintypes'`, reinstall dependencies so the Windows-specific MCP transport dependency is installed:

```bat
py architect.py uninstall
py architect.py install
```

For development tests, use `py architect.py install --test` instead.

### Issue: `ExecutableNotFound` or "dot: command not found"

**Solution:** Install Graphviz on the machine running the agent. On Windows, the agent can detect standard installations even if `dot` is not on its inherited PATH; custom installations need their `bin` directory on the agent process's PATH. See [Graphviz troubleshooting](./README.md#graphviz-not-found) for verification, VS Code restart, and remote-workspace steps.

### Issue: `npm` is not recognized in Windows

**Solution:** Install Node.js and verify npm as described in [Install Node.js on Windows with PowerShell](#install-nodejs-on-windows-with-powershell). Then run the Windows build commands from the project root in [VS Code webview setup](./README.md#vs-code-webview-setup).

### Issue: VS Code webview won't start

**Solution:** Check that the extension is installed on the workspace host and at least two models are available to extensions. See [VS Code webview setup](./README.md#vs-code-webview-setup).

If the notification says `Python was not found` or `server exited (9009)`, install the fresh 0.1.2 VSIX and reload VS Code. In PowerShell, verify `py -3.12 --version` and run `py -3.12 architect.py install`; if using another Python, set **Cloud Architect: Python** to its full executable path and install dependencies with that interpreter.

### Issue: Cloud Architect command is missing

**Solution:** Build a fresh VSIX and install it via **Extensions → ... → Install from VSIX...**; an existing VSIX may be stale. Ensure **Agentic Cloud Architect** is enabled on the workspace host, search for `Cloud Architect` in the Command Palette, and run **Developer: Reload Window**. Use **Developer: Show Running Extensions** to verify activation. See [VS Code webview setup](./README.md#vs-code-webview-setup).

### Issue: MCP endpoint model configuration errors

**Solution:**
1. Check environment variables are set:
   ```bash
   echo $LLM_MODEL
   ```

2. For Gemini: Verify API key from [aistudio.google.com/apikey](https://aistudio.google.com/apikey)

3. For Ollama: Ensure `ollama serve` is running in another terminal

4. Ensure the MCP server process receives the variables (terminal variables don't persist across sessions)

### Issue: VS Code model selection fails

**Solution:** Approve model access when prompted and confirm two distinct models are available to extensions. Reopen the webview after changing access.

### Issue: "VS Code model returned an empty response" error

**Solution:** See [TROUBLESHOOTING_EMPTY_RESPONSE.md](./TROUBLESHOOTING_EMPTY_RESPONSE.md). The system automatically retries 3 times before showing this error. If it persists, try:
1. Switching to different models (some may be overloaded)
2. Restarting VS Code
3. Checking your internet connection
4. Using endpoint mode with an external API instead of VS Code models

### Issue: MCP server appears connected but tools fail

**Solution:**
1. For host mode, Copilot must support model sampling (requires recent VS Code version)
2. Check that you're using two **different** model IDs for research and review
3. See VS Code logs: **Help → Toggle Developer Tools**

---

## Next Steps

- **VS Code webview users:** Start with QUICKSTART.md for a detailed walkthrough
- **MCP users:** See main README section on "IDE host-model quickstart"
- **Terraform:** Always review generated Terraform before applying. Never auto-apply.

---

## Support

For issues or questions:
1. Check the main [README.md](./README.md) for detailed documentation
2. Review this setup guide's troubleshooting section
3. Check if Graphviz and Python 3.11+ are installed
4. Verify model endpoints are configured correctly
