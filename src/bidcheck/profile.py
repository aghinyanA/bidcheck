"""Company profile: what we sell, where, and what we never bid on.

A profile is a small JSON file the bid team owns. It turns BidCheck from
a generic checklist into a fit assessment against *your* products:

    {
      "company": "Example Coastal Systems (fictional)",
      "products": [
        {"name": "Harbour lighting maintenance",
         "keywords": ["harbour lighting", "lighting maintenance"]}
      ],
      "cpv_codes": ["50232100"],
      "countries": ["NO", "SE"],
      "exclusions": ["weapon", "ammunition"]
    }

Exclusions are hard lines: if an exclusion keyword appears in the tender,
the total score is capped (see scoring.py) no matter how good the fit is.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


class ProfileError(RuntimeError):
    pass


@dataclass
class Product:
    name: str
    keywords: list[str] = field(default_factory=list)


@dataclass
class CompanyProfile:
    company: str = "Unnamed company"
    products: list[Product] = field(default_factory=list)
    cpv_codes: list[str] = field(default_factory=list)
    countries: list[str] = field(default_factory=list)
    exclusions: list[str] = field(default_factory=list)
    # Per-keyword multipliers from agree/disagree feedback
    # (feedback.py); absent keyword = 1.0. Clamped 0.2-2.0 on load.
    keyword_weights: dict[str, float] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> "CompanyProfile":
        if not isinstance(data, dict):
            raise ProfileError("Profile JSON must be an object.")

        def strings(key: str) -> list[str]:
            value = data.get(key) or []
            if isinstance(value, str):
                value = [value]
            if not isinstance(value, list):
                raise ProfileError(f"Profile field {key!r} must be a list.")
            return [str(v).strip() for v in value if str(v).strip()]

        products: list[Product] = []
        raw_products = data.get("products") or []
        if not isinstance(raw_products, list):
            raise ProfileError("Profile field 'products' must be a list.")
        for entry in raw_products:
            if isinstance(entry, str):
                products.append(Product(name=entry))
            elif isinstance(entry, dict) and entry.get("name"):
                keywords = entry.get("keywords") or []
                if isinstance(keywords, str):
                    keywords = [keywords]
                products.append(
                    Product(
                        name=str(entry["name"]).strip(),
                        keywords=[str(k).strip() for k in keywords if str(k).strip()],
                    )
                )
            else:
                raise ProfileError("Each profile product needs at least a 'name'.")
        raw_weights = data.get("keyword_weights") or {}
        if not isinstance(raw_weights, dict):
            raise ProfileError("Profile field 'keyword_weights' must be an object.")
        keyword_weights: dict[str, float] = {}
        for keyword, weight in raw_weights.items():
            try:
                keyword_weights[str(keyword).strip().lower()] = max(
                    0.2, min(2.0, float(weight))
                )
            except (TypeError, ValueError):
                raise ProfileError(
                    f"keyword_weights[{keyword!r}] must be a number."
                ) from None
        return cls(
            company=str(data.get("company") or "Unnamed company").strip(),
            products=products,
            cpv_codes=[c.replace("-", "").strip() for c in strings("cpv_codes")],
            countries=[c.upper() for c in strings("countries")],
            exclusions=strings("exclusions"),
            keyword_weights=keyword_weights,
        )


def load_profile(path: str | Path) -> CompanyProfile:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ProfileError(f"Cannot read profile: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProfileError(f"Profile is not valid JSON: {exc}") from exc
    return CompanyProfile.from_dict(data)
