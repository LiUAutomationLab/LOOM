# Security

Please do not open a public issue for a security problem. Use **Report a vulnerability** under the repository's
[Security tab](https://github.com/LiUAutomationLab/LOOM/security). Say what you did, what happened and which version you run (File → About LOOM).
We are a small research group: we read every report, but cannot promise a fixed response time. Only the newest version on `main` gets fixes.

## What to know when you run LOOM

- It listens on `127.0.0.1` only, and has no login. Do not expose its port to a network or the internet.
- Open models and plugins from people you trust. MT files are not run as Python, but a model can take much memory and time to build.
- The Chat sends your messages and the model's code to whichever model you choose. With a local Ollama model, nothing leaves your computer.
- API keys you enter stay on your computer. Never commit `.env` or paste a key in an issue.
