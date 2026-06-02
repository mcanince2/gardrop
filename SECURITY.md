# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability, please report it **privately** by
emailing **mcan.ince3@gmail.com**. Do not open a public issue for security
problems. You'll get a response as soon as possible.

## Secrets & API keys

Gardrop never ships with embedded credentials. Your Google Gemini and Pinterest
keys live only in a local `.env` file, which is git-ignored. When contributing:

- Never commit a real `.env` — use `.env.example` as the template.
- Never paste API keys into issues, pull requests, or logs.
- Keys are read at runtime from the environment or the in-app Settings panel.

## Supported Versions

The latest release on the `main` branch is supported.
