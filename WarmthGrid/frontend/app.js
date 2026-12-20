(function () {
  "use strict";

  const API_BASE = (window.WARMTHGRID_API_BASE || "").replace(/\/$/, "");
  const IS_STATIC_HOST =
    !API_BASE &&
    (location.protocol === "file:" ||
      location.hostname.endsWith(".github.io") ||
      Boolean(window.WARMTHGRID_FORCE_DEMO_ENGINE));
  let usingBrowserEngine = IS_STATIC_HOST;
  const state = {
    dashboard: null,
    activePlan: [],
    activeTab: "shelters",
  };

  const $ = (id) => document.getElementById(id);

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function toast(message, kind = "info") {
    const el = document.createElement("div");
    el.className = `toast ${kind}`;
    el.textContent = message;
    $("toastContainer").appendChild(el);
    setTimeout(() => {
      el.remove();
    }, 4200);
  }

  async function api(path, options = {}) {
    if (usingBrowserEngine && window.WarmthGridDemoEngine) {
      return window.WarmthGridDemoEngine.handle(path, options);
    }
    const url = `${API_BASE}${path}`;
    try {
      const res = await fetch(url, {
        ...options,
        headers: {
          "Content-Type": "application/json",
          ...(options.headers || {}),
        },
      });
      const contentType = res.headers.get("content-type") || "";
      if (!API_BASE && res.status === 404 && !contentType.includes("application/json") && window.WarmthGridDemoEngine) {
        usingBrowserEngine = true;
        return window.WarmthGridDemoEngine.handle(path, options);
      }
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const err = new Error(data.error || `HTTP ${res.status}`);
        err.status = res.status;
        err.data = data;
        throw err;
      }
      return data;
    } catch (err) {
      if (!API_BASE && !err.status && window.WarmthGridDemoEngine) {
        usingBrowserEngine = true;
        return window.WarmthGridDemoEngine.handle(path, options);
      }
      throw err;
    }
  }

  function setBusy(btn, busy, label) {
    if (!btn) return;
    if (busy) {
      btn.dataset.origText = btn.textContent;
      btn.textContent = label || "Working...";
      btn.disabled = true;
    } else {
      if (btn.dataset.origText) btn.textContent = btn.dataset.origText;
      btn.disabled = false;
    }
  }

  // Theme toggle
  function initTheme() {
    const saved = localStorage.getItem("warmthgrid-theme");
    const theme = saved || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    document.documentElement.dataset.theme = theme;
    $("btnTheme").textContent = theme === "dark" ? "Light" : "Dark";
  }

  function toggleTheme() {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("warmthgrid-theme", next);
    $("btnTheme").textContent = next === "dark" ? "Light" : "Dark";
    renderMap();
  }

  // Dashboard refresh
  async function loadDashboard() {
    try {
      const data = await api("/dashboard");
      state.dashboard = data;
      renderAll();
    } catch (err) {
      $("modePill").textContent = "offline";
      toast(`Could not reach backend: ${err.message}`, "error");
    }
  }

  function renderAll() {
    const d = state.dashboard;
    if (!d) return;

    const pill = $("modePill");
    if (d.mode === "dynamodb") {
      pill.textContent = `AWS live · ${d.region}`;
      pill.classList.add("aws");
    } else if (d.mode === "github-pages-demo") {
      pill.textContent = "GitHub Pages · interactive";
      pill.classList.remove("aws");
    } else {
      pill.textContent = "local replica";
      pill.classList.remove("aws");
    }

    const s = d.summary || {};
    $("kpiShelters").textContent = s.active_shelters ?? 0;
    $("kpiColdWave").textContent = `${s.cold_wave_shelters ?? 0} in cold-wave zone`;
    $("kpiColdest").textContent = s.coldest_feels_like_c !== null && s.coldest_feels_like_c !== undefined
      ? `${s.coldest_feels_like_c}°C`
      : "--";
    $("kpiColdestSub").textContent = s.coldest_feels_like_c !== null && s.coldest_feels_like_c !== undefined && s.coldest_feels_like_c <= d.cold_wave_threshold_c
      ? "Below threshold — alert active"
      : "Above cold-wave threshold";
    $("kpiDeficit").textContent = s.total_deficit ?? 0;
    $("kpiCoverage").textContent = `${s.coverage_pct ?? 0}% fulfilled (${s.total_units_fulfilled ?? 0}/${s.total_units_needed ?? 0})`;
    $("kpiStock").textContent = s.available_donation_units ?? 0;
    $("kpiAlerts").textContent = `${s.alert_count ?? 0} alerts logged`;

    const hasData = (d.shelters || []).length > 0 || (d.donations || []).length > 0;
    $("emptyBanner").classList.toggle("hidden", hasData);
    $("workspaceGrid").classList.toggle("hidden", !hasData);
    $("tablesCard").classList.toggle("hidden", !hasData);

    $("countShelters").textContent = (d.shelters || []).length;
    $("countDonations").textContent = (d.donations || []).length;
    $("countAlerts").textContent = (d.alerts || []).length;

    renderSheltersTable();
    renderDonationsTable();
    renderAlerts();
    renderMap();
  }

  function sumMap(obj) {
    return Object.values(obj || {}).reduce((a, b) => a + (Number(b) || 0), 0);
  }

  function renderSheltersTable() {
    const tbody = $("sheltersTbody");
    const rows = state.dashboard?.shelters || [];
    tbody.innerHTML = rows.map((sh) => {
      const needTotal = sumMap(sh.needs);
      const doneTotal = sumMap(sh.fulfilled);
      const pct = needTotal > 0 ? Math.min(100, Math.round((doneTotal / needTotal) * 100)) : 100;
      const fillCls = pct < 35 ? "low" : pct < 75 ? "mid" : "";
      const needsLine = Object.entries(sh.needs || {})
        .filter(([, v]) => v > 0)
        .map(([k, v]) => `${k[0].toUpperCase()}:${sh.fulfilled?.[k] || 0}/${v}`)
        .join(" · ");
      const fl = Number(sh.feels_like_c ?? sh.current_temp_c ?? 0);
      return `
        <tr>
          <td>
            <div class="cell-title">${esc(sh.name)}</div>
            <div class="cell-sub mono">${esc(sh.pin_code)} · ${esc(sh.city)} · v${esc(sh.version)}</div>
          </td>
          <td class="mono">
            <strong>${esc(fl.toFixed(1))}°C</strong>
            <div class="cell-sub">actual ${esc(Number(sh.current_temp_c).toFixed(1))}°C (${esc(sh.weather_source || "manual")})</div>
          </td>
          <td><span class="badge badge-${esc(sh.urgency)}">${esc(sh.urgency)}</span></td>
          <td class="mono cell-sub">${esc(needsLine)}</td>
          <td>
            <div class="progress"><div class="progress-fill ${fillCls}" style="width:${pct}%"></div></div>
            <div class="cell-sub mono">${pct}% (${doneTotal}/${needTotal})</div>
          </td>
          <td>
            <button class="btn btn-sm" type="button" data-bump="${esc(sh.shelter_id)}" data-blankets="${esc(sh.needs?.blankets || 0)}">+15 blankets</button>
          </td>
        </tr>
      `;
    }).join("");

    tbody.querySelectorAll("[data-bump]").forEach((btn) => {
      btn.addEventListener("click", () => bumpShelterNeed(btn.dataset.bump, Number(btn.dataset.blankets)));
    });
  }

  function renderDonationsTable() {
    const tbody = $("donationsTbody");
    const rows = state.dashboard?.donations || [];
    tbody.innerHTML = rows.map((dn) => {
      const disabled = Number(dn.quantity_available) <= 0 ? "disabled" : "";
      return `
        <tr>
          <td>
            <div class="cell-title">${esc(dn.donor_name)}</div>
            <div class="cell-sub">${esc(dn.collection_point)} · <span class="mono">${esc(dn.pin_code)}</span></div>
          </td>
          <td><strong>${esc(dn.item_type)}</strong></td>
          <td class="mono"><strong>${esc(dn.quantity_available)}</strong> / ${esc(dn.quantity_total)}</td>
          <td><span class="badge badge-${esc(dn.status)}">${esc(dn.status)}</span></td>
          <td class="mono">v${esc(dn.version)}</td>
          <td>
            <button class="btn btn-sm" type="button" ${disabled} data-claim-id="${esc(dn.donation_id)}">Claim</button>
          </td>
        </tr>
      `;
    }).join("");

    tbody.querySelectorAll("[data-claim-id]").forEach((btn) => {
      btn.addEventListener("click", () => openClaimModal(btn.dataset.claimId));
    });
  }

  function renderAlerts() {
    const el = $("alertsList");
    const alerts = state.dashboard?.alerts || [];
    if (!alerts.length) {
      el.innerHTML = `<div class="cell-sub">No alerts logged yet. Run a Cold-Wave Check or commit an allocation.</div>`;
      return;
    }
    el.innerHTML = alerts.map((a) => `
      <div class="alert-row ${esc(a.severity)}">
        <div>
          <span class="badge badge-${esc(a.severity)}">${esc(a.alert_type.replace("_", " "))}</span>
          <span style="margin-left:8px;">${esc(a.message)}</span>
        </div>
        <div class="cell-sub mono">${esc(a.created_at || "")} · SNS: ${esc(a.sns_message_id || "n/a")}</div>
      </div>
    `).join("");
  }

  // Stylized North-India corridor projection (offline-safe, zero mapbox key)
  function project(lat, lng) {
    const minLat = 22.0, maxLat = 35.0;
    const minLng = 73.2, maxLng = 86.2;
    const x = 44 + ((lng - minLng) / (maxLng - minLng)) * 592;
    const y = 326 - ((lat - minLat) / (maxLat - minLat)) * 288;
    return [Math.max(24, Math.min(656, x)), Math.max(24, Math.min(336, y))];
  }

  function renderMap() {
    const svg = $("corridorMap");
    if (!svg || !state.dashboard) return;
    const shelters = state.dashboard.shelters || [];
    const donations = state.dashboard.donations || [];

    const shelterById = Object.fromEntries(shelters.map((s) => [s.shelter_id, s]));
    const donationById = Object.fromEntries(donations.map((d) => [d.donation_id, d]));

    const gridLines = [];
    for (let x = 60; x < 680; x += 80) {
      gridLines.push(`<line x1="${x}" y1="0" x2="${x}" y2="360" stroke="var(--map-grid)" stroke-width="1"/>`);
    }
    for (let y = 45; y < 360; y += 65) {
      gridLines.push(`<line x1="0" y1="${y}" x2="680" y2="${y}" stroke="var(--map-grid)" stroke-width="1"/>`);
    }

    // Rough stylized silhouette of North/Central India winter belt
    const regionPoly = "110,45 205,36 270,105 340,145 480,192 615,215 628,285 520,312 365,332 180,315 80,260 66,145";

    const routePaths = (state.activePlan || []).slice(0, 12).map((leg) => {
      const s = shelterById[leg.shelter_id];
      const d = donationById[leg.donation_id];
      if (!s || !d) return "";
      const [x1, y1] = project(Number(d.lat), Number(d.lng));
      const [x2, y2] = project(Number(s.lat), Number(s.lng));
      const mx = (x1 + x2) / 2;
      const my = Math.min(y1, y2) - 24;
      return `<path d="M ${x1.toFixed(1)} ${y1.toFixed(1)} Q ${mx.toFixed(1)} ${my.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}" fill="none" stroke="var(--accent-warm)" stroke-width="2.1" stroke-dasharray="5 4" opacity="0.85"/>`;
    }).join("");

    const donorNodes = donations.filter((d) => Number(d.quantity_available) > 0).map((d) => {
      const [x, y] = project(Number(d.lat), Number(d.lng));
      return `
        <g transform="translate(${x.toFixed(1)}, ${y.toFixed(1)})">
          <rect x="-5" y="-5" width="10" height="10" transform="rotate(45)" fill="var(--accent-ok)" stroke="var(--bg-surface)" stroke-width="1.5"/>
          <title>${esc(d.donor_name)}: ${esc(d.quantity_available)} ${esc(d.item_type)} (${esc(d.pin_code)})</title>
        </g>
      `;
    }).join("");

    // De-duplicate / cluster labels for nearby shelters in the same city (e.g. Delhi)
    const labelBuckets = new Map();
    const shelterNodes = shelters.map((s) => {
      const [x, y] = project(Number(s.lat), Number(s.lng));
      const deficit = Math.max(0, sumMap(s.needs) - sumMap(s.fulfilled));
      const r = Math.max(7, Math.min(18, 6 + Math.sqrt(deficit) * 0.72));
      const fl = Number(s.feels_like_c ?? s.current_temp_c ?? 10);
      const fill = (s.urgency === "critical" || fl <= 2.5)
        ? "var(--accent-alert)"
        : (s.urgency === "high" || fl <= 6.0)
          ? "var(--accent-warm)"
          : "var(--accent-cold)";
      const cityKey = s.city.split(" (")[0];
      if (!labelBuckets.has(cityKey)) {
        labelBuckets.set(cityKey, { city: cityKey, x, y, r, count: 0, coldest: fl });
      }
      const b = labelBuckets.get(cityKey);
      b.count += 1;
      b.coldest = Math.min(b.coldest, fl);
      b.r = Math.max(b.r, r);
      return `
        <g>
          <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(r + 5).toFixed(1)}" fill="${fill}" opacity="0.16"/>
          <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(1)}" fill="${fill}" stroke="var(--bg-surface)" stroke-width="2"/>
          <title>${esc(s.name)} (${esc(s.pin_code)}) — ${esc(fl.toFixed(1))}°C, deficit ${deficit}</title>
        </g>
      `;
    }).join("");

    const labelNodes = Array.from(labelBuckets.values()).map((b) => {
      const suffix = b.count > 1 ? ` (${b.count})` : "";
      const text = `${b.city}${suffix} ${b.coldest.toFixed(1)}°C`;
      const lx = b.x > 470 ? b.x - b.r - 8 : b.x + b.r + 8;
      const anchor = b.x > 470 ? "end" : "start";
      return `<text x="${lx.toFixed(1)}" y="${(b.y + 4).toFixed(1)}" text-anchor="${anchor}" fill="var(--text-primary)" font-size="11.5" font-weight="600" font-family="var(--font-sans)">${esc(text)}</text>`;
    }).join("");

    svg.innerHTML = `
      <rect width="680" height="360" fill="var(--map-bg)"/>
      ${gridLines.join("")}
      <polygon points="${regionPoly}" fill="var(--map-land)" stroke="var(--map-stroke)" stroke-width="1.5" stroke-linejoin="round"/>
      ${routePaths}
      ${donorNodes}
      ${shelterNodes}
      ${labelNodes}
      <text x="16" y="24" fill="var(--text-muted)" font-size="10.5" font-family="var(--font-mono)">22°N–35°N · 73°E–86°E (PIN centroid projection)</text>
    `;
  }

  // Actions
  async function handleSeed(btn) {
    setBusy(btn, true, "Seeding...");
    try {
      const data = await api("/demo/seed", { method: "POST", body: "{}" });
      state.dashboard = data;
      state.activePlan = [];
      renderAll();
      toast("Loaded 6 winter shelters & 7 donor bundles.", "success");
    } catch (err) {
      toast(err.message, "error");
    } finally {
      setBusy(btn, false);
    }
  }

  async function handleWeatherCheck(simulatedDrop = 0, btn = null) {
    setBusy(btn, true, "Checking...");
    try {
      const res = await api("/weather/check", {
        method: "POST",
        body: JSON.stringify({ simulated_drop_c: simulatedDrop, allow_live_network: true }),
      });
      await loadDashboard();
      const modeNote = simulatedDrop > 0 ? ` (simulated -${simulatedDrop}°C drop)` : "";
      toast(`Checked ${res.checked_count} shelter PINs${modeNote}. ${res.alerts_triggered} cold-wave alerts triggered.`, res.alerts_triggered > 0 ? "success" : "info");
    } catch (err) {
      toast(err.message, "error");
    } finally {
      setBusy(btn, false);
    }
  }

  async function handleAllocate(commit) {
    const btn = commit ? $("btnCommitMatch") : $("btnPreviewMatch");
    setBusy(btn, true, commit ? "Locking..." : "Scoring...");
    try {
      const itemType = $("itemFilter").value;
      const res = await api("/allocate", {
        method: "POST",
        body: JSON.stringify({ commit, item_type: itemType || null, volunteer: "Dispatch Console" }),
      });
      state.activePlan = res.allocations || [];
      renderPlan(res);
      if (commit) {
        await loadDashboard();
        const conflicts = (res.conflicts || []).length;
        toast(`Locked ${res.committed_legs.length} route leg(s). ${conflicts} conflict(s) blocked.`, "success");
      } else {
        renderMap();
        toast(`Computed ${state.activePlan.length} ranked route leg(s).`, "info");
      }
    } catch (err) {
      toast(err.message, "error");
    } finally {
      setBusy(btn, false);
    }
  }

  function renderPlan(res) {
    const sum = res.summary || {};
    const bar = $("planSummary");
    bar.classList.remove("hidden");
    bar.innerHTML = `
      <span><strong>${esc(sum.total_units_allocated || 0)}</strong> / ${esc(sum.total_units_needed || 0)} units matched (${esc(sum.coverage_pct || 0)}%)</span>
      <span class="mono">${res.committed ? "COMMITTED · SNS sent" : "PREVIEW (dry run)"}</span>
    `;

    const list = $("planList");
    const legs = res.allocations || [];
    if (!legs.length) {
      list.innerHTML = `<div class="cell-sub">No matching stock available for the open deficit. Log a new donor bundle or reload demo data.</div>`;
      return;
    }

    list.innerHTML = legs.map((l) => `
      <div class="plan-row">
        <div class="plan-row-top">
          <span>${esc(l.quantity)} ${esc(l.item_type)} &rarr; ${esc(l.shelter_name)}</span>
          <span class="mono" style="color:var(--accent-warm)">${esc(l.priority_score)}/100</span>
        </div>
        <div class="plan-route">From ${esc(l.donor_name)} (${esc(l.donor_pin)}) · ${esc(l.distance_km)} km · ${esc(l.shelter_feels_like_c)}°C</div>
        <div class="score-bar-row">
          <span class="score-chip">Cold ${esc(l.score_breakdown.cold_severity)}</span>
          <span class="score-chip">Urg ${esc(l.score_breakdown.urgency_vulnerability)}</span>
          <span class="score-chip">Gap ${esc(l.score_breakdown.deficit_ratio)}</span>
          <span class="score-chip">Prox ${esc(l.score_breakdown.proximity)}</span>
        </div>
      </div>
    `).join("");
  }

  async function handleSimulateRace() {
    const btn = $("btnSimRace");
    setBusy(btn, true, "Testing...");
    try {
      const res = await api("/claims/simulate-race", { method: "POST", body: JSON.stringify({ quantity: 5 }) });
      $("raceIdle").classList.add("hidden");
      const wrap = $("raceResult");
      wrap.classList.remove("hidden");
      wrap.innerHTML = (res.outcomes || []).map((o) => {
        const win = o.status === "SUCCEEDED";
        return `
          <div class="race-box ${win ? "win" : "blocked"}">
            <div class="race-status">${esc(o.http_status)} · ${esc(o.status)}</div>
            <div><strong>${esc(o.volunteer)}</strong></div>
            <div class="cell-sub mono" style="margin-top:3px;">
              ${win
                ? `Claim ${esc(o.claim_id)} · v${esc(res.expected_version)} → v${esc(o.new_version)} (${esc(o.remaining_after)} left)`
                : esc(o.reason)}
            </div>
          </div>
        `;
      }).join("");
      await loadDashboard();
      toast(`Race guard passed: ${res.winners} winner, ${res.blocked} blocked with 409.`, "success");
    } catch (err) {
      toast(err.message, "error");
    } finally {
      setBusy(btn, false);
    }
  }

  async function bumpShelterNeed(shelterId, currentBlankets) {
    try {
      await api(`/shelters/${encodeURIComponent(shelterId)}`, {
        method: "PATCH",
        body: JSON.stringify({ needs: { blankets: currentBlankets + 15 } }),
      });
      await loadDashboard();
      toast("Shelter need updated mid-route (+15 blankets).", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  }

  // Modals
  function openModal(id) { $(id).classList.remove("hidden"); }
  function closeModal(id) { $(id).classList.add("hidden"); }

  function openClaimModal(donationId) {
    const don = (state.dashboard?.donations || []).find((d) => d.donation_id === donationId);
    if (!don) return;
    $("claimDonId").value = don.donation_id;
    $("claimExpVer").value = don.version;
    $("claimMeta").textContent = `${don.donor_name} · ${don.quantity_available} ${don.item_type} left (lock v${don.version})`;
    $("claimQty").value = Math.min(10, Number(don.quantity_available));
    $("claimQty").max = don.quantity_available;
    $("claimShelter").innerHTML = (state.dashboard?.shelters || [])
      .map((s) => `<option value="${esc(s.shelter_id)}">${esc(s.name)} (${esc(s.pin_code)})</option>`)
      .join("");
    openModal("modalClaim");
  }

  function switchTab(name) {
    state.activeTab = name;
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
    $("tabShelters").classList.toggle("hidden", name !== "shelters");
    $("tabDonations").classList.toggle("hidden", name !== "donations");
    $("tabAlerts").classList.toggle("hidden", name !== "alerts");
  }

  // Event bindings
  document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    $("btnTheme").addEventListener("click", toggleTheme);
    $("btnLoadDemo").addEventListener("click", (e) => handleSeed(e.currentTarget));
    $("btnEmptySeed").addEventListener("click", (e) => handleSeed(e.currentTarget));
    $("btnWeatherCheck").addEventListener("click", (e) => handleWeatherCheck(0, e.currentTarget));
    $("btnSimulateDrop").addEventListener("click", (e) => handleWeatherCheck(4.0, e.currentTarget));
    $("btnPreviewMatch").addEventListener("click", () => handleAllocate(false));
    $("btnCommitMatch").addEventListener("click", () => handleAllocate(true));
    $("btnSimRace").addEventListener("click", handleSimulateRace);
    $("btnAddShelter").addEventListener("click", () => openModal("modalShelter"));
    $("btnAddDonation").addEventListener("click", () => openModal("modalDonation"));

    document.querySelectorAll(".tab-btn").forEach((b) => {
      b.addEventListener("click", () => switchTab(b.dataset.tab));
    });
    document.querySelectorAll("[data-close]").forEach((b) => {
      b.addEventListener("click", () => closeModal(b.dataset.close));
    });

    $("formShelter").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await api("/shelters", {
          method: "POST",
          body: JSON.stringify({
            name: $("shlName").value.trim(),
            pin_code: $("shlPin").value.trim(),
            urgency: $("shlUrgency").value,
            needs: {
              blankets: Number($("shlBlankets").value || 0),
              jackets: Number($("shlJackets").value || 0),
              heaters: Number($("shlHeaters").value || 0),
              mats: Number($("shlMats").value || 0),
            },
          }),
        });
        closeModal("modalShelter");
        e.target.reset();
        await loadDashboard();
        toast("Shelter need saved.", "success");
      } catch (err) {
        toast(err.message, "error");
      }
    });

    $("formDonation").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await api("/donations", {
          method: "POST",
          body: JSON.stringify({
            donor_name: $("donName").value.trim(),
            collection_point: $("donPoint").value.trim(),
            pin_code: $("donPin").value.trim(),
            item_type: $("donItem").value,
            quantity_total: Number($("donQty").value),
          }),
        });
        closeModal("modalDonation");
        e.target.reset();
        await loadDashboard();
        toast("Donor bundle logged.", "success");
      } catch (err) {
        toast(err.message, "error");
      }
    });

    $("formClaim").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await api("/claims", {
          method: "POST",
          body: JSON.stringify({
            donation_id: $("claimDonId").value,
            shelter_id: $("claimShelter").value,
            quantity: Number($("claimQty").value),
            expected_version: Number($("claimExpVer").value),
            volunteer: $("claimVolunteer").value.trim(),
          }),
        });
        closeModal("modalClaim");
        await loadDashboard();
        toast("Bundle claimed and shelter updated atomically.", "success");
      } catch (err) {
        toast(err.status === 409 ? `Blocked by lock: ${err.message}` : err.message, "error");
        await loadDashboard();
      }
    });

    loadDashboard();
  });
})();
