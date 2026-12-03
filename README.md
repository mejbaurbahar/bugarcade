# BugArcade

**Autonomous AI QA Testers for Websites (Web & Phone View) and Mobile Apps (iOS & Android).**

- **Live Website**: [https://arcade.sqatesting.com](https://arcade.sqatesting.com)
- **38+ Real Device Profiles**: Apple, Samsung, Google Pixel, OnePlus, Xiaomi, Nothing, Lenovo, Dell, Microsoft, LG, and Desktop 1080p / QHD / 4K / Ultrawide monitors.
- **3 Testing Modes**:
  1. **Website (Web View)** — Desktop & Laptop screens (1280×800 to 4K Ultrawide)
  2. **Website (Phone View)** — Mobile & Tablet screens (iOS WebKit & Android Chromium)
  3. **Mobile App Testing** — Flutter, React Native, Expo, Kotlin, Swift on Android emulators & iOS Simulators

## Quick Start

```bash
# Start the BugArcade Dashboard & Multi-Device Tester
python3 scripts/dashboard.py --demo

# Or run a live multi-device test from CLI and generate SUMMARY.md + HTML Report
python3 scripts/live_test.py \
  --url https://arcade.sqatesting.com \
  --devices iphone-16-pro,galaxy-s24,macbook-air-13,desktop-fhd \
  --report
```

See [AI_GUIDE.md](AI_GUIDE.md) for using BugArcade with any AI assistant or HTTP API.
