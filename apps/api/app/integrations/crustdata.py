"""Crustdata Company, Firmographic Enrichment & Active Hiring Job Search Client."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.core.config import Settings, settings

logger = logging.getLogger("opportunity_os.integrations.crustdata")

_PLACEHOLDER_MARKERS = ("placeholder-", "your-", "<your", "changeme", "dummy")


class CrustdataError(RuntimeError):
    """Typed Crustdata API failure."""

    def __init__(
        self, message: str, *, status_code: int | None = None, retryable: bool = False
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


class NormalizedCompanyIntelligence(BaseModel):
    name: str
    domain: str | None = None
    industry: str | None = None
    headcount_range: str | None = None
    funding_stage: str | None = None
    description: str | None = None
    hiring_velocity_score: float | None = None
    is_verified: bool = True
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class CrustdataClient:
    """Async Crustdata client supporting search, identify, enrich, job search & caching."""

    def __init__(
        self,
        app_settings: Settings | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = app_settings or settings
        self._transport = transport
        self._cache: dict[str, tuple[float, Any]] = {}
        self.usage_stats: dict[str, int] = {"requests": 0, "cache_hits": 0, "errors": 0}

    @property
    def is_configured(self) -> bool:
        key = self._settings.CRUSTDATA_API_KEY.strip()
        if len(key) < 12:
            return False
        low = key.lower()
        return not any(marker in low for marker in _PLACEHOLDER_MARKERS)

    def _base_url(self) -> str:
        return self._settings.CRUSTDATA_API_BASE_URL.strip().rstrip("/")

    def _cache_key(self, endpoint: str, payload: dict[str, Any]) -> str:
        return hashlib.sha256(
            json.dumps({"endpoint": endpoint, "payload": payload}, sort_keys=True).encode("utf-8")
        ).hexdigest()

    async def _post(
        self,
        endpoint: str,
        payload: dict[str, Any],
        *,
        cache_ttl_seconds: int = 3600,
        max_retries: int = 2,
    ) -> Any:
        if not self.is_configured:
            raise CrustdataError(
                "CRUSTDATA_API_KEY is not configured.", status_code=503, retryable=False
            )

        key = self._cache_key(endpoint, payload) if cache_ttl_seconds > 0 else ""
        if key and key in self._cache:
            exp, cached_val = self._cache[key]
            if time.monotonic() < exp:
                self.usage_stats["cache_hits"] += 1
                return cached_val

        url = f"{self._base_url()}/{endpoint.lstrip('/')}"
        headers = {
            "Authorization": f"Bearer {self._settings.CRUSTDATA_API_KEY}",
            "Content-Type": "application/json",
            "x-api-version": self._settings.CRUSTDATA_API_VERSION,
        }

        last_exc: Exception | None = None
        async with httpx.AsyncClient(timeout=25.0, transport=self._transport) as client:
            for attempt in range(max_retries + 1):
                try:
                    self.usage_stats["requests"] += 1
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code in {429, 500, 502, 503, 504} and attempt < max_retries:
                        await asyncio.sleep(0.5 * (2**attempt))
                        continue
                    if resp.status_code >= 400:
                        self.usage_stats["errors"] += 1
                        raise CrustdataError(
                            f"Crustdata API returned HTTP {resp.status_code}",
                            status_code=resp.status_code,
                            retryable=resp.status_code in {429, 500, 502, 503, 504},
                        )
                    data = resp.json()
                    if key:
                        self._cache[key] = (time.monotonic() + cache_ttl_seconds, data)
                    return data
                except httpx.HTTPError as exc:
                    last_exc = exc
                    if attempt < max_retries:
                        await asyncio.sleep(0.5 * (2**attempt))
                        continue
                    self.usage_stats["errors"] += 1
                    raise CrustdataError(
                        f"Crustdata transport error: {type(exc).__name__}",
                        status_code=502,
                        retryable=True,
                    ) from exc

        raise CrustdataError(
            f"Crustdata request failed: {last_exc}", status_code=502, retryable=True
        )

    async def identify_or_enrich_company(
        self,
        *,
        domain: str | None = None,
        company_name: str | None = None,
    ) -> NormalizedCompanyIntelligence | None:
        if not domain and not company_name:
            raise ValueError("Either domain or company_name is required.")

        if domain:
            raw = await self._post("/company/enrich", {"domains": [domain.strip().lower()]})
        else:
            raw = await self._post(
                "/company/search",
                {"search": {"query": company_name}, "limit": 5},
            )

        records: list[dict[str, Any]] = []
        if isinstance(raw, list):
            records = [r for r in raw if isinstance(r, dict)]
        elif isinstance(raw, dict):
            for k in ("companies", "data", "results"):
                val = raw.get(k)
                if isinstance(val, list):
                    records = [r for r in val if isinstance(r, dict)]
                    break
            if not records and (
                raw.get("company_name") or raw.get("name") or raw.get("basic_info")
            ):
                records = [raw]

        if not records:
            return None

        top = records[0]
        # Crustdata 2025-11-01 /company/enrich returns:
        #   [{"matched_on": ..., "matches": [{"confidence_score": 1.0, "company_data": {"basic_info": {...}}}]}]
        # While /company/search returns {"companies": [{"crustdata_company_id": ..., "basic_info": {...}}]}
        if isinstance(top.get("matches"), list) and top["matches"]:
            first_match = top["matches"][0]
            if isinstance(first_match, dict):
                maybe_cd = first_match.get("company_data")
                top = maybe_cd if isinstance(maybe_cd, dict) else first_match
        else:
            maybe_cd2 = top.get("company_data")
            if isinstance(maybe_cd2, dict):
                top = maybe_cd2

        maybe_basic = top.get("basic_info")
        basic: dict[str, Any] = maybe_basic if isinstance(maybe_basic, dict) else {}
        merged: dict[str, Any] = {**top, **basic}

        resolved_name = str(
            merged.get("company_name")
            or merged.get("name")
            or merged.get("profile_name")
            or company_name
            or domain
        )
        resolved_domain = (
            str(
                merged.get("company_website_domain")
                or merged.get("primary_domain")
                or merged.get("domain")
                or domain
                or ""
            ).strip()
            or None
        )
        headcount = (
            merged.get("headcount_range")
            or merged.get("employee_count_range")
            or (
                str(merged.get("employee_count"))
                if merged.get("employee_count") is not None
                else None
            )
        )
        funding = (
            merged.get("funding_stage")
            or merged.get("last_funding_round_type")
            or merged.get("company_type")
        )
        industry = merged.get("industry") or (
            ", ".join(merged["industries"][:2])
            if isinstance(merged.get("industries"), list) and merged["industries"]
            else (
                ", ".join(merged["markets"][:2])
                if isinstance(merged.get("markets"), list) and merged["markets"]
                else None
            )
        )
        vel = merged.get("hiring_velocity_score") or merged.get("headcount_growth_6m_percent")
        desc = merged.get("description") or merged.get("linkedin_company_description") or ""

        return NormalizedCompanyIntelligence(
            name=resolved_name[:255],
            domain=resolved_domain[:255] if resolved_domain else None,
            industry=str(industry)[:200] if industry else None,
            headcount_range=str(headcount)[:100] if headcount else None,
            funding_stage=str(funding)[:120] if funding else None,
            description=str(desc)[:2000] or None,
            hiring_velocity_score=float(vel) if isinstance(vel, int | float) else None,
            is_verified=True,
            raw_payload=top,
        )

    async def search_jobs(
        self,
        keyword: str,
        *,
        location: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        conditions: list[dict[str, Any]] = [
            {"field": "job_details.title", "type": "[.]", "value": keyword}
        ]
        if location and location.strip():
            conditions.append(
                {
                    "field": "company.locations.country",
                    "type": "[.]",
                    "value": "India" if "india" in location.lower() else location.strip(),
                }
            )
        raw = await self._post(
            "/job/search",
            {
                "filters": {"op": "and", "conditions": conditions},
                "limit": max(1, min(limit, 50)),
            },
        )
        rows: list[dict[str, Any]] = []
        if isinstance(raw, list):
            rows = [r for r in raw if isinstance(r, dict)]
        elif isinstance(raw, dict):
            for k in ("job_listings", "jobs", "data", "results"):
                val = raw.get(k)
                if isinstance(val, list):
                    rows = [r for r in val if isinstance(r, dict)]
                    break

        normalized: list[dict[str, Any]] = []
        for item in rows:
            raw_details = item.get("job_details")
            details: dict[str, Any] = raw_details if isinstance(raw_details, dict) else {}
            raw_comp = item.get("company")
            comp: dict[str, Any] = raw_comp if isinstance(raw_comp, dict) else {}
            raw_basic = comp.get("basic_info")
            basic: dict[str, Any] = raw_basic if isinstance(raw_basic, dict) else {}
            raw_locs = comp.get("locations")
            locs: dict[str, Any] = raw_locs if isinstance(raw_locs, dict) else {}
            city = locs.get("city")
            state = locs.get("state")
            country = locs.get("country")
            loc_str = ", ".join(str(p) for p in (city, state, country) if p) or str(
                item.get("location") or "India / Global"
            )
            normalized.append(
                {
                    **item,
                    "title": details.get("title") or item.get("title") or "",
                    "url": details.get("url") or item.get("url") or "",
                    "employment_type": details.get("employment_type")
                    or item.get("employment_type")
                    or "internship",
                    "company": basic.get("name") or item.get("company") or "",
                    "domain": basic.get("primary_domain") or item.get("domain") or "",
                    "location": loc_str,
                    "country": country,
                    "state": state,
                    "city": city,
                    "source": details.get("source") or "crustdata",
                }
            )
        return normalized
