# Troubleshooting: "VS Code model returned an empty response" Error

## Problem

When using the Agentic Cloud Architect with VS Code models, you may encounter this error:

```
ValueError: VS Code model returned an empty response. Try again.
```

This error occurs when a selected language model returns no content in its response.

## Root Causes

The empty response can happen when:

1. **Model Timeout**: The selected model took too long to respond and timed out before returning content
2. **Model Crash**: The language model service crashed or became unavailable mid-request
3. **Request Cancelled**: The request was cancelled (e.g., by closing VS Code or the webview)
4. **Model Overload**: The model service is under heavy load and dropped the response
5. **Network Issue**: A temporary network hiccup prevented the response from being delivered

## Solution: Automatic Retries (v1.1+)

We've implemented automatic retry logic with exponential backoff across all model backends:

### For VS Code Webview (`src/web/vscode_backend.py`)
- **3 automatic retries** with exponential backoff (wait 1s, 2s, 4s)
- **Better error messages** explaining possible causes
- **Logging** to help debug the issue

### For MCP Host Mode (`src/host_llm.py`)
- **Detailed error messages** with guidance for different failure modes
- **Diagnostic information** about which model failed and why

### For Endpoint Mode (`src/llm.py`)
- **3 automatic retries** for both HTTP errors and empty responses
- **Logging** to track which attempt failed and why
- **Network resilience** with proper HTTP error handling

## What to Do

### First Attempt
When you see this error, the system will **automatically retry up to 3 times**. Usually it succeeds on retry.

### If It Keeps Happening

1. **Check VS Code Model Availability**
   - Open VS Code Command Palette: `Ctrl+Shift+P` (Windows/Linux) or `Cmd+Shift+P` (macOS)
   - Search for "Models" or check your model provider's status
   - Verify both the research and review models are available

2. **Switch Models**
   - Close Cloud Architect (`Ctrl+Shift+P` → "Close Webview")
   - Try different models (some models may be overloaded or unstable)
   - Re-open Cloud Architect and select different research/review models

3. **Check VS Code Logs**
   - Open VS Code Output panel: `Ctrl+Shift+U`
   - Look for Cloud Architect or Python output
   - Report any error messages shown there

4. **Check Network**
   - Verify your internet connection is stable
   - If behind a proxy/firewall, ensure model requests are allowed

5. **Restart VS Code**
   - Close and reopen VS Code
   - This refreshes model connections and clears any stale state

## Implementation Details

The fix improves resilience in three ways:

1. **Detection**: The bridge now explicitly checks if the model returns empty content
2. **Diagnosis**: Better error messages explain possible causes
3. **Recovery**: Automatic retries with backoff before giving up

### Code Changes

**vscode_backend.py**
- Added `logging` for diagnostics
- Added retry loop with exponential backoff (2^n seconds)
- Better error messages at each stage

**host_llm.py**
- Improved error message with diagnostic hints
- Explains that the issue may be model-related or network-related

**llm.py** (Endpoint mode)
- Added logging throughout the retry process
- Separate handling for HTTP errors vs. empty responses
- Better traceback information

**extension.js** (VS Code Bridge)
- Added explicit check for empty responses after streaming
- Descriptive error message about likely causes

## Prevention

To minimize these errors in the future:

1. **Use Stable Models**: Prefer well-known, stable models from your provider
2. **Adequate Timeouts**: The system uses 180s timeouts; ensure your network supports this
3. **Dedicated Connection**: Avoid running during high-traffic periods on shared networks
4. **Monitor Provider Status**: Check your model provider's status page if issues persist
5. **Resource Limits**: Ensure your system has adequate memory and CPU

## Still Having Issues?

If retries don't help:

1. File an issue with:
   - The exact error message
   - Which models you selected (research and review)
   - How many retry attempts occurred before failure
   - Any error details from VS Code Output panel

2. Check for known issues:
   - [Project Issues](https://github.com/eyalestrin/agentic-cloud-architect/issues)
   - Your model provider's status page

3. Alternative: Use Endpoint Mode
   - Configure `LLM_MODEL` and `LLM_API_KEY` environment variables
   - Use external API endpoints instead of VS Code models
   - See [SETUP_GUIDE.md](./SETUP_GUIDE.md) for details
