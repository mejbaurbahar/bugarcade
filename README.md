# BugArcade

**Autonomous AI QA Testers for Websites (Web & Phone View) and Mobile Apps (iOS & Android).**

- **Live Website & Demo**: [https://arcade.sqatesting.com](https://arcade.sqatesting.com)
- **Interactive Demo Map**: [https://arcade.sqatesting.com/app/](https://arcade.sqatesting.com/app/)
- **38+ Real Device Profiles**: Apple (iPhone 16 Pro Max → SE, iPad Pro/Air/mini, MacBook Pro/Air, iMac), Samsung (Galaxy S24 Ultra, S24, A54, Z Fold 5, Tab S9), Google (Pixel 9 Pro/8/7/6a, Pixel Tablet, Chromebook), OnePlus 12, Xiaomi 14, Nothing Phone (2), Lenovo ThinkPad, Dell XPS, Microsoft Surface, LG Ultrawide 34", and Desktop 1080p / QHD / 4K monitors.
- **License**: [MIT](LICENSE)

---

## How to Run & Use Easily (3 Steps)

### 1. Clone the repository
```bash
git clone https://github.com/mejbaurbahar/bugarcade.git
cd bugarcade
```

### 2. Install Python dependencies (one time)
```bash
pip install playwright pillow
python3 -m playwright install chromium
# Optional: install WebKit for iPhone/Safari engine testing
python3 -m playwright install webkit
```

### 3. Start the BugArcade Dashboard
```bash
python3 scripts/dashboard.py --demo
```
Open **`http://127.0.0.1:8765/`** in your browser (or `http://127.0.0.1:8765/home` for the landing page).

---

## Using the 3 Testing Modes

1. **🌐 Website (Web View)**
   - Click **Website (Web View)** in the top bar (or Quick Start panel).
   - Enter any URL (e.g. `https://nerja.ai` or `http://localhost:3000`).
   - Pick Desktop/Laptop sizes (`MacBook Air 13"`, `Desktop 1080p FHD`, `4K`, `Ultrawide`) and click **Start Test**.
2. **📱 Website (Phone View)**
   - Click **Website (Phone View)** in the top bar.
   - Pick Mobile/Tablet sizes (`iPhone 16 Pro`, `Samsung Galaxy S24`, `Pixel 7`, `iPad Air`, etc.) and click **Start Test**.
3. **📦 App Testing (iOS & Android)**
   - Click **App Testing** in the top bar to configure Android & iOS AI personas (`Explore`, `Improvement report`, or `Reproduce a bug`) and generate your `gh workflow run` command.

---

## Run from CLI or Any AI Agent

Run a multi-device test and generate `SUMMARY.md` + `report.html` + `report.json` in one command:

```bash
python3 scripts/live_test.py \
  --url https://arcade.sqatesting.com \
  --devices iphone-16-pro,galaxy-s24,ipad-air-11,macbook-air-13,desktop-fhd \
  --theme dark \
  --report
```

See [AI_GUIDE.md](AI_GUIDE.md) for the full HTTP API (`/api/devices`, `/api/test-screen`, `/api/report`, `/api/report.html`).
