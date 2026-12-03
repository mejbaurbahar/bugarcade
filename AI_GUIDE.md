# AI Agent Integration Guide

Any AI assistant or automation tool (Claude, Gemini, OpenAI/Codex, OpenRouter, DeepSeek, Qwen, Ollama, or custom scripts) can run multi-device screen tests and generate full QA reports using either the **CLI** or the **Dashboard HTTP API**.

## 1. CLI Mode (No Server Needed)

List all 38+ built-in devices (Apple, Samsung, Google, OnePlus, Xiaomi, Nothing, Lenovo, Dell, Microsoft, LG, Monitors):
```bash
python3 scripts/live_test.py --list-devices
```

Run a multi-screen test across Mobile, Tablet, Laptop, and Desktop and generate `report.html` + `report.json`:
```bash
python3 scripts/live_test.py \
  --url https://example.com \
  --devices iphone-16-pro,galaxy-s24,ipad-air-11,macbook-air-13,desktop-fhd \
  --theme dark \
  --report
```

## 2. Dashboard HTTP API (While `scripts/dashboard.py` is Running)

- **List all device profiles:**
  `GET http://127.0.0.1:8777/api/devices`
- **Run a live multi-device test:**
  ```bash
  curl -X POST http://127.0.0.1:8777/api/test-screen \
    -H "Content-Type: application/json" \
    -H "X-Dashboard: 1" \
    -d '{"url":"https://example.com","screens":[{"id":"iphone-16-pro"},{"id":"galaxy-s24"},{"id":"macbook-air-13"},{"id":"desktop-fhd"}],"theme":"dark","locale":"en-US"}'
  ```
- **Fetch structured JSON QA Report (Score, Grade, Device Matrix, Findings, Remediation):**
  `GET http://127.0.0.1:8777/api/report`
- **Open or download self-contained HTML QA Report:**
  `GET http://127.0.0.1:8777/api/report.html`
