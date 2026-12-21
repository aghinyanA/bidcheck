"use strict";
/* BidCheck live demo: describe -> profile -> TED search -> ranked
 * matches + early signals + win guide. Vanilla JS, no dependencies.
 * The segment dictionary and scoring are simplified ports of the
 * Python tool (profile_builder.py / scoring.py); the CLI remains
 * the reference implementation. If the TED API cannot be reached
 * (CORS, network, timeout), embedded fictional results are shown,
 * clearly labelled DEMO DATA. Nothing is invented silently. */

const TED_URL = "https://api.ted.europa.eu/v3/notices/search";
const FIELDS = ["publication-number", "notice-title", "buyer-name",
  "buyer-country", "classification-cpv", "notice-type",
  "publication-date", "deadline-receipt-tender-date-lot", "description-lot"];

const SEGMENTS = {
  "eo-ir-supplier": {
    triggers: ["eo/ir", "electro-optical", "electro optical", "infrared camera",
      "thermal camera", "thermal imaging", "optronics", "gimbal",
      "searchlight", "surveillance camera", "observation system",
      "border surveillance", "coastal surveillance"],
    cpv: ["38600000", "35120000", "32323500", "35700000"],
    keywords: ["thermal imaging", "infrared camera", "electro-optical",
      "surveillance system", "observation system", "searchlight"]
  },
  "c-uas-supplier": {
    triggers: ["counter-drone", "counter drone", "c-uas", "cuas",
      "anti-drone", "drone detection", "drone mitigation", "uas detection"],
    cpv: ["35600000", "35700000", "35120000", "32323500"],
    keywords: ["counter-drone", "drone detection", "unmanned aircraft",
      "airspace surveillance"]
  },
  "naval-systems": {
    triggers: ["naval", "vessel", "ship", "maritime", "harbour", "harbor",
      "port security", "coast guard", "boat"],
    cpv: ["34500000", "35500000", "50240000", "63720000"],
    keywords: ["vessel", "maritime surveillance", "harbour", "naval",
      "ship maintenance"]
  },
  "cyber-security": {
    triggers: ["cyber", "soc", "security operations", "endpoint security",
      "network security", "penetration testing", "siem",
      "information security"],
    cpv: ["72200000", "72300000", "72400000", "48760000"],
    keywords: ["cyber security", "security operations", "network security",
      "information security"]
  },
  "facilities-services": {
    triggers: ["facilities", "cleaning", "building maintenance",
      "property management", "grounds maintenance", "catering",
      "security guarding", "guarding"],
    cpv: ["90910000", "79993000", "50700000", "77310000"],
    keywords: ["facilities management", "cleaning services",
      "building maintenance"]
  },
  "construction-infrastructure": {
    triggers: ["construction", "bridge", "road construction", "roadworks",
      "civil engineering", "infrastructure construction", "building works",
      "renovation", "refurbishment"],
    cpv: ["45000000", "45200000", "45230000", "71500000"],
    keywords: ["construction works", "road construction", "bridge construction",
      "civil engineering works", "building construction"]
  },
  "healthcare-medtech": {
    triggers: ["hospital", "medical device", "medtech", "medical equipment",
      "healthcare", "clinical", "diagnostic equipment", "patient monitoring"],
    cpv: ["33100000", "33600000", "85100000", "50420000"],
    keywords: ["medical equipment", "medical device", "hospital equipment",
      "healthcare services", "medical supplies"]
  },
  "energy-utilities": {
    triggers: ["solar", "wind turbine", "wind power", "renewable energy",
      "power grid", "grid", "substation", "electricity distribution",
      "energy efficiency", "photovoltaic"],
    cpv: ["09300000", "31100000", "31200000", "45251100"],
    keywords: ["renewable energy", "solar power", "wind power",
      "electricity distribution", "energy services"]
  },
  "it-software-public-sector": {
    triggers: ["software", "saas", "cloud", "it services", "digital services",
      "case management system", "data platform", "systems integration"],
    cpv: ["48000000", "72000000", "72200000", "72300000"],
    keywords: ["software platform", "cloud software", "it services",
      "information system", "data services"]
  },
  "transport-logistics": {
    triggers: ["bus", "buses", "rail", "train", "tram", "public transport",
      "logistics", "fleet management", "rolling stock"],
    cpv: ["34000000", "34100000", "34600000", "60100000"],
    keywords: ["public transport", "bus services", "rail transport services",
      "logistics services", "vehicle supply"]
  },
  "environmental-services": {
    triggers: ["waste", "recycling", "wastewater", "sewage", "water supply",
      "water distribution", "environmental services", "remediation"],
    cpv: ["90000000", "90500000", "90400000", "65100000"],
    keywords: ["waste management", "recycling services", "wastewater treatment",
      "water distribution", "environmental services"]
  },
  "sensors-radar": {
    triggers: ["radar", "sensor", "lidar", "sonar", "detection system",
      "perimeter sensor"],
    cpv: ["35125100", "35700000", "32323500"],
    keywords: ["sensor system", "radar", "detection system"]
  },
  "communications": {
    triggers: ["radio", "communications system", "satcom",
      "tactical network", "mesh network"],
    cpv: ["32570000", "32200000", "35700000"],
    keywords: ["communications equipment", "radio system"]
  },
  "software-it": {
    triggers: ["platform", "data analytics",
      "command and control", "c2 system"],
    cpv: ["48000000", "72200000", "72300000"],
    keywords: ["software", "information system", "data services"]
  },
  "training-support": {
    triggers: ["training", "simulation", "simulator", "maintenance support",
      "through-life", "logistics support"],
    cpv: ["80500000", "50600000", "50000000"],
    keywords: ["training services", "maintenance services", "support services"]
  }
};

const COUNTRY_NAMES = {
  austria: "AT", belgium: "BE", bulgaria: "BG", croatia: "HR",
  cyprus: "CY", czechia: "CZ", "czech republic": "CZ", denmark: "DK",
  estonia: "EE", finland: "FI", france: "FR", germany: "DE",
  greece: "GR", hungary: "HU", ireland: "IE", italy: "IT",
  latvia: "LV", lithuania: "LT", luxembourg: "LU", malta: "MT",
  netherlands: "NL", poland: "PL", portugal: "PT", romania: "RO",
  slovakia: "SK", slovenia: "SI", spain: "ES", sweden: "SE",
  norway: "NO", iceland: "IS", liechtenstein: "LI",
  "united kingdom": "GB", uk: "GB", britain: "GB", switzerland: "CH"
};
const ALPHA3 = {
  AT: "AUT", BE: "BEL", BG: "BGR", HR: "HRV", CY: "CYP", CZ: "CZE",
  DK: "DNK", EE: "EST", FI: "FIN", FR: "FRA", DE: "DEU", GR: "GRC",
  HU: "HUN", IE: "IRL", IT: "ITA", LV: "LVA", LT: "LTU", LU: "LUX",
  MT: "MLT", NL: "NLD", PL: "POL", PT: "PRT", RO: "ROU", SK: "SVK",
  SI: "SVN", ES: "ESP", SE: "SWE", NO: "NOR", IS: "ISL", LI: "LIE",
  GB: "GBR", CH: "CHE"
};
const ALPHA2 = {};
Object.keys(ALPHA3).forEach((k) => { ALPHA2[ALPHA3[k]] = k; });
const EU_COUNTRIES = Object.keys(ALPHA3);

function splitList(value) {
  return (value || "").split(/[,;\n]/)
    .map((p) => p.trim().replace(/^[ .-]+|[ .-]+$/g, ""))
    .filter(Boolean);
}

function buildProfile(description, productsInput) {
  const desc = (description || "").trim();
  const lowered = desc.toLowerCase();
  const names = splitList(productsInput);
  const inferred = [];
  const check = [];
  const products = [];
  const cpv = [];
  const addCpv = (codes) => codes.forEach((c) => {
    if (!cpv.includes(c)) cpv.push(c);
  });

  names.forEach((name) => {
    const keywords = [];
    const add = (term) => {
      term = term.trim().toLowerCase();
      if (term && term.length >= 3 && !keywords.includes(term)) keywords.push(term);
    };
    add(name);
    Object.keys(SEGMENTS).forEach((segment) => {
      const spec = SEGMENTS[segment];
      if (spec.triggers.some((t) => name.toLowerCase().includes(t))) {
        spec.keywords.forEach(add);
        addCpv(spec.cpv);
        inferred.push("'" + name + "' matched segment " + segment);
      }
    });
    products.push({ name: name, keywords: keywords.slice(0, 10) });
  });
  // Description-wide segment matches contribute CPV only.
  Object.keys(SEGMENTS).forEach((segment) => {
    const spec = SEGMENTS[segment];
    if (spec.triggers.some((t) => lowered.includes(t))) addCpv(spec.cpv);
  });

  let countries = Object.keys(COUNTRY_NAMES)
    .filter((name) => new RegExp("\\b" + name + "\\b").test(lowered))
    .map((name) => COUNTRY_NAMES[name]);
  countries = [...new Set(countries)].sort();
  if (!countries.length) {
    countries = EU_COUNTRIES.slice();
    check.push("No markets named, so countries default to the full " +
      "EU/EEA TED area. Trim to where you actually bid.");
  } else {
    inferred.push("Countries from description: " + countries.join(", "));
  }

  const exclusions = [];
  const patterns = [
    /exclusions?\s*[:\-]\s*([^\n.;]+)/gi,
    /we (?:do not|don't|never|will not|won't)\s+(?:sell|supply|bid on|bid for|offer|provide|do|take on)\s+([^\n.;]+)/gi,
    /not interested in\s+([^\n.;]+)/gi
  ];
  patterns.forEach((pattern) => {
    let m;
    while ((m = pattern.exec(desc)) !== null) {
      m[1].split(/\s+(?:or|and)\s+/).forEach((part) => {
        splitList(part).forEach((item) => {
          item = item.toLowerCase().replace(/^(any|all)\s+/, "").trim();
          if (item && item.length <= 60 && !exclusions.includes(item)) {
            exclusions.push(item);
          }
        });
      });
    }
  });
  if (!exclusions.length) {
    check.push("No exclusions stated, so none were invented. Add the " +
      "tenders you never bid on before trusting DECLINEs.");
  }
  if (cpv.length > 8) {
    check.push("CPV list trimmed to 8 divisions for search; replace " +
      "with the exact codes you bid under.");
  }
  return {
    company: "Your company (from description)",
    products: products,
    cpv_codes: cpv.slice(0, 8),
    countries: countries,
    exclusions: exclusions,
    inferred: inferred,
    check: check
  };
}

function buildQuery(profile, days, earlySignals) {
  const since = new Date(Date.now() - Math.max(days, 1) * 86400000);
  const stamp = since.getUTCFullYear() +
    String(since.getUTCMonth() + 1).padStart(2, "0") +
    String(since.getUTCDate()).padStart(2, "0");
  const matchParts = [];
  const cpv = profile.cpv_codes.filter((c) => /^\d{8}$/.test(c));
  if (cpv.length) matchParts.push("classification-cpv IN (" + cpv.join(" ") + ")");
  const phrases = [];
  profile.products.forEach((p) => p.keywords.forEach((k) => {
    k = k.trim().toLowerCase();
    if (k.includes(" ") && !phrases.includes(k)) phrases.push(k);
  }));
  if (phrases.length) {
    matchParts.push("(" + phrases.slice(0, 6)
      .map((k) => 'notice-title~("' + k + '")').join(" OR ") + ")");
  }
  if (!matchParts.length) return null;
  const parts = ["(" + matchParts.join(" OR ") + ")"];
  const countries = profile.countries.map((c) => ALPHA3[c]).filter(Boolean);
  if (countries.length) {
    parts.push("buyer-country IN (" + countries.join(" ") + ")");
  }
  parts.push("notice-type IN (" + (earlySignals
    ? "pin-only"
    : "cn-standard cn-social pin-cfc-standard pin-cfc-social") + ")");
  parts.push("publication-date>=" + stamp);
  return parts.join(" AND ") + " SORT BY publication-date DESC";
}

function textOf(value) {
  if (value === null || value === undefined) return null;
  if (typeof value === "string" || typeof value === "number") {
    const t = String(value).trim();
    return t || null;
  }
  if (Array.isArray(value)) {
    for (const item of value) { const t = textOf(item); if (t) return t; }
    return null;
  }
  if (typeof value === "object") {
    for (const lang of ["eng", "en"]) {
      if (value[lang]) { const t = textOf(value[lang]); if (t) return t; }
    }
    for (const key of Object.keys(value)) {
      const t = textOf(value[key]); if (t) return t;
    }
  }
  return null;
}

function allText(value) {
  if (Array.isArray(value)) return value.map(allText).join(" ");
  if (value && typeof value === "object") {
    if (value.eng) return allText(value.eng);
    if (value.en) return allText(value.en);
    const keys = Object.keys(value);
    return keys.length ? allText(value[keys[0]]) : "";
  }
  return value === null || value === undefined ? "" : String(value);
}

function noticeToMatch(notice, profile, earlySignal) {
  const title = textOf(notice["notice-title"]) || "Untitled notice";
  const buyer = textOf(notice["buyer-name"]);
  const reference = textOf(notice["publication-number"]);
  const deadlineRaw = textOf(notice["deadline-receipt-tender-date-lot"]);
  const deadline = deadlineRaw ? deadlineRaw.slice(0, 10) : null;
  const country3 = (textOf(notice["buyer-country"]) || "").toUpperCase();
  const country = ALPHA2[country3] || country3 || null;
  let rawCpv = notice["classification-cpv"] || [];
  if (typeof rawCpv === "string") rawCpv = [rawCpv];
  const cpvCodes = [...new Set(rawCpv
    .map((c) => String(c).replace(/\D/g, "").slice(0, 8))
    .filter((c) => c.length === 8))];
  const body = [title, buyer || "", allText(notice["description-lot"])]
    .join("\n").toLowerCase();

  let bestProduct = null, bestHits = [];
  profile.products.forEach((p) => {
    const hits = p.keywords.filter((k) => body.includes(k.toLowerCase()));
    if (hits.length > bestHits.length) { bestProduct = p.name; bestHits = hits; }
  });
  const cpvExact = cpvCodes.filter((c) => profile.cpv_codes.includes(c));
  const cpvPrefix = cpvCodes.filter((c) => !cpvExact.includes(c) &&
    profile.cpv_codes.some((p) => p.slice(0, 4) === c.slice(0, 4)));

  // Simplified port of the six-dimension scorer: product 30,
  // market 15, timing 15, strategic 15, burden/competition neutral.
  const base = { 0: 5, 1: 45, 2: 65, 3: 80 }[bestHits.length] ?? 92;
  const productScore = Math.min(100,
    base + (cpvExact.length ? 8 : cpvPrefix.length ? 4 : 0));
  const marketScore = country && profile.countries.includes(country) ? 90
    : country ? 20 : 50;
  let daysToDeadline = null;
  if (deadline) {
    daysToDeadline = Math.round(
      (Date.parse(deadline + "T12:00:00Z") - Date.now()) / 86400000);
  }
  let timingScore = 40;
  if (daysToDeadline !== null) {
    timingScore = daysToDeadline < 0 ? 0
      : daysToDeadline >= 60 ? 90 : daysToDeadline >= 45 ? 80
      : daysToDeadline >= 30 ? 65 : daysToDeadline >= 21 ? 50
      : daysToDeadline >= 14 ? 35 : daysToDeadline >= 7 ? 20 : 10;
  }
  const strategic = /framework|extension|multi-year|long-term/.test(body)
    ? 72 : 48;
  let total = Math.round(
    (productScore * 30 + marketScore * 15 + 55 * 15 +
     timingScore * 15 + 55 * 10 + strategic * 15) / 100);
  const exclusionHits = profile.exclusions
    .filter((x) => body.includes(x.toLowerCase()));
  const caps = [];
  if (exclusionHits.length) { total = Math.min(total, 25); caps.push("exclusion cap 25"); }
  if (daysToDeadline !== null && daysToDeadline < 0) {
    total = Math.min(total, 25); caps.push("past-deadline cap 25");
  }
  if (!bestHits.length && !cpvExact.length && !cpvPrefix.length) {
    total = Math.min(total, 40); caps.push("no-product-fit cap 40");
  }
  if (daysToDeadline !== null && daysToDeadline >= 0 && daysToDeadline < 7) {
    total = Math.min(total, 64); caps.push("short-deadline cap 64");
  }
  const verdict = total >= 65 ? "QUALIFY" : total >= 45 ? "HOLD" : "DECLINE";
  const fitLevel = bestHits.length >= 3 || cpvExact.length ? "Fit"
    : bestHits.length || cpvPrefix.length ? "Partial" : "Adjacent";
  const route = /shipbuilder|shipyard|platform builder|prime contractor/.test(body)
    ? "through platform builder"
    : /system integrator|integrator|consortium|subcontractor|local partner/.test(body)
      ? "through integrator"
      : fitLevel === "Adjacent" ? "through integrator" : "direct";
  let reason;
  if (exclusionHits.length) {
    reason = "Exclusion keyword(s) matched (" + exclusionHits.join(", ") +
      "); score capped at 25.";
  } else if (daysToDeadline !== null && daysToDeadline < 0) {
    reason = "Submission deadline already passed; score capped at 25.";
  } else if (!bestHits.length && !cpvExact.length && !cpvPrefix.length) {
    reason = "No product keyword or CPV match against the profile; capped at 40.";
  } else if (verdict === "QUALIFY") {
    reason = fitLevel + " product fit via " + route + " route, with time to bid.";
  } else if (verdict === "HOLD") {
    reason = "Borderline fit: resolve the weakest point before committing bid resources.";
  } else {
    reason = "Below the qualify line for this profile.";
  }
  return {
    title: title, buyer: buyer, reference: reference, country: country,
    deadline: deadline, daysToDeadline: daysToDeadline,
    published: (textOf(notice["publication-date"]) || "").slice(0, 10) || null,
    cpvCodes: cpvCodes, product: bestProduct, fitLevel: fitLevel,
    matched: bestHits, route: route, total: total, verdict: verdict,
    reason: reason, caps: caps, earlySignal: !!earlySignal,
    url: reference && !String(reference).startsWith("SAMPLE")
      ? "https://ted.europa.eu/en/notice/" + reference : null
  };
}

async function fetchTed(query, limit) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 45000);
  try {
    const response = await fetch(TED_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "application/json" },
      body: JSON.stringify({ query: query, fields: FIELDS, limit: limit, page: 1 }),
      signal: controller.signal
    });
    if (!response.ok) throw new Error("TED returned HTTP " + response.status);
    const data = await response.json();
    return { total: data.totalNoticeCount ?? (data.notices || []).length,
             notices: data.notices || [] };
  } finally {
    clearTimeout(timer);
  }
}

/* Embedded fictional fallback, used only when TED is unreachable or
 * the user asks for sample data. Always labelled DEMO DATA. */
function sampleNotice(pub, title, buyer, country, cpv, deadline, desc, type) {
  return {
    "publication-number": pub,
    "notice-title": { eng: title },
    "buyer-name": { eng: [buyer] },
    "buyer-country": [country],
    "classification-cpv": cpv,
    "notice-type": type || "cn-standard",
    "publication-date": "2026-12-15+01:00",
    "deadline-receipt-tender-date-lot": deadline ? [deadline] : [],
    "description-lot": { eng: [desc] }
  };
}
const SAMPLE_TENDERS = [
  sampleNotice("SAMPLE-001", "Coastal surveillance system with thermal imaging",
    "Example Coast Guard (fictional)", "NOR", ["35120000", "38600000"],
    "2027-02-20Z",
    "Electro-optical surveillance system with infrared camera and " +
    "searchlight for coastal stations. Framework agreement, initial " +
    "term four years with extension options."),
  sampleNotice("SAMPLE-002", "Harbour lighting maintenance, ferry terminals",
    "Port of Northhaven Authority (fictional)", "NOR", ["50232100"],
    "2027-03-15Z",
    "Harbour lighting and lighting maintenance across ferry terminal " +
    "sites. Framework agreement with extensions."),
  sampleNotice("SAMPLE-003", "Thermal camera mounts for weapon stations",
    "Example Army Procurement (fictional)", "SWE", ["38600000"],
    "2027-01-25Z",
    "Thermal imaging camera integrated with weapon station and " +
    "ammunition handling."),
  sampleNotice("SAMPLE-004", "Office cleaning services, regional offices",
    "Example Municipality (fictional)", "FIN", ["90910000"], "2027-01-30Z",
    "Cleaning services for municipal office buildings."),
  sampleNotice("SAMPLE-005", "Observation system upgrade, border posts",
    "Example Border Guard (fictional)", "FIN", ["35120000"], "2027-02-28Z",
    "Observation system with electro-optical sensors and surveillance " +
    "system integration. Security clearance required for installation " +
    "personnel.")
];
const SAMPLE_EARLY = [
  sampleNotice("SAMPLE-PIN-001", "Planned: coastal surveillance renewal",
    "Example Coast Guard (fictional)", "DNK", ["35120000"], null,
    "Prior information: planned renewal of coastal surveillance system " +
    "with thermal imaging, market consultation expected.", "pin-only"),
  sampleNotice("SAMPLE-PIN-002", "Planned: harbour lighting framework",
    "Example Port Authority (fictional)", "SWE", ["50232100"], null,
    "Prior information: harbour lighting maintenance framework planned " +
    "for next year.", "pin-only")
];

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}

function matchHtml(m) {
  const deadline = m.deadline
    ? esc(m.deadline) + (m.daysToDeadline !== null
        ? " (" + m.daysToDeadline + " days)" : "")
    : "not in notice";
  return '<article class="match"><div class="match-head">' +
    '<span class="verdict ' + m.verdict + '">' + m.verdict + " " +
    m.total + "/100</span>" +
    '<span class="match-title">' + esc(m.title) + "</span></div>" +
    '<div class="match-meta">Buyer: ' + esc(m.buyer || "not in notice") +
    (m.country ? " (" + esc(m.country) + ")" : "") +
    " | Published: " + esc(m.published || "unknown") +
    " | Deadline: " + deadline + "</div>" +
    '<div class="match-meta">Product: ' +
    esc(m.product || "no keyword match (CPV only)") + " (" + m.fitLevel +
    "); route: " + esc(m.route) +
    (m.matched.length ? " | Matched: " + esc(m.matched.join(", ")) : "") +
    "</div>" +
    '<p class="match-reason">' + esc(m.reason) + "</p>" +
    (m.url ? '<a href="' + esc(m.url) + '" target="_blank" rel="noopener">TED notice</a>' : "") +
    "</article>";
}

function countrySummaryHtml(matches) {
  const counts = {};
  matches.forEach((m) => {
    if (m.country) counts[m.country] = (counts[m.country] || 0) + 1;
  });
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  if (!entries.length) return "";
  const max = entries[0][1];
  return "<h3>Matches by buyer country</h3><div class=\"country-grid\">" +
    entries.map(([code, count]) =>
      '<div class="country-row"><span class="country-code">' + esc(code) +
      '</span><span class="country-bar" style="width:' +
      Math.max(8, Math.round(count / max * 90)) + 'px"></span>' +
      '<span class="country-count">' + count + "</span></div>").join("") +
    "</div>";
}

function winGuideHtml(m) {
  if (!m) return "<p class=\"note\">No match to build a guide for yet.</p>";
  const timeline = [];
  if (m.deadline) {
    const d = new Date(m.deadline + "T12:00:00Z");
    const fmt = (date) => date.toISOString().slice(0, 10);
    const minus = (days) => fmt(new Date(d.getTime() - days * 86400000));
    timeline.push("Internal gate decision by " + minus(35) +
      " (or immediately if that date has passed).");
    timeline.push("Clarification questions submitted at least 2 days " +
      "before the clarification deadline in the tender documents.");
    timeline.push("Draft complete by " + minus(14) +
      "; red-team review by " + minus(7) + ".");
    timeline.push("Submit by " + minus(2) + " - a 48-hour buffer " +
      "before the " + m.deadline + " deadline, never on the day.");
  } else {
    timeline.push("Deadline not in the notice: confirm it in the " +
      "tender documents, then plan backwards from it.");
  }
  const section = (title, items) =>
    "<h4>" + title + "</h4><ul>" +
    items.map((i) => "<li>" + esc(i) + "</li>").join("") + "</ul>";
  return "<p><strong>" + esc(m.title) + "</strong> - " + m.verdict + " " +
    m.total + "/100. <strong>Best route to win: " + esc(m.route) +
    ".</strong> Product touched: " + esc(m.product || "CPV only") +
    " (" + m.fitLevel + ").</p>" +
    section("Positioning", [
      "Lead with the matched scope: " +
        (m.matched.length ? m.matched.join(", ") : "CPV fit only - " +
          "get the specification before positioning."),
      "Evaluation weights are not in this notice summary: get the " +
        "tender documents before assuming price or quality leads."
    ]) +
    section("Clarification questions to ask in time", [
      "Confirm specification, selection criteria, and any clearance " +
        "or export terms the notice cannot settle.",
      "Ask who the incumbent is and when the current contract ends, " +
        "through the official channel only."
    ]) +
    section("Backward timeline", timeline) +
    section("Walk away if", [
      "An exclusion keyword appears in the full documents.",
      "The route (" + m.route + ") turns out not to be real: no " +
        "partner, no access, no time to team.",
      "Eligibility evidence cannot be produced before the deadline."
    ]) +
    "<p class=\"note\">Sourced from the notice and your profile. " +
    "Missing items are labelled, not filled in. This guide does not " +
    "predict award, set a price, submit anything, or contact the buyer.</p>";
}

function renderProfile(profile) {
  const el = document.getElementById("profile-out");
  const body = document.getElementById("profile-body");
  const products = profile.products.map((p) =>
    "<li><strong>" + esc(p.name) + "</strong>: " +
    esc(p.keywords.join(", ") || "(no keywords yet)") + "</li>").join("");
  body.innerHTML =
    "<ul>" + products + "</ul>" +
    "<p>CPV divisions: <code>" +
    esc(profile.cpv_codes.join(", ") || "none inferred") + "</code><br>" +
    "Countries: <code>" + esc(profile.countries.join(", ")) + "</code><br>" +
    "Exclusions: <code>" +
    esc(profile.exclusions.join(", ") || "none stated (none invented)") +
    "</code></p>" +
    (profile.inferred.length
      ? "<p class=\"note\">Inferred: " + esc(profile.inferred.join("; ")) + "</p>" : "") +
    (profile.check.length
      ? "<p class=\"note\">Check before use: " + esc(profile.check.join(" ")) + "</p>" : "");
  el.hidden = false;
}

function renderResults(matches, early, live, total, earlyTotal) {
  const badge = document.getElementById("data-badge");
  badge.textContent = live ? "LIVE TED DATA" : "DEMO DATA - FICTIONAL";
  badge.className = "badge " + (live ? "live" : "demo");
  const qualify = matches.filter((m) => m.verdict === "QUALIFY");
  const hold = matches.filter((m) => m.verdict === "HOLD");
  const decline = matches.filter((m) => m.verdict === "DECLINE");
  document.getElementById("results-note").textContent =
    (live
      ? "TED reported " + total + " matching tender(s) and " +
        earlyTotal + " early signal(s); showing the ranked shortlist. "
      : "Fictional sample notices, scored by the same logic. ") +
    qualify.length + " QUALIFY, " + hold.length + " HOLD, " +
    decline.length + " DECLINE. Verdicts are a qualification aid, " +
    "not a prediction of award; verify scope and deadline on the " +
    "TED notice before acting.";
  document.getElementById("country-summary").innerHTML =
    countrySummaryHtml(matches.concat(early));
  document.getElementById("matches").innerHTML =
    matches.filter((m) => m.verdict !== "DECLINE").map(matchHtml).join("") ||
    "<p class=\"note\">No QUALIFY/HOLD matches. Check the why-not " +
    "register below and the early signals before widening the profile.</p>";
  document.getElementById("early").innerHTML =
    early.map(matchHtml).join("") ||
    "<p class=\"note\">No matching prior information notices in the window.</p>";
  document.getElementById("declines").innerHTML =
    decline.map(matchHtml).join("") ||
    "<p class=\"note\">No declines in the shown shortlist.</p>";
  document.getElementById("results").hidden = false;
  const top = matches.find((m) => m.verdict === "QUALIFY") || matches[0];
  document.getElementById("winguide-body").innerHTML = winGuideHtml(top);
  document.getElementById("winguide").hidden = false;
}

async function run(useSample) {
  const status = document.getElementById("status");
  const button = document.getElementById("run");
  const description = document.getElementById("description").value;
  const products = document.getElementById("products").value;
  const days = parseInt(document.getElementById("days").value, 10);
  const profile = buildProfile(description, products);
  renderProfile(profile);
  if (!profile.products.length) {
    status.textContent = "Add at least one product, then search.";
    return;
  }
  const rank = (notices, earlyFlag) => notices
    .map((n) => noticeToMatch(n, profile, earlyFlag))
    .sort((a, b) => b.total - a.total);
  if (useSample) {
    status.textContent = "Showing embedded fictional sample data (DEMO DATA).";
    renderResults(rank(SAMPLE_TENDERS, false), rank(SAMPLE_EARLY, true),
      false, SAMPLE_TENDERS.length, SAMPLE_EARLY.length);
    return;
  }
  const query = buildQuery(profile, days, false);
  const earlyQuery = buildQuery(profile, days, true);
  if (!query) {
    status.textContent = "Profile has no CPV codes and no multi-word " +
      "keywords to search TED by. Showing DEMO DATA instead.";
    renderResults(rank(SAMPLE_TENDERS, false), rank(SAMPLE_EARLY, true),
      false, SAMPLE_TENDERS.length, SAMPLE_EARLY.length);
    return;
  }
  button.disabled = true;
  status.textContent = "Searching live TED (it is slow, seconds per query)...";
  try {
    const [tenders, early] = await Promise.all([
      fetchTed(query, 80), fetchTed(earlyQuery, 80)
    ]);
    status.textContent = "Live TED search complete.";
    renderResults(rank(tenders.notices, false).slice(0, 20),
      rank(early.notices, true).slice(0, 20),
      true, tenders.total, early.total);
  } catch (error) {
    status.textContent = "Could not reach the TED API from your " +
      "browser (" + error.message + "). Showing embedded fictional " +
      "results, labelled DEMO DATA. The CLI runs the same search " +
      "server-side: bidcheck search --profile profile.json --early-signals";
    renderResults(rank(SAMPLE_TENDERS, false), rank(SAMPLE_EARLY, true),
      false, SAMPLE_TENDERS.length, SAMPLE_EARLY.length);
  } finally {
    button.disabled = false;
  }
}

document.getElementById("run").addEventListener("click", () => run(false));
document.getElementById("sample").addEventListener("click", () => run(true));

/* Exposed for tests / reuse in other pages. */
if (typeof window !== "undefined") {
  window.BidCheckDemo = { buildProfile, buildQuery, noticeToMatch,
    SAMPLE_TENDERS, SAMPLE_EARLY };
}

const PRESETS = {
  defence: {
    description: "We build EO/IR cameras and searchlights for coast guards in Sweden and Norway. We do not sell weapons or ammunition.",
    products: "EO/IR cameras, searchlights"
  },
  construction: {
    description: "We are a civil engineering contractor building roads and bridges for municipalities and road authorities in Sweden, Norway and Denmark. We do not do tunnelling.",
    products: "road construction, bridge construction"
  },
  healthcare: {
    description: "We supply medical devices and patient monitoring equipment to hospitals and regional health authorities in Germany, Netherlands and Sweden, with equipment servicing.",
    products: "medical devices, patient monitoring, hospital equipment"
  },
  energy: {
    description: "We deliver solar power systems and grid equipment to municipalities and utilities in Poland, Germany and France, plus energy efficiency services.",
    products: "solar panels, substations, energy efficiency"
  },
  it: {
    description: "We provide SaaS case management software and cloud migration services to municipalities and government agencies in Sweden, Finland and Ireland.",
    products: "SaaS case management system, cloud software, IT services"
  },
  transport: {
    description: "We operate electric bus services and fleet management for cities and regional transport authorities in Norway, Sweden and Netherlands.",
    products: "electric buses, public transport services, fleet management"
  }
};

document.querySelectorAll(".chip[data-preset]").forEach((chip) => {
  chip.addEventListener("click", () => {
    const preset = PRESETS[chip.dataset.preset];
    if (!preset) return;
    document.getElementById("description").value = preset.description;
    document.getElementById("products").value = preset.products;
    document.querySelectorAll(".chip[data-preset]").forEach((c) =>
      c.classList.toggle("active", c === chip));
    document.getElementById("status").textContent =
      "Segment loaded. Edit the description to your company, then search.";
  });
});
