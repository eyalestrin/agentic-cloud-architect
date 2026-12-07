# Agentic Cloud Architect for VS Code

Install the freshly built `agentic-cloud-architect-0.1.2.vsix` in the VS Code window where the project is open. Then open the Command Palette, search for `Cloud Architect`, and run **Cloud Architect: Open with VS Code Models**.
Choose two different available models in the webview and review the data-sharing notice.
The project dependencies must already be installed with `architect.py install`.
On Windows, bare `python` and `python3` settings use `py -3` to avoid Microsoft Store app execution aliases. Install the project dependencies with that same Python version (`py -3 architect.py install`), or set **Cloud Architect: Python** to the absolute path of the non-virtual-environment interpreter used to install them.
See the project README for installation, permissions, and limitations.
