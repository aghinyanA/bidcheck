"""Build a company profile from a plain-language description.

The onboarding flow: a user pastes what their company does and lists
their products; BidCheck drafts the profile JSON (products with
keywords, CPV divisions, countries, exclusions) that scoring and TED
search then run against. The user reviews and edits; nothing here is
treated as ground truth.

Offline mode is deterministic: a keyword dictionary maps product
phrases to segment packs and CPV divisions. Exclusions are only taken
from explicit statements ("we do not sell X", "exclusions: X") and are
never invented. Countries default to the EU/EEA list with a note when
the user does not name markets. With ``--grok`` and an XAI_API_KEY, the
Grok API may suggest extra keywords/CPV codes, merged into (never
replacing) the offline result.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .profile import CompanyProfile, Product

# EU + EEA + UK/CH: the TED coverage area. Alpha-2, as profiles store.
EU_COUNTRIES = [
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE",
    "GR", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT",
    "RO", "SK", "SI", "ES", "SE", "NO", "IS", "LI", "GB", "CH",
]

COUNTRY_NAMES = {
    "austria": "AT", "belgium": "BE", "bulgaria": "BG", "croatia": "HR",
    "cyprus": "CY", "czechia": "CZ", "czech republic": "CZ",
    "denmark": "DK", "estonia": "EE", "finland": "FI", "france": "FR",
    "germany": "DE", "greece": "GR", "hungary": "HU", "ireland": "IE",
    "italy": "IT", "latvia": "LV", "lithuania": "LT", "luxembourg": "LU",
    "malta": "MT", "netherlands": "NL", "poland": "PL", "portugal": "PT",
    "romania": "RO", "slovakia": "SK", "slovenia": "SI", "spain": "ES",
    "sweden": "SE", "norway": "NO", "iceland": "IS", "liechtenstein": "LI",
    "united kingdom": "GB", "uk": "GB", "britain": "GB",
    "switzerland": "CH",
}

# Segment dictionary: trigger phrases -> (segment pack, CPV divisions,
# extra buyer-language keywords). CPV codes are division/group level on
# purpose; the summary tells the user to replace them with exact codes.
SEGMENTS: dict[str, dict] = {
    "eo-ir-supplier": {
        "triggers": [
            "eo/ir", "electro-optical", "electro optical", "infrared camera",
            "thermal camera", "thermal imaging", "optronics", "gimbal",
            "searchlight", "surveillance camera", "observation system",
            "border surveillance", "coastal surveillance",
        ],
        "cpv": ["38600000", "35120000", "32323500", "35700000"],
        "keywords": [
            "thermal imaging", "infrared camera", "electro-optical",
            "surveillance system", "observation system", "searchlight",
        ],
    },
    "c-uas-supplier": {
        "triggers": [
            "counter-drone", "counter drone", "c-uas", "cuas", "anti-drone",
            "drone detection", "drone mitigation", "uas detection",
        ],
        "cpv": ["35600000", "35700000", "35120000", "32323500"],
        "keywords": [
            "counter-drone", "drone detection", "unmanned aircraft",
            "airspace surveillance",
        ],
    },
    "naval-systems": {
        "triggers": [
            "naval", "vessel", "ship", "maritime", "harbour", "harbor",
            "port security", "coast guard", "boat",
        ],
        "cpv": ["34500000", "35500000", "50240000", "63720000"],
        "keywords": [
            "vessel", "maritime surveillance", "harbour", "naval",
            "ship maintenance",
        ],
    },
    "cyber-security": {
        "triggers": [
            "cyber", "soc", "security operations", "endpoint security",
            "network security", "penetration testing", "siem",
            "information security",
        ],
        "cpv": ["72200000", "72300000", "72400000", "48760000"],
        "keywords": [
            "cyber security", "security operations", "network security",
            "information security",
        ],
    },
    "facilities-services": {
        "triggers": [
            "facilities", "cleaning", "building maintenance",
            "property management", "grounds maintenance", "catering",
            "security guarding", "guarding",
        ],
        "cpv": ["90910000", "79993000", "50700000", "77310000"],
        "keywords": [
            "facilities management", "cleaning services",
            "building maintenance",
        ],
    },
    "construction-infrastructure": {
        "triggers": [
            "construction", "bridge", "road construction", "roadworks",
            "civil engineering", "infrastructure construction", "building works",
            "renovation", "refurbishment",
        ],
        "cpv": ["45000000", "45200000", "45230000", "71500000"],
        "keywords": [
            "construction works", "road construction", "bridge construction",
            "civil engineering works", "building construction",
        ],
    },
    "healthcare-medtech": {
        "triggers": [
            "hospital", "medical device", "medtech", "medical equipment",
            "healthcare", "clinical", "diagnostic equipment", "patient monitoring",
        ],
        "cpv": ["33100000", "33600000", "85100000", "50420000"],
        "keywords": [
            "medical equipment", "medical device", "hospital equipment",
            "healthcare services", "medical supplies",
        ],
    },
    "energy-utilities": {
        "triggers": [
            "solar", "wind turbine", "wind power", "renewable energy",
            "power grid", "grid", "substation", "electricity distribution",
            "energy efficiency", "photovoltaic",
        ],
        "cpv": ["09300000", "31100000", "31200000", "45251100"],
        "keywords": [
            "renewable energy", "solar power", "wind power",
            "electricity distribution", "energy services",
        ],
    },
    "it-software-public-sector": {
        "triggers": [
            "software", "saas", "cloud", "it services", "digital services",
            "case management system", "data platform", "systems integration",
        ],
        "cpv": ["48000000", "72000000", "72200000", "72300000"],
        "keywords": [
            "software platform", "cloud software", "it services",
            "information system", "data services",
        ],
    },
    "transport-logistics": {
        "triggers": [
            "bus", "buses", "rail", "train", "tram", "public transport",
            "logistics", "fleet management", "rolling stock",
        ],
        "cpv": ["34000000", "34100000", "34600000", "60100000"],
        "keywords": [
            "public transport", "bus services", "rail transport services",
            "logistics services", "vehicle supply",
        ],
    },
    "environmental-services": {
        "triggers": [
            "waste", "recycling", "wastewater", "sewage", "water supply",
            "water distribution", "environmental services", "remediation",
        ],
        "cpv": ["90000000", "90500000", "90400000", "65100000"],
        "keywords": [
            "waste management", "recycling services", "wastewater treatment",
            "water distribution", "environmental services",
        ],
    },
    "sensors-radar": {
        "triggers": [
            "radar", "sensor", "lidar", "sonar", "detection system",
            "perimeter sensor",
        ],
        "cpv": ["35125100", "35700000", "32323500"],
        "keywords": ["sensor system", "radar", "detection system"],
    },
    "communications": {
        "triggers": [
            "radio", "communications system", "satcom", "tactical network",
            "mesh network",
        ],
        "cpv": ["32570000", "32200000", "35700000"],
        "keywords": ["communications equipment", "radio system"],
    },
    "software-it": {
        "triggers": [
            "platform", "data analytics",
            "command and control", "c2 system",
        ],
        "cpv": ["48000000", "72200000", "72300000"],
        "keywords": ["software", "information system", "data services"],
    },
    "training-support": {
        "triggers": [
            "training", "simulation", "simulator", "maintenance support",
            "through-life", "logistics support",
        ],
        "cpv": ["80500000", "50600000", "50000000"],
        "keywords": ["training services", "maintenance services", "support services"],
    },
}

_EXCLUSION_PATTERNS = (
    re.compile(r"exclusions?\s*[:\-]\s*([^\n.;]+)", re.I),
    re.compile(
        r"we (?:do not|don't|never|will not|won't)\s+"
        r"(?:sell|supply|bid on|bid for|offer|provide|do|take on)\s+([^\n.;]+)",
        re.I,
    ),
    re.compile(r"not interested in\s+([^\n.;]+)", re.I),
    re.compile(r"exclude[sd]?\s*[:\-]?\s+([^\n.;]+)", re.I),
)

_STOP = {
    "the", "and", "for", "with", "our", "we", "are", "that", "this",
    "from", "into", "their", "they", "have", "has", "been", "will",
    "customers", "customer", "company", "solutions", "services",
    "systems", "system", "products", "product",
}


class ProfileBuildError(RuntimeError):
    pass


@dataclass
class ProfileBuild:
    profile: CompanyProfile
    inferred: list[str] = field(default_factory=list)
    check: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        p = self.profile
        return {
            "_about": (
                "Draft profile built by `bidcheck profile build` from a "
                "company description. Review every field before use: "
                "keywords, CPV codes, countries and exclusions are "
                "inferred starting points, not ground truth."
            ),
            "company": p.company,
            "products": [
                {"name": prod.name, "keywords": prod.keywords}
                for prod in p.products
            ],
            "cpv_codes": p.cpv_codes,
            "countries": p.countries,
            "exclusions": p.exclusions,
        }

    def summary(self) -> str:
        p = self.profile
        lines = [f"Profile draft for {p.company}", ""]
        lines.append("Products:")
        for prod in p.products:
            lines.append(f"- {prod.name}: {', '.join(prod.keywords) or '(no keywords yet)'}")
        lines.append(f"CPV divisions: {', '.join(p.cpv_codes) or 'none inferred'}")
        lines.append(f"Countries: {', '.join(p.countries)}")
        lines.append(
            f"Exclusions: {', '.join(p.exclusions) if p.exclusions else 'none stated (none invented)'}"
        )
        if self.inferred:
            lines += ["", "Inferred:"] + [f"- {item}" for item in self.inferred]
        if self.check:
            lines += ["", "Check before use:"] + [f"- {item}" for item in self.check]
        lines += [
            "",
            "Next: bidcheck search --profile profile.json --early-signals",
        ]
        return "\n".join(lines) + "\n"


def _split_list(value: str | None) -> list[str]:
    if not value:
        return []
    parts = re.split(r"[,;\n]", value)
    return [p.strip(" .-") for p in parts if p.strip(" .-")]


def _keywords_for(name: str, description: str) -> tuple[list[str], list[str]]:
    """Keywords + matched segments for one product name."""
    keywords: list[str] = []
    segments: list[str] = []

    def add(term: str) -> None:
        term = term.strip().lower()
        if term and term not in keywords and len(term) >= 3:
            keywords.append(term)

    add(name)
    for segment, spec in SEGMENTS.items():
        # Segment keywords attach to a product only when the product
        # name itself belongs to the segment; description-wide segment
        # matches still contribute CPV codes (handled by the caller).
        if any(t in name.lower() for t in spec["triggers"]):
            segments.append(segment)
            for keyword in spec["keywords"]:
                add(keyword)
    # Content words from the product name as fallback keywords.
    for word in re.findall(r"[a-z][a-z\-]{2,}", name.lower()):
        if word not in _STOP:
            add(word)
    return keywords[:10], segments


def _extract_exclusions(description: str) -> list[str]:
    exclusions: list[str] = []
    for pattern in _EXCLUSION_PATTERNS:
        for match in pattern.finditer(description):
            for item in re.split(r"\s+(?:or|and)\s+", match.group(1)):
                for item in _split_list(item):
                    item = re.sub(r"^(any|all)\s+", "", item.lower()).strip()
                    if item and item not in exclusions and len(item) <= 60:
                        exclusions.append(item)
    return exclusions


def _extract_countries(description: str) -> list[str]:
    lowered = description.lower()
    found = [
        code for name, code in COUNTRY_NAMES.items()
        if re.search(rf"\b{re.escape(name)}\b", lowered)
    ]
    return sorted(set(found))


def _company_name(description: str, given: str | None) -> str:
    if given:
        return given.strip()
    match = re.match(
        r"\s*([A-Z][\w&.\-]*(?:\s+[A-Z][\w&.\-]*){0,3})\s+"
        r"(?:is|are|builds|makes|supplies|provides|develops)\b",
        description,
    )
    if match:
        return match.group(1).strip()
    return "Your company (rename me)"


def build_profile(
    description: str,
    products: str | list[str] | None = None,
    countries: str | list[str] | None = None,
    company: str | None = None,
) -> ProfileBuild:
    """Draft a profile from a description. Deterministic, offline."""
    description = (description or "").strip()
    product_names = (
        _split_list(products) if isinstance(products, str)
        else [str(p).strip() for p in (products or []) if str(p).strip()]
    )
    if not description and not product_names:
        raise ProfileBuildError(
            "Give a company description and/or a product list; "
            "there is nothing to build a profile from."
        )

    inferred: list[str] = []
    check: list[str] = []

    if not product_names:
        # Fall back to segment triggers found in the description.
        lowered = description.lower()
        for segment, spec in SEGMENTS.items():
            hits = [t for t in spec["triggers"] if t in lowered]
            if hits:
                product_names.append(hits[0].title())
        if product_names:
            inferred.append(
                "No product list given; products drafted from phrases "
                f"in the description: {', '.join(product_names)}."
            )
        else:
            raise ProfileBuildError(
                "No products recognised in the description. Pass "
                "--products \"Product A, Product B\" so BidCheck knows "
                "what you sell."
            )

    profile_products: list[Product] = []
    cpv: list[str] = []
    matched_segments: list[str] = []
    for name in product_names:
        keywords, segments = _keywords_for(name, description)
        profile_products.append(Product(name=name, keywords=keywords))
        for segment in segments:
            if segment not in matched_segments:
                matched_segments.append(segment)
            for code in SEGMENTS[segment]["cpv"]:
                if code not in cpv:
                    cpv.append(code)
    lowered_desc = description.lower()
    for segment, spec in SEGMENTS.items():
        if segment not in matched_segments and any(
            t in lowered_desc for t in spec["triggers"]
        ):
            matched_segments.append(segment)
            for code in spec["cpv"]:
                if code not in cpv:
                    cpv.append(code)
    if len(cpv) > 8:
        cpv = cpv[:8]
        check.append(
            "CPV list was capped at 8 divisions; trim it to the "
            "segments you really bid in, or search gets noisy."
        )
    if matched_segments:
        inferred.append(
            "Matched segment pack(s): " + ", ".join(matched_segments)
            + " (see profiles/ for the full templates)."
        )
        inferred.append(
            "CPV codes are segment divisions, not the exact codes you "
            "bid under."
        )
        check.append("Replace CPV divisions with the exact codes from notices you actually bid on.")
    else:
        check.append(
            "No segment matched, so no CPV codes were inferred. Add "
            "CPV codes by hand or search will rely on keywords only."
        )
    check.append("Edit product keywords to the phrases buyers use in notices (5-10 per product).")

    exclusions = _extract_exclusions(description)
    if exclusions:
        inferred.append(
            "Exclusions taken only from explicit statements in the "
            f"description: {', '.join(exclusions)}."
        )
    else:
        check.append(
            "No exclusions were stated, so none were invented. Add "
            "the work you never take; a match caps the score at 25."
        )

    if isinstance(countries, str):
        country_list = [c.upper() for c in _split_list(countries)]
    else:
        country_list = [str(c).upper() for c in (countries or [])]
    country_list = [COUNTRY_NAMES.get(c.lower(), c) for c in country_list]
    if not country_list:
        country_list = _extract_countries(description)
        if country_list:
            inferred.append(
                "Countries taken from the description: "
                + ", ".join(country_list) + "."
            )
    if not country_list:
        country_list = list(EU_COUNTRIES)
        inferred.append(
            "No markets named; countries default to the full EU/EEA "
            "TED area."
        )
        check.append("Trim countries to the markets you will actually bid in.")

    profile = CompanyProfile(
        company=_company_name(description, company),
        products=profile_products,
        cpv_codes=cpv,
        countries=country_list,
        exclusions=exclusions,
    )
    return ProfileBuild(profile=profile, inferred=inferred, check=check)


# ---------------------------------------------------------- Grok enrich --

_GROK_PROMPT = """You help a supplier set up tender matching. Given a company
description and product list, return ONLY a JSON object:
{"keywords": {"<product name>": ["buyer phrase", ...]},
 "cpv_codes": ["8-digit CPV code", ...]}
Rules: keywords are phrases buyers use in EU tender notices, max 8 per
product; CPV codes are real 8-digit codes at group level or finer;
never invent exclusions or countries."""


def enrich_with_grok(
    build: ProfileBuild,
    description: str,
    api_key: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    timeout: float = 60.0,
    opener=None,
) -> ProfileBuild:
    """Merge Grok-suggested keywords/CPV into the offline draft."""
    api_key = api_key or os.environ.get("XAI_API_KEY")
    if not api_key:
        raise ProfileBuildError(
            "XAI_API_KEY is not set, so --grok enrichment cannot run. "
            "Export it, or build the profile offline (the default)."
        )
    model = model or os.environ.get("XAI_MODEL", "grok-4")
    base_url = (
        base_url or os.environ.get("XAI_BASE_URL", "https://api.x.ai/v1")
    ).rstrip("/")
    product_names = [p.name for p in build.profile.products]
    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": _GROK_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Company description:\n{description}\n\n"
                    f"Products: {', '.join(product_names)}"
                ),
            },
        ],
    }
    request = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    open_url = opener or urllib.request.urlopen
    try:
        with open_url(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise ProfileBuildError(
            f"xAI API returned HTTP {exc.code}: {detail}"
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProfileBuildError(f"Could not reach xAI API: {exc}") from exc
    try:
        data = json.loads(body["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise ProfileBuildError(
            "xAI API response did not contain the expected JSON object."
        ) from exc

    added_keywords = 0
    keywords_map = data.get("keywords") or {}
    if isinstance(keywords_map, dict):
        for product in build.profile.products:
            for keyword in keywords_map.get(product.name) or []:
                keyword = str(keyword).strip().lower()
                if keyword and keyword not in product.keywords:
                    product.keywords.append(keyword)
                    added_keywords += 1
    added_cpv = 0
    for code in data.get("cpv_codes") or []:
        code = re.sub(r"\D", "", str(code))[:8]
        if len(code) == 8 and code not in build.profile.cpv_codes:
            build.profile.cpv_codes.append(code)
            added_cpv += 1
    build.inferred.append(
        f"Grok enrichment merged {added_keywords} keyword(s) and "
        f"{added_cpv} CPV code(s); offline results were kept."
    )
    return build
