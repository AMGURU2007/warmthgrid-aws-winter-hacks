/* Browser-only fallback engine for static hosting (e.g. GitHub Pages).
 * Mirrors WarmthGrid/backend/src/ (pin_data.py, weather.py, allocator.py, db.py)
 * so judges can test every button instantly with zero backend errors.
 * When deployed on AWS API Gateway (WARMTHGRID_API_BASE set) or local_server.py,
 * app.js calls the real Python Lambda handlers instead.
 */
(function () {
  "use strict";

  const ITEM_TYPES = ["blankets", "jackets", "heaters", "mats"];
  const COLD_WAVE_THRESHOLD_C = 6.0;
  const TEMP_COMFORT_THRESHOLD_C = 12.0;
  const STORAGE_KEY = "warmthgrid-pages-state-v1";
  const PIN_RE = /^[1-8][0-9]{5}$/;

  const PIN_DIRECTORY = {
    "110006": { city: "Delhi (Old Delhi)", lat: 28.6619, lng: 77.2274, base_temp_c: 5.2 },
    "110013": { city: "Delhi (Sarai Kale Khan)", lat: 28.5892, lng: 77.2569, base_temp_c: 5.8 },
    "110024": { city: "Delhi (Lajpat Nagar)", lat: 28.5677, lng: 77.2433, base_temp_c: 6.4 },
    "110085": { city: "Delhi (Rohini)", lat: 28.7041, lng: 77.1025, base_temp_c: 4.9 },
    "122001": { city: "Gurugram", lat: 28.4595, lng: 77.0266, base_temp_c: 6.1 },
    "201301": { city: "Noida", lat: 28.5706, lng: 77.3272, base_temp_c: 6.0 },
    "226001": { city: "Lucknow (Hazratganj)", lat: 26.8467, lng: 80.9462, base_temp_c: 7.2 },
    "226010": { city: "Lucknow (Gomti Nagar)", lat: 26.8542, lng: 81.0052, base_temp_c: 7.5 },
    "208001": { city: "Kanpur", lat: 26.4499, lng: 80.3319, base_temp_c: 6.8 },
    "302001": { city: "Jaipur (Civil Lines)", lat: 26.9124, lng: 75.7873, base_temp_c: 7.9 },
    "302015": { city: "Jaipur (Malviya Nagar)", lat: 26.8549, lng: 75.8243, base_temp_c: 8.1 },
    "160017": { city: "Chandigarh", lat: 30.7398, lng: 76.7827, base_temp_c: 4.4 },
    "143001": { city: "Amritsar", lat: 31.6340, lng: 74.8723, base_temp_c: 3.5 },
    "141001": { city: "Ludhiana", lat: 30.9010, lng: 75.8573, base_temp_c: 4.1 },
    "248001": { city: "Dehradun", lat: 30.3165, lng: 78.0322, base_temp_c: 4.2 },
    "190001": { city: "Srinagar", lat: 34.0837, lng: 74.7973, base_temp_c: 0.4 },
    "171001": { city: "Shimla", lat: 31.1048, lng: 77.1734, base_temp_c: 1.8 },
    "800001": { city: "Patna", lat: 25.5941, lng: 85.1376, base_temp_c: 8.6 },
    "462001": { city: "Bhopal", lat: 23.2599, lng: 77.4126, base_temp_c: 9.5 },
    "452001": { city: "Indore", lat: 22.7196, lng: 75.8577, base_temp_c: 10.4 },
  };

  const PREFIX_FALLBACK = {
    "11": ["Delhi NCR", 28.6139, 77.2090, 5.8],
    "12": ["Haryana", 28.4595, 77.0266, 6.2],
    "14": ["Punjab", 30.9010, 75.8573, 4.3],
    "16": ["Chandigarh", 30.7333, 76.7794, 4.4],
    "17": ["Himachal Pradesh", 31.1048, 77.1734, 2.2],
    "19": ["Kashmir", 34.0837, 74.7973, 0.8],
    "20": ["West UP / NCR", 28.5355, 77.3910, 6.2],
    "22": ["Awadh / Lucknow", 26.8467, 80.9462, 7.2],
    "24": ["Uttarakhand", 29.9457, 78.1642, 5.2],
    "30": ["Rajasthan East", 26.9124, 75.7873, 8.0],
    "80": ["Bihar / Patna", 25.5941, 85.1376, 8.6],
  };

  const URGENCY_WEIGHTS = { critical: 1.0, high: 0.72, medium: 0.42, low: 0.20 };
  const clamp = (v, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));
  const nowIso = () => new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  const shortId = () => Math.random().toString(16).slice(2, 10).toUpperCase();

  function httpErr(status, message, extra = {}) {
    const e = new Error(message);
    e.status = status;
    e.data = { error: message, ...extra };
    return e;
  }

  function resolvePin(pinRaw) {
    const pin = String(pinRaw || "").trim();
    if (!PIN_RE.test(pin)) {
      throw httpErr(400, `Invalid Indian PIN code '${pin}'. Must be 6 digits starting with 1-8.`);
    }
    if (PIN_DIRECTORY[pin]) {
      return { pin_code: pin, ...PIN_DIRECTORY[pin], known_pin: true };
    }
    const fb = PREFIX_FALLBACK[pin.slice(0, 2)];
    if (fb) {
      return { pin_code: pin, city: `${fb[0]} (${pin})`, lat: fb[1], lng: fb[2], base_temp_c: fb[3], known_pin: false };
    }
    return { pin_code: pin, city: `Zone ${pin.slice(0, 2)} (${pin})`, lat: 26.85, lng: 78.5, base_temp_c: 11.0, known_pin: false };
  }

  function haversineKm(lat1, lng1, lat2, lng2) {
    const r = 6371.0;
    const rad = Math.PI / 180;
    const dLat = (lat2 - lat1) * rad;
    const dLng = (lng2 - lng1) * rad;
    const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLng / 2) ** 2;
    return Math.round(r * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(Math.max(0, 1 - a))) * 10) / 10;
  }

  function feelsLikeC(tempC, windKmh) {
    if (tempC <= 15 && windKmh >= 4.8) {
      const w = Math.pow(windKmh, 0.16);
      const wc = 13.12 + 0.6215 * tempC - 11.37 * w + 0.3965 * tempC * w;
      return Math.round(Math.min(tempC, wc) * 10) / 10;
    }
    return Math.round((tempC - Math.max(0, windKmh - 8) * 0.08) * 10) / 10;
  }

  function loadState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.shelters) && Array.isArray(parsed.donations)) {
          return parsed;
        }
      }
    } catch (_) {}
    return { shelters: [], donations: [], alerts: [] };
  }

  function saveState(st) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(st));
    } catch (_) {}
  }

  const db = loadState();
  // Auto-seed demo data on first static visit so judges never see an empty screen
  if (!db.shelters.length && !db.donations.length) {
    seedDemo();
  }

  function buildDashboard() {
    const urgOrder = { critical: 0, high: 1, medium: 2, low: 3 };
    const shelters = [...db.shelters].sort((a, b) =>
      (urgOrder[a.urgency] ?? 2) - (urgOrder[b.urgency] ?? 2) || (a.feels_like_c - b.feels_like_c)
    );
    const donations = [...db.donations].sort((a, b) => String(b.updated_at).localeCompare(String(a.updated_at)));
    const alerts = [...db.alerts].sort((a, b) => String(b.created_at).localeCompare(String(a.created_at))).slice(0, 30);

    let totalNeed = 0, totalDone = 0, coldWave = 0, coldest = null;
    for (const s of shelters) {
      if (s.active === false) continue;
      const fl = Number(s.feels_like_c ?? s.current_temp_c ?? 20);
      if (fl <= COLD_WAVE_THRESHOLD_C) coldWave += 1;
      if (coldest === null || fl < coldest) coldest = fl;
      for (const it of ITEM_TYPES) {
        totalNeed += Math.max(0, Number(s.needs?.[it] || 0));
        totalDone += Math.max(0, Number(s.fulfilled?.[it] || 0));
      }
    }
    const stock = donations.reduce((acc, d) => acc + Math.max(0, Number(d.quantity_available || 0)), 0);
    return {
      mode: "github-pages-demo",
      region: "browser-sandbox",
      cold_wave_threshold_c: COLD_WAVE_THRESHOLD_C,
      summary: {
        active_shelters: shelters.length,
        cold_wave_shelters: coldWave,
        coldest_feels_like_c: coldest,
        total_units_needed: totalNeed,
        total_units_fulfilled: totalDone,
        total_deficit: Math.max(0, totalNeed - totalDone),
        available_donation_units: stock,
        coverage_pct: totalNeed > 0 ? Math.round((1000 * totalDone) / totalNeed) / 10 : 100.0,
        alert_count: alerts.length,
      },
      shelters,
      donations,
      alerts,
    };
  }

  function seedDemo() {
    const now = nowIso();
    const sRaw = [
      ["SHL-110006-01", "Kashmiri Gate Night Shelter", "110006", 140, 4.2, 2.1, "critical", 0.92, { blankets: 85, jackets: 45, heaters: 6, mats: 50 }, { blankets: 15, jackets: 10, heaters: 1, mats: 10 }],
      ["SHL-190001-01", "Lal Chowk Winter Transit Home", "190001", 95, 0.4, -2.0, "critical", 0.95, { blankets: 60, jackets: 40, heaters: 8, mats: 30 }, { blankets: 10, jackets: 5, heaters: 2, mats: 5 }],
      ["SHL-143001-01", "Hall Bazaar Rain Basera", "143001", 110, 3.5, 1.6, "high", 0.80, { blankets: 70, jackets: 35, heaters: 5, mats: 40 }, { blankets: 20, jackets: 12, heaters: 1, mats: 15 }],
      ["SHL-110013-02", "Sarai Kale Khan Relief Camp", "110013", 160, 5.6, 3.8, "high", 0.78, { blankets: 90, jackets: 50, heaters: 4, mats: 60 }, { blankets: 25, jackets: 15, heaters: 1, mats: 20 }],
      ["SHL-226001-01", "Charbagh Station Shelter", "226001", 120, 7.2, 5.9, "medium", 0.64, { blankets: 55, jackets: 30, heaters: 3, mats: 35 }, { blankets: 15, jackets: 10, heaters: 1, mats: 10 }],
      ["SHL-302001-01", "Sindhi Camp Night Shelter", "302001", 85, 8.4, 7.1, "medium", 0.55, { blankets: 40, jackets: 25, heaters: 2, mats: 25 }, { blankets: 18, jackets: 8, heaters: 1, mats: 10 }],
    ];
    db.shelters = sRaw.map(([id, name, pin, cap, t, fl, urg, vuln, needs, fulfilled]) => {
      const geo = resolvePin(pin);
      return { shelter_id: id, name, pin_code: pin, city: geo.city, lat: geo.lat, lng: geo.lng, capacity: cap, current_temp_c: t, feels_like_c: fl, urgency: urg, vulnerability_score: vuln, needs, fulfilled, version: 1, active: true, weather_source: "seed", updated_at: now };
    });

    const dRaw = [
      ["DON-110024-01", "Lajpat Nagar RWAs", "Central Market Community Hall", "110024", "blankets", 120],
      ["DON-201301-01", "Noida Sec-18 Tech Club", "Sector 18 Metro Dropoff", "201301", "blankets", 75],
      ["DON-141001-01", "Ludhiana Woollen Mill Co-op", "Industrial Area Gate 4", "141001", "blankets", 90],
      ["DON-110085-01", "Rohini Campus Drive", "DTU Main Gate Collection Desk", "110085", "jackets", 85],
      ["DON-160017-01", "Chandigarh Youth Circle", "Sector 17 Plaza Van", "160017", "jackets", 60],
      ["DON-122001-01", "Gurugram Winter Aid", "Cyber Hub Dropoff Tent", "122001", "heaters", 14],
      ["DON-226010-01", "Gomti Nagar Volunteers", "Patrakarpuram Store", "226010", "mats", 110],
    ];
    db.donations = dRaw.map(([id, donor, pt, pin, it, qty]) => {
      const geo = resolvePin(pin);
      return { donation_id: id, donor_name: donor, collection_point: pt, pin_code: pin, city: geo.city, lat: geo.lat, lng: geo.lng, item_type: it, quantity_total: qty, quantity_available: qty, status: "available", version: 1, claims: [], created_at: now, updated_at: now };
    });

    db.alerts = [
      { alert_id: "ALT-SEED-190001", alert_type: "cold_wave", severity: "critical", pin_code: "190001", shelter_id: "SHL-190001-01", temp_c: 0.4, feels_like_c: -2.0, message: "Severe cold wave at Lal Chowk Winter Transit Home (feels like -2.0°C). 50 blankets still needed.", sns_message_id: "pages-demo-local", created_at: now },
      { alert_id: "ALT-SEED-110006", alert_type: "cold_wave", severity: "critical", pin_code: "110006", shelter_id: "SHL-110006-01", temp_c: 4.2, feels_like_c: 2.1, message: "Cold wave alert at Kashmiri Gate Night Shelter (feels like 2.1°C). 70 blankets deficit open.", sns_message_id: "pages-demo-local", created_at: now },
    ];
    saveState(db);
    return buildDashboard();
  }

  function atomicClaim(donationId, shelterId, qty, volunteer, expectedVersion) {
    qty = Number(qty);
    if (!Number.isFinite(qty) || qty <= 0) throw httpErr(400, "Claim quantity must be a positive integer.");
    const don = db.donations.find((d) => d.donation_id === donationId);
    if (!don) throw httpErr(404, `Donation '${donationId}' not found.`);
    const shl = db.shelters.find((s) => s.shelter_id === shelterId);
    if (!shl) throw httpErr(404, `Shelter '${shelterId}' not found.`);

    if (Number(don.version) !== Number(expectedVersion)) {
      throw httpErr(409, `Concurrent claim detected on ${donationId}: expected v${expectedVersion}, current v${don.version} (${don.quantity_available} units left).`, { conflict: true, current_item: don });
    }
    if (Number(don.quantity_available) < qty) {
      throw httpErr(409, `Insufficient stock on ${donationId}: requested ${qty}, only ${don.quantity_available} available.`, { conflict: true, current_item: don });
    }

    const now = nowIso();
    const claim = { claim_id: `CLM-${shortId()}`, shelter_id: shelterId, shelter_name: shl.name, quantity: qty, volunteer, claimed_at: now };
    don.quantity_available -= qty;
    don.status = don.quantity_available === 0 ? "claimed" : "partial";
    don.version += 1;
    don.updated_at = now;
    don.claims = [...(don.claims || []), claim].slice(-25);

    shl.fulfilled[don.item_type] = Number(shl.fulfilled[don.item_type] || 0) + qty;
    shl.version += 1;
    shl.updated_at = now;
    saveState(db);
    return { claim, donation: don, shelter: shl };
  }

  function computePlan(itemFilter) {
    const remaining = Object.fromEntries(db.donations.map((d) => [d.donation_id, Math.max(0, Number(d.quantity_available || 0))]));
    const donMap = Object.fromEntries(db.donations.map((d) => [d.donation_id, d]));
    const items = ITEM_TYPES.includes(itemFilter) ? [itemFilter] : ITEM_TYPES;

    const deficits = [];
    let totalGap = 0;
    for (const s of db.shelters) {
      if (s.active === false) continue;
      const coldF = clamp((TEMP_COMFORT_THRESHOLD_C - Number(s.feels_like_c ?? s.current_temp_c ?? 10)) / 14);
      const urgF = clamp(0.7 * (URGENCY_WEIGHTS[s.urgency] ?? 0.42) + 0.3 * clamp(Number(s.vulnerability_score ?? 0.5)));
      for (const it of items) {
        const need = Math.max(0, Number(s.needs?.[it] || 0));
        const done = Math.max(0, Number(s.fulfilled?.[it] || 0));
        const gap = Math.max(0, need - done);
        if (gap <= 0) continue;
        const defF = need > 0 ? clamp(gap / need) : 0;
        deficits.push({ rank: 0.45 * coldF + 0.30 * urgF + 0.25 * defF, shelter: s, item: it, gap, coldF, urgF, defF });
        totalGap += gap;
      }
    }
    deficits.sort((a, b) => b.rank - a.rank || a.shelter.feels_like_c - b.shelter.feels_like_c || a.shelter.shelter_id.localeCompare(b.shelter.shelter_id));

    const allocations = [];
    let allocated = 0;
    for (const df of deficits) {
      let left = df.gap;
      const cands = [];
      for (const [dId, avail] of Object.entries(remaining)) {
        if (avail <= 0) continue;
        const d = donMap[dId];
        if (d.item_type !== df.item) continue;
        const dist = haversineKm(d.lat, d.lng, df.shelter.lat, df.shelter.lng);
        const proxF = clamp(1 / (1 + dist / 20));
        const score = Math.round(1000 * (0.35 * df.coldF + 0.25 * df.urgF + 0.25 * df.defF + 0.15 * proxF)) / 10;
        cands.push({ score, waste: Math.abs(avail - left), dId, d, dist, proxF });
      }
      cands.sort((a, b) => b.score - a.score || a.waste - b.waste || a.dId.localeCompare(b.dId));
      for (const c of cands) {
        if (left <= 0) break;
        const avail = remaining[c.dId];
        if (avail <= 0) continue;
        const qty = Math.min(avail, left);
        remaining[c.dId] -= qty;
        left -= qty;
        allocated += qty;
        allocations.push({
          shelter_id: df.shelter.shelter_id,
          shelter_name: df.shelter.name,
          shelter_pin: df.shelter.pin_code,
          shelter_city: df.shelter.city,
          shelter_feels_like_c: df.shelter.feels_like_c,
          shelter_urgency: df.shelter.urgency,
          shelter_version: df.shelter.version,
          donation_id: c.dId,
          donor_name: c.d.donor_name,
          collection_point: c.d.collection_point,
          donor_pin: c.d.pin_code,
          donation_version: c.d.version,
          item_type: df.item,
          quantity: qty,
          distance_km: c.dist,
          priority_score: c.score,
          score_breakdown: {
            cold_severity: Math.round(df.coldF * 1000) / 10,
            urgency_vulnerability: Math.round(df.urgF * 1000) / 10,
            deficit_ratio: Math.round(df.defF * 1000) / 10,
            proximity: Math.round(c.proxF * 1000) / 10,
          },
        });
      }
    }
    return {
      allocations,
      summary: {
        total_allocations: allocations.length,
        total_units_allocated: allocated,
        total_units_needed: totalGap,
        total_units_unmet: Math.max(0, totalGap - allocated),
        coverage_pct: totalGap > 0 ? Math.round((1000 * allocated) / totalGap) / 10 : 100.0,
      },
    };
  }

  async function fetchWeather(pin, dropC) {
    const geo = resolvePin(pin);
    let tempC = geo.base_temp_c;
    let windKmh = 9.0;
    let source = "fallback";
    try {
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), 3500);
      const r = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${geo.lat}&longitude=${geo.lng}&current=temperature_2m,wind_speed_10m`, { signal: ctrl.signal });
      clearTimeout(t);
      if (r.ok) {
        const j = await r.json();
        if (j?.current && typeof j.current.temperature_2m === "number") {
          tempC = j.current.temperature_2m;
          windKmh = Number(j.current.wind_speed_10m ?? 6.0);
          source = "open-meteo";
        }
      }
    } catch (_) {
      source = "fallback";
    }
    if (dropC > 0) {
      tempC = Math.round((tempC - dropC) * 10) / 10;
      windKmh = Math.max(windKmh, 14.0);
      source = source === "open-meteo" ? "open-meteo+simulated" : "simulated";
    }
    const fl = feelsLikeC(tempC, windKmh);
    return { temp_c: Math.round(tempC * 10) / 10, feels_like_c: fl, source, is_cold_wave: fl <= COLD_WAVE_THRESHOLD_C };
  }

  async function handle(path, options = {}) {
    const method = String(options.method || "GET").toUpperCase();
    const body = options.body ? (typeof options.body === "string" ? JSON.parse(options.body) : options.body) : {};

    if (method === "GET" && path === "/dashboard") return buildDashboard();
    if (method === "POST" && path === "/demo/seed") return seedDemo();

    if (method === "POST" && path === "/shelters") {
      const name = String(body.name || "").trim();
      if (name.length < 3) throw httpErr(400, "Shelter name must be at least 3 characters.");
      const geo = resolvePin(body.pin_code);
      const needs = { blankets: 0, jackets: 0, heaters: 0, mats: 0 };
      for (const it of ITEM_TYPES) {
        const v = Number(body.needs?.[it] || 0);
        if (v < 0) throw httpErr(400, `Need for ${it} cannot be negative.`);
        needs[it] = Math.floor(v);
      }
      if (Object.values(needs).reduce((a, b) => a + b, 0) === 0) throw httpErr(400, "Enter at least one item need > 0.");
      const item = {
        shelter_id: `SHL-${geo.pin_code}-${shortId().slice(0, 4)}`,
        name, pin_code: geo.pin_code, city: geo.city, lat: geo.lat, lng: geo.lng, capacity: 60,
        current_temp_c: geo.base_temp_c, feels_like_c: Math.round((geo.base_temp_c - 1.5) * 10) / 10,
        urgency: body.urgency || "high", vulnerability_score: 0.7,
        needs, fulfilled: { blankets: 0, jackets: 0, heaters: 0, mats: 0 },
        version: 1, active: true, weather_source: "manual", updated_at: nowIso(),
      };
      db.shelters.push(item);
      saveState(db);
      return { shelter: item };
    }

    if (method === "PATCH" && path.startsWith("/shelters/")) {
      const sid = decodeURIComponent(path.slice("/shelters/".length));
      const shl = db.shelters.find((s) => s.shelter_id === sid);
      if (!shl) throw httpErr(404, `Shelter '${sid}' not found.`);
      if (body.needs) {
        for (const it of ITEM_TYPES) {
          if (it in body.needs) shl.needs[it] = Math.max(0, Math.floor(Number(body.needs[it])));
        }
      }
      shl.version += 1;
      shl.updated_at = nowIso();
      saveState(db);
      return { shelter: shl };
    }

    if (method === "POST" && path === "/donations") {
      const donor = String(body.donor_name || "").trim();
      if (donor.length < 2) throw httpErr(400, "Donor name must be at least 2 characters.");
      const geo = resolvePin(body.pin_code);
      const qty = Math.floor(Number(body.quantity_total || body.quantity || 0));
      if (qty <= 0 || qty > 50000) throw httpErr(400, "Quantity must be between 1 and 50,000.");
      const item = {
        donation_id: `DON-${geo.pin_code}-${shortId().slice(0, 4)}`,
        donor_name: donor, collection_point: String(body.collection_point || "Community Dropoff").trim(),
        pin_code: geo.pin_code, city: geo.city, lat: geo.lat, lng: geo.lng,
        item_type: body.item_type, quantity_total: qty, quantity_available: qty,
        status: "available", version: 1, claims: [], created_at: nowIso(), updated_at: nowIso(),
      };
      db.donations.push(item);
      saveState(db);
      return { donation: item };
    }

    if (method === "POST" && path === "/weather/check") {
      const drop = Number(body.simulated_drop_c || 0);
      const cache = {};
      let alertsTriggered = 0;
      for (const s of db.shelters) {
        if (!cache[s.pin_code]) cache[s.pin_code] = await fetchWeather(s.pin_code, drop);
        const w = cache[s.pin_code];
        s.current_temp_c = w.temp_c;
        s.feels_like_c = w.feels_like_c;
        s.weather_source = w.source;
        if (w.feels_like_c <= 2.5) s.urgency = "critical";
        else if (w.feels_like_c <= COLD_WAVE_THRESHOLD_C && s.urgency === "medium") s.urgency = "high";
        s.version += 1;
        s.updated_at = nowIso();
        if (w.is_cold_wave) {
          alertsTriggered += 1;
          const label = w.feels_like_c <= 2.5 ? "Severe Cold Wave" : "Cold Wave Alert";
          db.alerts.push({
            alert_id: `ALT-${shortId()}-${s.pin_code}`,
            alert_type: "cold_wave",
            severity: w.feels_like_c <= 2.5 ? "critical" : "warning",
            pin_code: s.pin_code,
            shelter_id: s.shelter_id,
            temp_c: w.temp_c,
            feels_like_c: w.feels_like_c,
            message: `${label}: ${s.name} (${s.pin_code}) dropped to feels-like ${w.feels_like_c}°C (actual ${w.temp_c}°C, ${w.source}).`,
            sns_message_id: "pages-sns-simulated",
            created_at: nowIso(),
          });
        }
      }
      saveState(db);
      return { checked_count: db.shelters.length, alerts_triggered: alertsTriggered };
    }

    if (method === "POST" && path === "/allocate") {
      const plan = computePlan(body.item_type || null);
      if (!body.commit) return { committed: false, ...plan };

      const committed = [];
      const conflicts = [];
      const batchVers = {};
      for (const leg of plan.allocations) {
        const exp = batchVers[leg.donation_id] ?? leg.donation_version;
        try {
          const res = atomicClaim(leg.donation_id, leg.shelter_id, leg.quantity, body.volunteer || "Dispatch Console", exp);
          batchVers[leg.donation_id] = res.donation.version;
          committed.push({ ...leg, claim_id: res.claim.claim_id });
        } catch (err) {
          conflicts.push({ donation_id: leg.donation_id, shelter_id: leg.shelter_id, reason: err.message });
        }
      }
      if (committed.length) {
        const moved = committed.reduce((a, c) => a + c.quantity, 0);
        db.alerts.push({
          alert_id: `ALT-DSP-${shortId()}`,
          alert_type: "dispatch",
          severity: "info",
          pin_code: committed[0].shelter_pin,
          shelter_id: committed[0].shelter_id,
          temp_c: committed[0].shelter_feels_like_c,
          feels_like_c: committed[0].shelter_feels_like_c,
          message: `Dispatched ${moved} relief units across ${committed.length} route leg(s). ${conflicts.length} conflict(s) blocked.`,
          sns_message_id: "pages-sns-simulated",
          created_at: nowIso(),
        });
        saveState(db);
      }
      return { committed: true, committed_legs: committed, conflicts, ...plan };
    }

    if (method === "POST" && path === "/claims") {
      return atomicClaim(body.donation_id, body.shelter_id, body.quantity, body.volunteer || "Volunteer", body.expected_version);
    }

    if (method === "POST" && path === "/claims/simulate-race") {
      const don = db.donations.find((d) => Number(d.quantity_available) >= 1);
      const shl = db.shelters[0];
      if (!don || !shl) throw httpErr(400, "Load demo data first so there is an active donation bundle and shelter.");
      const staleVer = Number(don.version);
      const qty = Math.max(1, Math.min(Number(body.quantity || 5), Number(don.quantity_available)));
      const outcomes = [];
      for (const vol of ["Volunteer A (Mobile)", "Volunteer B (Web)"]) {
        try {
          const res = atomicClaim(don.donation_id, shl.shelter_id, qty, vol, staleVer);
          outcomes.push({ volunteer: vol, status: "SUCCEEDED", http_status: 200, claim_id: res.claim.claim_id, remaining_after: res.donation.quantity_available, new_version: res.donation.version });
        } catch (err) {
          outcomes.push({ volunteer: vol, status: "BLOCKED_BY_LOCK", http_status: 409, reason: err.message });
        }
      }
      const winners = outcomes.filter((o) => o.status === "SUCCEEDED").length;
      const blocked = outcomes.filter((o) => o.status === "BLOCKED_BY_LOCK").length;
      db.alerts.push({
        alert_id: `ALT-RACE-${shortId()}`,
        alert_type: "race_blocked",
        severity: "warning",
        pin_code: don.pin_code,
        shelter_id: shl.shelter_id,
        temp_c: 0,
        feels_like_c: 0,
        message: `Race-guard test on ${don.donation_id} (v${staleVer}): ${winners} succeeded, ${blocked} blocked with 409 Conflict.`,
        sns_message_id: "pages-race-guard",
        created_at: nowIso(),
      });
      saveState(db);
      return { donation_id: don.donation_id, quantity_requested_each: qty, expected_version: staleVer, winners, blocked, outcomes };
    }

    throw httpErr(404, `Route not found: ${method} ${path}`);
  }

  window.WarmthGridDemoEngine = { handle };
})();
