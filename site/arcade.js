(() => {
  // 1. Scroll-reveal IntersectionObserver
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (e.isIntersecting) {
        e.target.classList.add("in");
        io.unobserve(e.target);
      }
    }
  }, { threshold: 0.12 });
  document.querySelectorAll(".reveal").forEach((el) => io.observe(el));

  // 2. Scroll-linked XP, Level (1/6..6/6), and Right-edge XP Pip Rail
  const xpEl = document.getElementById("hud-xp");
  const lvlEl = document.getElementById("hud-lvl");
  const pips = [...document.querySelectorAll(".xp-pip")];
  const stages = ["hero", "overworld", "skills", "projects", "services", "contact"]
    .map((id) => document.getElementById(id))
    .filter(Boolean);

  const onScroll = () => {
    const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    const pct = Math.min(1, Math.max(0, window.scrollY / max));
    if (xpEl) xpEl.textContent = String(Math.round(pct * 60000)).padStart(6, "0");
    if (pips.length) {
      const lit = Math.round(pct * pips.length);
      pips.forEach((p, i) => p.classList.toggle("on", i < lit));
    }
    if (lvlEl && stages.length) {
      let current = 1;
      stages.forEach((sec, idx) => {
        if (sec.getBoundingClientRect().top <= window.innerHeight * 0.45) current = idx + 1;
      });
      lvlEl.textContent = `${current}/${stages.length}`;
    }
  };
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // 3. RPG Terminal Tabs (BIO / LOADOUT / STATUS)
  const rpgBody = document.getElementById("rpg-body");
  const rpgContent = {
    bio: "BugArcade deploys autonomous AI personas across 38+ real Mobile, Tablet, Laptop, and Desktop devices plus iOS & Android apps — finding layout breaks, CSP/console errors, and UX blockers before users do.",
    loadout: "ENGINE: Playwright (Chromium + WebKit) · ANDROID: ADB + uiautomator · iOS: Simulator + AXe · REPORTS: SUMMARY.md + Self-Contained HTML/PDF + JSON API.",
    status: "● ONLINE · 38 DEVICE PROFILES LOADED · AI-READY CLI & HTTP API · HOSTED ON ARCADE.SQATESTING.COM",
  };
  document.querySelectorAll(".rpg-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".rpg-tab").forEach((t) => t.classList.remove("on"));
      tab.classList.add("on");
      if (rpgBody) rpgBody.textContent = rpgContent[tab.dataset.tab] || "";
    });
  });

  // 4. Interactive Skill Tree Nodes
  document.querySelectorAll(".skill-branch").forEach((branch) => {
    const desc = branch.querySelector(".sdesc");
    branch.querySelectorAll(".snode").forEach((btn) => {
      btn.addEventListener("click", () => {
        branch.querySelectorAll(".snode").forEach((b) => b.classList.remove("on"));
        btn.classList.add("on");
        if (desc) desc.textContent = btn.dataset.desc || "";
      });
    });
  });
  // 5. Fetch live GitHub Star count
  fetch("https://api.github.com/repos/mejbaurbahar/bugarcade")
    .then((r) => (r.ok ? r.json() : null))
    .then((d) => {
      const el = document.getElementById("gh-stars");
      if (el && d && typeof d.stargazers_count === "number") el.textContent = String(d.stargazers_count);
    })
    .catch(() => {});
})();
