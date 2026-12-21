"""Domain service orchestrating Olostep web discovery, Crustdata company intelligence & Watchtower."""

from __future__ import annotations

import hashlib
import logging
import re
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, settings
from app.core.errors import ProblemDetailError
from app.integrations.crustdata import CrustdataClient, CrustdataError
from app.integrations.olostep import OlostepClient, OlostepError, validate_public_http_url
from app.models.entities import (
    AnalyticsEvent,
    Notification,
    OlostepUsageLog,
    Opportunity,
    OpportunityEligibility,
    OpportunityMonitor,
    OpportunitySource,
    Organization,
    Profile,
)
from app.repositories.embeddings import EmbeddingRepository
from app.schemas.common import (
    CompanyEnrichRequest,
    MonitorCreateRequest,
    MonitorResponse,
    MonitorUpdateRequest,
    OlostepMetricsResponse,
    OrganizationResponse,
    ResearchDiscoverRequest,
    ResearchDiscoverResponse,
)
from app.services.olostep_control import (
    check_olostep_runtime_active,
    make_session_activation_checker,
)
from app.services.opportunities import OpportunityService
from app.services.opportunity_text import build_opportunity_embedding_payload

logger = logging.getLogger("opportunity_os.intelligence")

_KNOWN_SKILL_TOKENS: tuple[tuple[str, str], ...] = (
    ("python", "Python"),
    ("typescript", "TypeScript"),
    ("javascript", "JavaScript"),
    ("react", "React"),
    ("next.js", "Next.js"),
    ("fastapi", "FastAPI"),
    ("django", "Django"),
    ("node.js", "Node.js"),
    ("sql", "SQL"),
    ("postgresql", "PostgreSQL"),
    ("pytorch", "PyTorch"),
    ("tensorflow", "TensorFlow"),
    ("machine learning", "Machine Learning"),
    ("deep learning", "Deep Learning"),
    ("nlp", "NLP"),
    ("llm", "LLMs"),
    ("docker", "Docker"),
    ("kubernetes", "Kubernetes"),
    ("aws", "AWS"),
    ("java", "Java"),
    ("c++", "C++"),
    ("go ", "Go"),
)

_STIPEND_RE = re.compile(
    r"(?:₹|INR|Rs\.?)\s*(?:\d[\d,]{2,}(?:\s*-\s*[\d,]{3,})?|\d+\s*k)(?:\s*/\s*(?:mo|month|yr|year)|k/month|k/mo|\s*LPA)?",
    re.I,
)


def _extract_skills_from_text(text: str) -> list[str]:
    low = f" {text.lower()} "
    matched: list[str] = []
    for needle, label in _KNOWN_SKILL_TOKENS:
        if needle in low and label not in matched:
            matched.append(label)
    return matched[:8] or ["Python", "Problem Solving"]


def _infer_stipend(text: str) -> str | None:
    match = _STIPEND_RE.search(text or "")
    if match:
        return match.group(0).strip()[:100]
    return None


def _infer_opportunity_type(title: str, description: str) -> str:
    txt = f"{title} {description}".lower()
    if "hackathon" in txt:
        return "hackathon"
    if "fellowship" in txt:
        return "fellowship"
    if "scholarship" in txt or "grant" in txt:
        return "scholarship"
    if "intern" in txt:
        return "internship"
    return "full_time"


def _infer_location(text: str) -> str:
    low = text.lower()
    for city in (
        "Bengaluru",
        "Bangalore",
        "Hyderabad",
        "Mumbai",
        "Pune",
        "Chennai",
        "Delhi",
        "Remote",
    ):
        if city.lower() in low:
            return "Bengaluru" if city == "Bangalore" else city
    return "India / Remote"


_NOISE_ORG_WORDS = frozenset(
    {
        "in",
        "at",
        "for",
        "to",
        "of",
        "by",
        "on",
        "india",
        "remote",
        "hybrid",
        "apply",
        "apply now",
        "intern",
        "internship",
        "internships",
        "job",
        "jobs",
        "career",
        "careers",
        "telegram",
        "updates",
        "off campus drive updates",
        "hiring",
    }
)
_DATE_OR_YEAR_RE = re.compile(
    r"^(?:\d{4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|[A-Za-z]{3,9}\s+\d{4})$",
    re.IGNORECASE,
)


def _is_valid_org_candidate(candidate: str) -> bool:
    cleaned = re.sub(r"\s+", " ", candidate).strip(" -–—|•:,.")
    if not (2 <= len(cleaned) <= 70):
        return False
    lowered = cleaned.lower()
    if len(cleaned) == 2 and not cleaned.isupper():
        return False
    if _DATE_OR_YEAR_RE.match(cleaned) or cleaned.isdigit():
        return False
    if lowered in _NOISE_ORG_WORDS:
        return False
    if "telegram" in lowered or "off campus drive" in lowered or "whatsapp" in lowered:
        return False
    return not any(
        site in lowered
        for site in (
            "wellfound",
            "shine.com",
            "glassdoor",
            "indeed",
            "linkedin",
            "ziprecruiter",
            "job4freshers",
            "naukri",
            "internshala",
            "unstop",
        )
    )


def _extract_org_name(title: str, url: str) -> str:
    candidate = ""
    for sep in (" at ", " - ", " | ", " – "):
        if sep in title:
            candidate = title.split(sep)[-1].strip()
            break
    if candidate:
        for tail in (
            " • ",
            " | ",
            " in India",
            " in Bengaluru",
            " in Bangalore",
            " in Pune",
            " in Hyderabad",
            " - ",
            " – ",
        ):
            if tail in candidate:
                candidate = candidate.split(tail, 1)[0].strip()
        if _is_valid_org_candidate(candidate):
            return candidate
    if " at " in title:
        after_at = title.split(" at ")[-1].split(" • ")[0].split(" | ")[0].strip()
        if _is_valid_org_candidate(after_at):
            return after_at
    host = (urlparse(url).hostname or "verified-source").replace("www.", "")
    return host.split(".")[0].capitalize()


_LISTICLE_TITLE_RE = re.compile(
    r"(?:\btop\s+\d+\b|\bbest\s+\d*\s*(?:websites|portals|internships|jobs)\b|\bhow\s+to\s+get\b|\blist\s+of\b|\btips\s+to\b|\btelegram\b|\bwhatsapp\b)",
    re.IGNORECASE,
)
_NOISE_DOMAINS = (
    "youtube.com",
    "youtu.be",
    "reddit.com",
    "quora.com",
    "instagram.com",
    "facebook.com",
    "pinterest.com",
    "t.me",
)
_TRACKING_QUERY_PREFIXES = ("utm_", "fbclid", "gclid", "mc_cid", "mc_eid")
_DEADLINE_RE = re.compile(
    r"(?:job\s*posting\s*end\s*date|deadline|apply\s*by|closes?\s*on|last\s*date)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2})",
    re.IGNORECASE,
)
_CITY_STATE_MAP: tuple[tuple[str, str, str], ...] = (
    ("bengaluru", "Bengaluru", "Karnataka"),
    ("bangalore", "Bengaluru", "Karnataka"),
    ("hyderabad", "Hyderabad", "Telangana"),
    ("mumbai", "Mumbai", "Maharashtra"),
    ("pune", "Pune", "Maharashtra"),
    ("chennai", "Chennai", "Tamil Nadu"),
    ("gurugram", "Gurugram", "Haryana"),
    ("gurgaon", "Gurugram", "Haryana"),
    ("noida", "Noida", "Uttar Pradesh"),
    ("delhi", "New Delhi", "Delhi"),
    ("kolkata", "Kolkata", "West Bengal"),
    ("ahmedabad", "Ahmedabad", "Gujarat"),
)


def _canonicalize_url(raw_url: str) -> str:
    parsed = urlparse(raw_url.strip())
    kept = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if not any(k.lower().startswith(pref) for pref in _TRACKING_QUERY_PREFIXES)
    ]
    clean_path = parsed.path.rstrip("/") or "/"
    return urlunparse(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            clean_path,
            "",
            urlencode(kept, doseq=True),
            "",
        )
    )


def _is_noise_or_listicle(title: str, url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    if any(dom == host or host.endswith(f".{dom}") for dom in _NOISE_DOMAINS):
        return True
    if _LISTICLE_TITLE_RE.search(title or ""):
        return True
    path = (urlparse(url).path or "/").lower()
    return "/blog/" in path or "/articles/" in path


def _extract_geo_and_mode(
    text: str,
    *,
    req_country: str | None = None,
    req_state: str | None = None,
    req_city: str | None = None,
    req_work_mode: str | None = None,
) -> tuple[str, str | None, str | None, str]:
    low = (text or "").lower()
    city = req_city.strip() if req_city and req_city.strip() else None
    state = req_state.strip() if req_state and req_state.strip() else None
    for needle, canon_city, canon_state in _CITY_STATE_MAP:
        if needle in low:
            city = canon_city
            state = canon_state
            break

    mode = req_work_mode or "onsite"
    if "remote" in low and "hybrid" in low:
        mode = "hybrid"
    elif "remote" in low:
        mode = "remote"
    elif "hybrid" in low:
        mode = "hybrid"

    country = (req_country or "India").strip() or "India"
    return country, state, city, mode


def _extract_deadline(text: str) -> datetime | None:
    match = _DEADLINE_RE.search(text or "")
    if not match:
        return None
    try:
        dt = datetime.fromisoformat(match.group(1))
        return dt.replace(tzinfo=UTC)
    except ValueError:
        return None


def _build_search_queries(payload: ResearchDiscoverRequest) -> list[str]:
    base = payload.query.strip()
    geo_parts = [p for p in (payload.city, payload.state, payload.country) if p and p.strip()]
    geo_str = " ".join(geo_parts)
    skill_str = " ".join(payload.skills[:2])
    mode_str = payload.work_mode or ""
    cat_str = payload.category or ""

    has_targeting = any(
        [
            payload.city,
            payload.state,
            payload.skills,
            payload.interests,
            payload.work_mode,
            payload.category,
            payload.experience_level,
        ]
    )
    if not has_targeting:
        return [base]

    primary = " ".join(
        tok
        for tok in (base, cat_str, payload.experience_level, geo_str, skill_str, mode_str, "apply")
        if tok
    ).strip()
    queries = [primary]
    if payload.city and payload.work_mode in (None, "remote", "hybrid"):
        queries.append(f"{base} {payload.country} remote {skill_str} careers apply".strip())
    return queries[:2]


class IntelligenceService:
    """Orchestrates real Olostep discovery, Crustdata company caching, and watchtower monitors."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        olostep_client: OlostepClient | None = None,
        crustdata_client: CrustdataClient | None = None,
        embedding_adapter: Any | None = None,
        run_id: UUID | None = None,
        activation_checker: Callable[[], Awaitable[bool]] | None = None,
        app_settings: Settings | None = None,
    ) -> None:
        self._session = session
        self._settings = app_settings or (
            olostep_client._settings if olostep_client is not None else settings
        )
        self._olostep = olostep_client or OlostepClient(self._settings)
        self._crustdata = crustdata_client or CrustdataClient()
        self._embedding_adapter = embedding_adapter
        self._run_id = run_id
        self._activation_checker = activation_checker

    def _effective_activation_checker(self) -> Callable[[], Awaitable[bool]]:
        if self._activation_checker is not None:
            return self._activation_checker
        return make_session_activation_checker(
            self._session, app_settings=self._settings, run_id=self._run_id
        )

    async def _assert_olostep_enabled(self) -> None:
        allowed = await self._effective_activation_checker()()
        if not allowed:
            raise ProblemDetailError(
                status_code=403,
                problem_type="urn:problem:feature_disabled",
                title="Live Web Intelligence Disabled",
                detail=(
                    "Olostep Live Web Intelligence is OFF or disabled by server policy. "
                    "An administrator must initiate a one-shot run."
                ),
            )

    async def _log_olostep_op(
        self,
        *,
        user_id: UUID,
        operation_type: str,
        query_or_url: str,
        country_code: str | None = None,
        location_filter: str | None = None,
        http_status: int | None = 200,
        results_found: int = 0,
        results_accepted: int = 0,
        results_filtered_noise: int = 0,
        latency_ms: int = 0,
        credits_consumed: int | None = None,
        error_message: str | None = None,
    ) -> None:
        resolved_uid = None if user_id == UUID(int=0) else user_id
        self._session.add(
            OlostepUsageLog(
                user_id=resolved_uid,
                run_id=self._run_id,
                operation_type=operation_type,
                query_or_url=query_or_url[:1000],
                country_code=country_code[:10] if country_code else None,
                location_filter=location_filter[:200] if location_filter else None,
                http_status=http_status,
                results_found=results_found,
                results_accepted=results_accepted,
                results_filtered_noise=results_filtered_noise,
                latency_ms=latency_ms,
                credits_consumed=credits_consumed,
                error_message=error_message[:500] if error_message else None,
            )
        )

    async def research_opportunities(
        self,
        user_id: UUID,
        payload: ResearchDiscoverRequest,
    ) -> ResearchDiscoverResponse:
        """Search/scrape genuine Environment A web sources via Olostep, filter noise, deduplicate, and persist."""
        await self._assert_olostep_enabled()

        discovered_raw: list[dict[str, str]] = []
        sources_recorded: list[str] = []
        filtered_noise_count = 0
        loc_tag = ", ".join(p for p in (payload.city, payload.state, payload.country) if p)
        max_results = int(getattr(self._settings, "OLOSTEP_MAX_RESULTS_PER_RUN", 12))
        bounded_limit = max(1, min(payload.limit, max_results))
        max_queries = max(1, int(getattr(self._settings, "OLOSTEP_MAX_QUERIES_PER_RUN", 2)))

        try:
            async with self._olostep.scoped_activation_checker(
                self._effective_activation_checker()
            ):
                if payload.target_url:
                    t0 = time.monotonic()
                    if payload.deep_crawl:
                        prev_credits = self._olostep.reported_credits_consumed
                        mapped = await self._olostep.map_site(
                            payload.target_url, search_query=payload.query
                        )
                        cur_credits = self._olostep.reported_credits_consumed
                        call_credits = (
                            (cur_credits - (prev_credits or 0))
                            if cur_credits is not None and cur_credits != prev_credits
                            else None
                        )
                        map_urls = [
                            str(u)
                            for u in (
                                (mapped.get("urls") if isinstance(mapped, dict) else None) or []
                            )[:bounded_limit]
                            if isinstance(u, str)
                        ]
                        await self._log_olostep_op(
                            user_id=user_id,
                            operation_type="map",
                            query_or_url=payload.target_url,
                            country_code="IN" if "india" in payload.country.lower() else None,
                            location_filter=loc_tag or None,
                            http_status=self._olostep.last_status_code or 200,
                            results_found=len(map_urls),
                            results_accepted=len(map_urls),
                            latency_ms=int((time.monotonic() - t0) * 1000),
                            credits_consumed=call_credits,
                        )
                        if len(map_urls) >= 2:
                            prev_credits = self._olostep.reported_credits_consumed
                            await self._olostep.batch_scrape(
                                [
                                    {"url": u, "custom_id": f"map-{i}"}
                                    for i, u in enumerate(map_urls[:5])
                                ]
                            )
                            cur_credits = self._olostep.reported_credits_consumed
                            batch_credits = (
                                (cur_credits - (prev_credits or 0))
                                if cur_credits is not None and cur_credits != prev_credits
                                else None
                            )
                            await self._log_olostep_op(
                                user_id=user_id,
                                operation_type="batch",
                                query_or_url=f"batch:{len(map_urls[:5])} urls",
                                http_status=self._olostep.last_status_code or 200,
                                results_found=len(map_urls[:5]),
                                results_accepted=len(map_urls[:5]),
                                credits_consumed=batch_credits,
                            )
                    prev_credits = self._olostep.reported_credits_consumed
                    scraped = await self._olostep.scrape(payload.target_url)
                    cur_credits = self._olostep.reported_credits_consumed
                    scrape_credits = (
                        (cur_credits - (prev_credits or 0))
                        if cur_credits is not None and cur_credits != prev_credits
                        else None
                    )
                    await self._log_olostep_op(
                        user_id=user_id,
                        operation_type="scrape",
                        query_or_url=scraped.url,
                        location_filter=loc_tag or None,
                        http_status=self._olostep.last_status_code or 200,
                        results_found=1,
                        results_accepted=1,
                        latency_ms=int((time.monotonic() - t0) * 1000),
                        credits_consumed=scrape_credits,
                    )
                    discovered_raw.append(
                        {
                            "title": scraped.title
                            or f"Opportunity at {urlparse(scraped.url).hostname}",
                            "url": scraped.url,
                            "description": scraped.markdown[:3500] or "Scraped posting content.",
                            "source_type": "external_web",
                            "source_provider": "olostep",
                            "verified_http": "accessible_verified",
                        }
                    )
                else:
                    queries = _build_search_queries(payload)[:max_queries]
                    for q_text in queries:
                        t0 = time.monotonic()
                        prev_credits = self._olostep.reported_credits_consumed
                        search_res = await self._olostep.search(q_text)
                        cur_credits = self._olostep.reported_credits_consumed
                        search_credits = (
                            (cur_credits - (prev_credits or 0))
                            if cur_credits is not None and cur_credits != prev_credits
                            else None
                        )
                        sliced_items = search_res.items[:bounded_limit]
                        found_n = len(sliced_items)
                        accepted_n = 0
                        noise_n = 0
                        for item in sliced_items:
                            if _is_noise_or_listicle(item.title, item.url):
                                noise_n += 1
                                continue
                            accepted_n += 1
                            desc_text = item.markdown or item.snippet or item.title
                            discovered_raw.append(
                                {
                                    "title": item.title,
                                    "url": item.url,
                                    "description": desc_text,
                                    "source_type": "external_web",
                                    "source_provider": "olostep",
                                    "verified_http": "accessible_verified"
                                    if len(desc_text) >= 180
                                    else "newly_discovered",
                                }
                            )
                        filtered_noise_count += noise_n
                        await self._log_olostep_op(
                            user_id=user_id,
                            operation_type="search",
                            query_or_url=q_text,
                            country_code="IN" if "india" in payload.country.lower() else None,
                            location_filter=loc_tag or None,
                            http_status=self._olostep.last_status_code or 200,
                            results_found=found_n,
                            results_accepted=accepted_n,
                            results_filtered_noise=noise_n,
                            latency_ms=int((time.monotonic() - t0) * 1000),
                            credits_consumed=search_credits,
                        )
        except ValueError as exc:
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:validation_failed",
                title="Disallowed Target URL",
                detail=str(exc),
            ) from exc
        except OlostepError as exc:
            await self._log_olostep_op(
                user_id=user_id,
                operation_type="scrape" if payload.target_url else "search",
                query_or_url=payload.target_url or payload.query,
                http_status=exc.status_code,
                error_message=str(exc),
            )
            await self._session.commit()
            raise ProblemDetailError(
                status_code=exc.status_code or 502,
                problem_type="urn:problem:external_provider_error",
                title="Olostep Research Unavailable",
                detail=str(exc),
            ) from exc

        # Pull active real-world jobs from Crustdata /job/search when configured
        if payload.enrich_companies and self._crustdata.is_configured and not payload.target_url:
            try:
                crust_jobs = await self._crustdata.search_jobs(
                    payload.query,
                    location=payload.city or payload.country,
                    limit=min(5, bounded_limit),
                )
                for cj in crust_jobs:
                    cj_title = str(cj.get("title") or "").strip()
                    cj_url = str(cj.get("url") or "").strip()
                    if not cj_title or not cj_url or _is_noise_or_listicle(cj_title, cj_url):
                        filtered_noise_count += 1
                        continue
                    try:
                        validate_public_http_url(cj_url, resolve_dns=False)
                    except ValueError:
                        filtered_noise_count += 1
                        continue
                    cj_comp = str(cj.get("company") or "").strip()
                    cj_loc = str(cj.get("location") or payload.country)
                    discovered_raw.append(
                        {
                            "title": f"{cj_title} at {cj_comp}" if cj_comp else cj_title,
                            "url": cj_url,
                            "description": f"{cj_title} opening at {cj_comp or 'Partner Company'} ({cj_loc}). Indexed via Crustdata Jobs.",
                            "source_type": "crustdata_job",
                            "source_provider": "crustdata",
                            "verified_http": "newly_discovered",
                            "explicit_org": cj_comp,
                            "explicit_location": cj_loc,
                        }
                    )
            except Exception as exc:
                logger.warning("Crustdata /job/search fallback skipped cleanly (%s).", exc)

        persisted: list[Opportunity] = []
        dedup_count = 0
        emb_repo = EmbeddingRepository(self._session)

        for entry in discovered_raw:
            try:
                url = _canonicalize_url(entry["url"].strip())
            except ValueError:
                url = entry["url"].strip()
            title = entry["title"].strip()[:250]
            desc = entry["description"].strip() or title
            org_name = entry.get("explicit_org") or _extract_org_name(title, url)
            domain = (urlparse(url).hostname or "unknown").lower()
            provider = entry.get("source_provider", "olostep")

            existing_stmt = (
                select(Opportunity)
                .where(
                    or_(
                        Opportunity.source_url == url,
                        (
                            (func.lower(Opportunity.title) == title.lower())
                            & (func.lower(Opportunity.organization) == org_name.lower())
                        ),
                    )
                )
                .options(selectinload(Opportunity.eligibility))
            )
            existing_opp = (await self._session.execute(existing_stmt)).scalars().first()
            await self._record_source_hit(domain=domain, provider=provider)
            if domain not in sources_recorded:
                sources_recorded.append(domain)

            if existing_opp is not None:
                dedup_count += 1
                existing_opp.last_verified_at = datetime.now(UTC)
                persisted.append(existing_opp)
                continue

            content_hash = hashlib.sha256(f"{title}|{org_name}|{url}".encode()).hexdigest()
            extracted_skills = _extract_skills_from_text(f"{title} {desc}")
            inferred_stipend = _infer_stipend(f"{title} {desc}")
            country, state, city, work_mode = _extract_geo_and_mode(
                f"{title} {desc} {entry.get('explicit_location', '')}",
                req_country=payload.country,
                req_state=payload.state,
                req_city=payload.city,
                req_work_mode=payload.work_mode,
            )
            loc_display = (
                ", ".join(p for p in (city, state) if p)
                or entry.get("explicit_location")
                or _infer_location(f"{title} {desc}")
            )
            inferred_type = _infer_opportunity_type(title, desc)
            if payload.category in (
                "internship",
                "full_time",
                "scholarship",
                "hackathon",
                "fellowship",
                "government_scheme",
            ):
                inferred_type = payload.category

            opp = Opportunity(
                title=title,
                organization=org_name,
                location=loc_display,
                type=inferred_type,
                description=desc[:5000],
                stipend_or_salary=inferred_stipend,
                deadline=_extract_deadline(f"{title}\n{desc}"),
                source_url=url,
                source_provider=provider,
                source_type=entry.get("source_type", "external_web"),
                source_domain=domain,
                opportunity_environment="real",
                is_simulated=False,
                application_execution_mode="external_manual",
                verification_status=entry.get("verified_http", "newly_discovered"),
                verification_checked_at=datetime.now(UTC),
                verification_http_status=200
                if entry.get("verified_http") == "accessible_verified"
                else None,
                country=country,
                state=state,
                city=city,
                work_mode=work_mode,
                experience_level=payload.experience_level or inferred_type,
                retrieval_timestamp=datetime.now(UTC),
                last_verified_at=datetime.now(UTC),
                content_hash=content_hash,
                confidence_score=Decimal("0.850"),
                is_active=True,
                raw_data={
                    "research_query": payload.query,
                    "domain": domain,
                    "country": country,
                    "state": state,
                    "city": city,
                },
            )
            self._session.add(opp)
            await self._session.flush()

            elig = OpportunityEligibility(
                opportunity_id=opp.id,
                required_skills=extracted_skills,
                eligible_batches=[2025, 2026, 2027, 2028],
                eligible_degrees=["B.Tech", "B.E.", "M.Tech", "MCA"],
                allowed_locations=[p for p in (city, state, "Remote") if p],
                remote_allowed=(
                    work_mode in ("remote", "hybrid") or "remote" in f"{title} {desc}".lower()
                ),
            )
            self._session.add(elig)
            await self._session.flush()
            opp.eligibility = elig

            emb_payload, emb_hash = build_opportunity_embedding_payload(opp)
            saved_vec = False
            if self._embedding_adapter is not None:
                try:
                    vec, model_id, model_ver = self._embedding_adapter.embed_one(emb_payload)
                    await emb_repo.save_embedding(
                        opp.id,
                        vec,
                        content_hash=emb_hash,
                        model_id=model_id,
                        model_version=model_ver,
                    )
                    saved_vec = True
                except Exception as exc:  # noqa: BLE001
                    logger.debug(
                        "Immediate opportunity embedding skipped (%s).", type(exc).__name__
                    )
            if not saved_vec:
                await emb_repo.upsert_pending(opp.id, content_hash=emb_hash)
            persisted.append(opp)

            if payload.enrich_companies and self._crustdata.is_configured:
                try:
                    enriched = await self.enrich_company(
                        CompanyEnrichRequest(domain=domain, company_name=org_name)
                    )
                    opp.organization_id = enriched.id
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "Crustdata company enrichment degraded cleanly for org=%s (%s).",
                        org_name,
                        type(exc).__name__,
                    )

        if len(persisted) > dedup_count and persisted:
            from app.services.automation_outbox import enqueue_outbox_event

            newest = persisted[-1]
            await enqueue_outbox_event(
                self._session,
                event_type="opportunity.discovered",
                aggregate_type="opportunity",
                aggregate_id=newest.id,
                user_id=None if user_id == UUID(int=0) else user_id,
                idempotency_key=f"wf03:discovered:{newest.id}",
                payload={
                    "opportunityId": str(newest.id),
                    "discoveredCount": len(persisted) - dedup_count,
                    "title": newest.title,
                    "organization": newest.organization,
                },
            )

        await self._session.commit()

        return ResearchDiscoverResponse(
            query=payload.query,
            discovered_count=len(persisted) - dedup_count,
            deduplicated_count=dedup_count,
            filtered_noise_count=filtered_noise_count,
            opportunities=[OpportunityService._to_response(o) for o in persisted],
            sources_recorded=sources_recorded,
            usage_stats=dict(self._olostep.usage_stats),
            location_targeted=loc_tag or payload.country,
        )

    async def verify_opportunities_freshness(
        self, *, user_id: UUID | None = None, limit: int = 20
    ) -> dict[str, int]:
        """Re-check public real-world opportunity URLs and update verification lifecycle status."""
        await self._assert_olostep_enabled()
        stmt = (
            select(Opportunity)
            .where(
                Opportunity.opportunity_environment == "real",
                Opportunity.is_simulated.is_(False),
                Opportunity.is_active.is_(True),
            )
            .order_by(Opportunity.verification_checked_at.asc().nullsfirst())
            .limit(max(1, min(limit, 50)))
        )
        opps = list((await self._session.execute(stmt)).scalars().all())
        checked = 0
        verified_ok = 0
        expired = 0
        now = datetime.now(UTC)

        for opp in opps:
            checked += 1
            v_status, http_code, err = await self._olostep.verify_public_url_liveness(
                opp.source_url
            )
            opp.verification_status = v_status
            opp.verification_checked_at = now
            opp.verification_http_status = http_code
            opp.verification_error = err
            opp.last_verified_at = now
            if v_status == "accessible_verified":
                verified_ok += 1
            elif v_status == "expired_or_removed":
                expired += 1
                opp.is_active = False

        if checked > 0:
            self._session.add(
                AnalyticsEvent(
                    user_id=user_id,
                    event_name="real_opportunities_freshness_checked",
                    event_metadata={
                        "checked": checked,
                        "accessible": verified_ok,
                        "expired": expired,
                    },
                )
            )
            await self._session.commit()

        return {
            "checked": checked,
            "accessible_verified": verified_ok,
            "expired_or_removed": expired,
        }

    async def get_olostep_metrics(self) -> OlostepMetricsResponse:
        """Aggregate Olostep discovery and verification quality telemetry from PostgreSQL."""
        logs = list(
            (
                await self._session.execute(
                    select(OlostepUsageLog).order_by(OlostepUsageLog.created_at.desc()).limit(100)
                )
            )
            .scalars()
            .all()
        )
        by_op: dict[str, int] = {}
        found = 0
        accepted = 0
        noise = 0
        lat_sum = 0
        errs = 0
        for row in logs:
            by_op[row.operation_type] = by_op.get(row.operation_type, 0) + 1
            found += int(row.results_found or 0)
            accepted += int(row.results_accepted or 0)
            noise += int(row.results_filtered_noise or 0)
            lat_sum += int(row.latency_ms or 0)
            if row.error_message or (row.http_status and row.http_status >= 400):
                errs += 1
        avg_lat = round(lat_sum / len(logs), 1) if logs else 0.0
        return OlostepMetricsResponse(
            total_calls=len(logs),
            by_operation=by_op,
            total_results_found=found,
            total_accepted=accepted,
            total_filtered_noise=noise,
            avg_latency_ms=avg_lat,
            error_count=errs,
            recent_logs=[
                {
                    "operation": r.operation_type,
                    "queryOrUrl": r.query_or_url,
                    "countryCode": r.country_code,
                    "locationFilter": r.location_filter,
                    "httpStatus": r.http_status,
                    "resultsFound": r.results_found,
                    "resultsAccepted": r.results_accepted,
                    "resultsFilteredNoise": r.results_filtered_noise,
                    "latencyMs": r.latency_ms,
                    "createdAt": r.created_at.isoformat() if r.created_at else None,
                }
                for r in logs[:12]
            ],
        )

    async def enrich_company(self, payload: CompanyEnrichRequest) -> OrganizationResponse:
        """Enrich or return 24h-cached organization firmographics via Crustdata."""
        if not payload.domain and not payload.company_name:
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:validation_failed",
                title="Missing Company Identifier",
                detail="Provide either domain or companyName.",
            )

        norm_domain = payload.domain.strip().lower() if payload.domain else None
        norm_name = payload.company_name.strip() if payload.company_name else None

        existing: Organization | None = None
        if norm_domain:
            existing = (
                await self._session.execute(
                    select(Organization).where(Organization.domain == norm_domain)
                )
            ).scalar_one_or_none()
        elif norm_name:
            existing = (
                await self._session.execute(
                    select(Organization).where(func.lower(Organization.name) == norm_name.lower())
                )
            ).scalar_one_or_none()

        fresh_cutoff = datetime.now(UTC) - timedelta(hours=24)
        if (
            not payload.force_refresh
            and existing is not None
            and existing.last_enriched_at is not None
            and (
                existing.last_enriched_at
                if existing.last_enriched_at.tzinfo
                else existing.last_enriched_at.replace(tzinfo=UTC)
            )
            >= fresh_cutoff
        ):
            return self._org_to_response(existing)

        try:
            intel = await self._crustdata.identify_or_enrich_company(
                domain=norm_domain, company_name=norm_name
            )
        except CrustdataError as exc:
            raise ProblemDetailError(
                status_code=exc.status_code or 502,
                problem_type="urn:problem:external_provider_error",
                title="Crustdata Intelligence Unavailable",
                detail=str(exc),
            ) from exc

        if intel is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Company Not Found",
                detail="No firmographic record found for supplied identifier.",
            )

        now = datetime.now(UTC)
        if existing is None and intel.domain:
            existing = (
                await self._session.execute(
                    select(Organization).where(Organization.domain == intel.domain.lower())
                )
            ).scalar_one_or_none()

        if existing is None:
            existing = Organization(
                name=intel.name,
                domain=intel.domain.lower() if intel.domain else None,
                industry=intel.industry,
                headcount_range=intel.headcount_range,
                funding_stage=intel.funding_stage,
                description=intel.description,
                hiring_velocity_score=(
                    Decimal(str(round(intel.hiring_velocity_score, 2)))
                    if intel.hiring_velocity_score is not None
                    else None
                ),
                is_verified=intel.is_verified,
                crustdata_payload=intel.raw_payload,
                last_enriched_at=now,
            )
            self._session.add(existing)
        else:
            existing.name = intel.name
            existing.industry = intel.industry
            existing.headcount_range = intel.headcount_range
            existing.funding_stage = intel.funding_stage
            existing.description = intel.description
            existing.hiring_velocity_score = (
                Decimal(str(round(intel.hiring_velocity_score, 2)))
                if intel.hiring_velocity_score is not None
                else None
            )
            existing.is_verified = intel.is_verified
            existing.crustdata_payload = intel.raw_payload
            existing.last_enriched_at = now

        await self._session.flush()
        await self._session.commit()
        await self._session.refresh(existing)
        return self._org_to_response(existing)

    async def list_companies(self, *, limit: int = 50) -> list[OrganizationResponse]:
        rows = (
            (
                await self._session.execute(
                    select(Organization).order_by(Organization.created_at.desc()).limit(limit)
                )
            )
            .scalars()
            .all()
        )
        return [self._org_to_response(r) for r in rows]

    async def get_company(self, org_id: UUID) -> OrganizationResponse:
        row = (
            await self._session.execute(select(Organization).where(Organization.id == org_id))
        ).scalar_one_or_none()
        if row is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Organization Not Found",
                detail="Requested company record does not exist.",
            )
        return self._org_to_response(row)

    async def list_monitors(self, user_id: UUID) -> list[MonitorResponse]:
        rows = (
            (
                await self._session.execute(
                    select(OpportunityMonitor)
                    .where(OpportunityMonitor.user_id == user_id)
                    .order_by(OpportunityMonitor.created_at.desc())
                )
            )
            .scalars()
            .all()
        )
        return [self._monitor_to_response(m) for m in rows]

    async def create_monitor(self, user_id: UUID, payload: MonitorCreateRequest) -> MonitorResponse:
        criteria = dict(payload.criteria or {})
        criteria["frequency"] = payload.frequency
        if payload.target_url:
            try:
                safe_url = validate_public_http_url(payload.target_url)
            except ValueError as exc:
                raise ProblemDetailError(
                    status_code=422,
                    problem_type="urn:problem:validation_failed",
                    title="Invalid Monitor URL",
                    detail=str(exc),
                ) from exc
            criteria["targetUrl"] = safe_url
            is_admin = False
            try:
                prof = (
                    await self._session.execute(select(Profile).where(Profile.id == user_id))
                ).scalar_one_or_none()
                is_admin = prof is not None and (prof.user_role or "student") == "admin"
            except Exception:  # noqa: BLE001
                is_admin = False

            runtime_active = await check_olostep_runtime_active(
                self._session, app_settings=self._settings
            )
            if self._olostep.is_configured and is_admin and runtime_active:
                try:
                    async with self._olostep.scoped_activation_checker(
                        self._effective_activation_checker()
                    ):
                        remote = await self._olostep.create_monitor(
                            safe_url, frequency=payload.frequency
                        )
                    if remote.get("id"):
                        criteria["olostepMonitorId"] = str(remote["id"])
                        criteria["providerSyncStatus"] = "synced"
                except OlostepError as exc:
                    logger.warning("Olostep remote monitor skipped cleanly: %s", exc)
                    criteria["providerSyncStatus"] = "local_only"
            else:
                criteria["providerSyncStatus"] = "local_only_olostep_off"

        monitor = OpportunityMonitor(
            user_id=user_id,
            target_organization=payload.target_organization,
            criteria=criteria,
            is_active=True,
        )
        self._session.add(monitor)
        await self._session.commit()
        await self._session.refresh(monitor)
        return self._monitor_to_response(monitor)

    async def update_monitor(
        self, user_id: UUID, monitor_id: UUID, payload: MonitorUpdateRequest
    ) -> MonitorResponse:
        monitor = (
            await self._session.execute(
                select(OpportunityMonitor).where(
                    OpportunityMonitor.id == monitor_id,
                    OpportunityMonitor.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if monitor is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Monitor Not Found",
                detail="Requested watchtower monitor does not exist.",
            )

        criteria = dict(monitor.criteria or {})
        if payload.target_organization is not None:
            monitor.target_organization = payload.target_organization.strip()
        if payload.frequency is not None:
            criteria["frequency"] = payload.frequency
        if payload.target_url is not None:
            cleaned_url = payload.target_url.strip()
            if cleaned_url:
                try:
                    criteria["targetUrl"] = validate_public_http_url(cleaned_url)
                except ValueError as exc:
                    raise ProblemDetailError(
                        status_code=422,
                        problem_type="urn:problem:validation_failed",
                        title="Invalid Monitor URL",
                        detail=str(exc),
                    ) from exc
            else:
                criteria.pop("targetUrl", None)
        if payload.is_active is not None:
            monitor.is_active = payload.is_active

        monitor.criteria = criteria
        await self._session.commit()
        await self._session.refresh(monitor)
        return self._monitor_to_response(monitor)

    async def delete_monitor(self, user_id: UUID, monitor_id: UUID) -> None:
        stmt = delete(OpportunityMonitor).where(
            OpportunityMonitor.id == monitor_id,
            OpportunityMonitor.user_id == user_id,
        )
        res = await self._session.execute(stmt)
        if (res.rowcount or 0) == 0:  # type: ignore[attr-defined]
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Monitor Not Found",
                detail="Requested watchtower monitor does not exist.",
            )
        await self._session.commit()

    async def sync_live_catalog_and_monitors(
        self,
        *,
        limit_per_query: int = 8,
    ) -> dict[str, Any]:
        """Run scheduled Olostep + Crustdata ingestion & active Watchtower monitors when explicitly enabled."""
        if not bool(getattr(self._settings, "OLOSTEP_CRON_ENABLED", False)):
            logger.info(
                "Scheduled Olostep catalog/monitor sync skipped (OLOSTEP_CRON_ENABLED=false)."
            )
            return {
                "status": "skipped",
                "reason": "scheduled_olostep_cron_disabled",
                "discovered": 0,
                "monitors_checked": 0,
                "provider_calls": 0,
            }

        if not await check_olostep_runtime_active(self._session, app_settings=self._settings):
            logger.info("Scheduled Olostep catalog/monitor sync skipped (runtime flag OFF).")
            return {
                "status": "skipped",
                "reason": "olostep_live_intelligence_off",
                "discovered": 0,
                "monitors_checked": 0,
                "provider_calls": 0,
            }

        if not self._olostep.is_configured:
            return {
                "status": "skipped",
                "reason": "olostep_unconfigured",
                "discovered": 0,
                "monitors_checked": 0,
                "provider_calls": 0,
            }

        total_discovered = 0
        default_configs = (
            ("software engineering AI internship India 2026 apply", None, None),
            ("software AI internship Hyderabad Telangana apply", "Telangana", "Hyderabad"),
            ("backend fullstack internship Bengaluru Karnataka apply", "Karnataka", "Bengaluru"),
        )
        system_uid = UUID("00000000-0000-0000-0000-000000000000")
        for query, st_name, city_name in default_configs:
            try:
                res = await self.research_opportunities(
                    system_uid,
                    ResearchDiscoverRequest(
                        query=query,
                        country="India",
                        state=st_name,
                        city=city_name,
                        limit=limit_per_query,
                        enrich_companies=True,
                    ),
                )
                total_discovered += res.discovered_count
            except ProblemDetailError as exc:
                logger.warning("Default internship sync skipped (%s).", exc.detail)

        freshness = await self.verify_opportunities_freshness(limit=15)
        logger.info("Scheduled opportunity freshness check: %s", freshness)

        monitors_checked = 0
        active_monitors = list(
            (
                await self._session.execute(
                    select(OpportunityMonitor).where(OpportunityMonitor.is_active.is_(True))
                )
            )
            .scalars()
            .all()
        )
        for mon in active_monitors:
            monitors_checked += 1
            target_url = None
            if isinstance(mon.criteria, dict):
                raw_url = mon.criteria.get("targetUrl")
                if isinstance(raw_url, str) and raw_url.strip():
                    target_url = raw_url.strip()
            try:
                res = await self.research_opportunities(
                    mon.user_id,
                    ResearchDiscoverRequest(
                        query=f"{mon.target_organization} internship India",
                        target_url=target_url,
                        limit=5,
                        enrich_companies=True,
                    ),
                )
                total_discovered += res.discovered_count
                criteria = dict(mon.criteria or {})
                criteria["lastCheckedAt"] = datetime.now(UTC).isoformat()
                criteria["lastDiscoveredCount"] = res.discovered_count
                if res.opportunities:
                    digest = hashlib.sha256(
                        "|".join(str(o.id) for o in res.opportunities).encode()
                    ).hexdigest()[:16]
                    prev_digest = criteria.get("lastContentHash")
                    criteria["lastContentHash"] = digest
                    if res.discovered_count > 0 or (prev_digest and prev_digest != digest):
                        self._session.add(
                            Notification(
                                user_id=mon.user_id,
                                title=f"Watchtower Alert: {mon.target_organization}",
                                message=(
                                    f"Detected {res.discovered_count} new opening(s) for "
                                    f"{mon.target_organization}."
                                ),
                                type="opportunity_alert",
                                is_read=False,
                            )
                        )
                mon.criteria = criteria
            except ProblemDetailError as exc:
                logger.warning("Watchtower monitor %s skipped (%s).", mon.id, exc.detail)

        await self._session.commit()
        return {"discovered": total_discovered, "monitors_checked": monitors_checked}

    async def _record_source_hit(self, *, domain: str, provider: str) -> None:
        src = (
            await self._session.execute(
                select(OpportunitySource).where(
                    OpportunitySource.provider == provider,
                    OpportunitySource.domain == domain,
                )
            )
        ).scalar_one_or_none()
        now = datetime.now(UTC)
        if src is None:
            self._session.add(
                OpportunitySource(
                    provider=provider,
                    domain=domain,
                    last_scraped_at=now,
                    status="healthy",
                    last_response_code=200,
                    requests_count=1,
                )
            )
        else:
            src.last_scraped_at = now
            src.status = "healthy"
            src.last_response_code = 200
            src.requests_count = int(src.requests_count or 0) + 1

    @staticmethod
    def _org_to_response(org: Organization) -> OrganizationResponse:
        return OrganizationResponse(
            id=org.id,
            name=org.name,
            domain=org.domain,
            industry=org.industry,
            headcount_range=org.headcount_range,
            funding_stage=org.funding_stage,
            description=org.description,
            hiring_velocity_score=(
                float(org.hiring_velocity_score) if org.hiring_velocity_score is not None else None
            ),
            is_verified=bool(org.is_verified),
            verification_status=getattr(org, "verification_status", "NOT_SUBMITTED")
            or ("VERIFIED" if org.is_verified else "NOT_SUBMITTED"),
            last_enriched_at=org.last_enriched_at,
        )

    @staticmethod
    def _monitor_to_response(monitor: OpportunityMonitor) -> MonitorResponse:
        return MonitorResponse(
            id=monitor.id,
            user_id=monitor.user_id,
            target_organization=monitor.target_organization,
            criteria=dict(monitor.criteria or {}),
            is_active=True if monitor.is_active is None else bool(monitor.is_active),
            created_at=monitor.created_at,
        )
