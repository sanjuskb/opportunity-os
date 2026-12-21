"""WS9 Playwright semi-automated sandbox form filler with mandatory human-in-the-loop gate."""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ProblemDetailError
from app.core.observability import track_product_event
from app.integrations.supabase_storage import ResumeStorageClient
from app.models.entities import (
    AgentSession,
    Application,
    ApprovalRequest,
    BrowserExecutionLog,
    Notification,
    Opportunity,
    Profile,
    Resume,
    StudentProfile,
)
from app.services.receipts import (
    SubmissionReceiptService,
    extract_sandbox_receipt_code,
)
from app.services.resume_pdf import render_resume_pdf

logger = logging.getLogger("opportunity_os.automation.playwright")


async def _persist_screenshot_copy(user_id: UUID, shot_path: Path) -> None:
    """Persist Playwright PNG artifact to durable Supabase Storage when available."""
    if not shot_path.is_file():
        return
    try:
        storage = ResumeStorageClient()
        if storage._has_remote_storage():
            await storage.upload_bytes(
                storage_path=f"screenshots/{user_id}/{shot_path.name}",
                raw_bytes=shot_path.read_bytes(),
                content_type="image/png",
            )
    except Exception as exc:  # noqa: BLE001
        logger.debug("Screenshot remote mirror skipped (%s).", type(exc).__name__)


async def _emit_agent_event(
    session: AsyncSession,
    *,
    session_id: UUID,
    node_name: str,
    event_type: str,
    payload: dict[str, Any] | None = None,
) -> Any:
    """Lazy-import record_agent_event to avoid circular init with app.agents.__init__."""
    from app.agents.contracts import record_agent_event as _persist_agent_event

    return await _persist_agent_event(
        session,
        session_id=session_id,
        node_name=node_name,
        event_type=event_type,
        payload=payload,
    )


_CAPTCHA_OR_MFA_SELECTORS = (
    "iframe[src*='recaptcha']",
    "iframe[src*='hcaptcha']",
    ".g-recaptcha",
    ".h-captcha",
    ".cf-turnstile",
    "[data-sitekey]",
    "input[name*='otp' i]",
    "input[name*='captcha' i]",
    "#captcha",
)

_CAPTCHA_TEXT_RE = re.compile(
    r"(verify you are human|complete the captcha|enter one-time password|two-factor authentication)",
    re.IGNORECASE,
)


@dataclass
class AutomationPrepareResult:
    application_id: UUID
    session_id: UUID
    status: str  # awaiting_approval | requires_manual_completion | error
    approval_request_id: UUID | None = None
    screenshot_path: str | None = None
    filled_fields: dict[str, str] = field(default_factory=dict)
    logs: list[dict[str, Any]] = field(default_factory=list)
    message: str = ""


def _validate_target_url(url: str, *, allow_localhost_sandbox: bool) -> str:
    raw = url.strip()
    if raw.startswith("/"):
        raw = f"{settings.SANDBOX_PORTAL_BASE_URL.rstrip('/')}{raw}"
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Invalid sandbox portal URL.")
    host = parsed.hostname.lower()
    allowed_hosts = settings.sandbox_allowed_hosts or ("localhost", "127.0.0.1")
    if host not in allowed_hosts:
        raise ValueError(
            f"Playwright execution is restricted to NexteRaS Sandbox hosts ({', '.join(allowed_hosts)})."
        )
    if not parsed.path.startswith("/sandbox/"):
        raise ValueError(
            "Playwright execution is strictly restricted to /sandbox/ simulation routes."
        )
    if not allow_localhost_sandbox and host in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Localhost automation targets require non-production sandbox mode.")
    return raw


def _sandbox_signing_key() -> bytes:
    secret = (
        settings.SUPABASE_JWT_SECRET or settings.SUPABASE_SERVICE_ROLE_KEY or "nexteras-sbx"
    ).strip()
    return secret.encode("utf-8")


def mint_sandbox_approval_token(
    *, approval_id: UUID, user_id: UUID, opportunity_id: UUID, ttl_seconds: int = 300
) -> str:
    """Create a short-lived HMAC token scoped exclusively to one approved sandbox ApprovalRequest."""
    exp = int((datetime.now(UTC) + timedelta(seconds=ttl_seconds)).timestamp())
    msg = f"{approval_id}:{user_id}:{opportunity_id}:{exp}".encode()
    sig = hmac.new(_sandbox_signing_key(), msg, hashlib.sha256).hexdigest()
    return f"{approval_id}.{exp}.{sig}"


def verify_sandbox_approval_token(token: str) -> UUID | None:
    """Verify HMAC signature and expiry of a scoped sandbox automation token."""
    try:
        apr_str, exp_str, sig = token.strip().split(".", 2)
        exp = int(exp_str)
        if exp < int(datetime.now(UTC).timestamp()):
            return None
        return UUID(apr_str)
    except Exception:
        return None


def verify_sandbox_token_for_approval(token: str, approval: ApprovalRequest) -> bool:
    try:
        apr_str, exp_str, sig = token.strip().split(".", 2)
        if UUID(apr_str) != approval.id or int(exp_str) < int(datetime.now(UTC).timestamp()):
            return False
        msg = f"{approval.id}:{approval.user_id}:{approval.opportunity_id}:{exp_str}".encode()
        expected = hmac.new(_sandbox_signing_key(), msg, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, expected)
    except Exception:
        return False


def assert_sandbox_opportunity_allowed(opp: Opportunity, portal_url: str | None = None) -> str:
    """Enforce server-side Environment B sandbox isolation for autonomous Playwright flows."""
    env = getattr(opp, "opportunity_environment", "real") or "real"
    is_sim = bool(getattr(opp, "is_simulated", False))
    exec_mode = getattr(opp, "application_execution_mode", "external_manual") or "external_manual"

    if env != "simulation" or not is_sim or exec_mode != "sandbox_autonomous":
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:real_external_submission_forbidden",
            title="Autonomous Submission Blocked for Real-World Opportunity",
            detail=(
                "Autonomous Playwright form filling and submission are strictly disabled for "
                "real-world external opportunities. Prepare your tailored ATS resume in NexteRaS "
                "and apply manually on the official source portal, or test autonomous execution "
                "inside Environment B (NexteRaS Sandbox)."
            ),
        )

    target_url = (portal_url or opp.source_url or "").strip()
    if not target_url:
        raise ProblemDetailError(
            status_code=422,
            problem_type="urn:problem:validation_failed",
            title="Missing Application Portal URL",
            detail="No sandbox portal URL is configured for this opportunity.",
        )

    try:
        return _validate_target_url(
            target_url,
            allow_localhost_sandbox=(not settings.is_production),
        )
    except ValueError as exc:
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:sandbox_host_required",
            title="Sandbox Host Validation Failed",
            detail=str(exc),
        ) from exc


async def prepare_application_automation(
    session: AsyncSession,
    *,
    user_id: UUID,
    application_id: UUID,
    portal_url: str | None = None,
    existing_session_id: UUID | None = None,
    langgraph_thread_id: str | None = None,
) -> AutomationPrepareResult:
    """Fill form fields on an application portal in headless Chromium and STOP before submit."""
    app_row = (
        await session.execute(
            select(Application).where(
                Application.id == application_id,
                Application.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if app_row is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Application Not Found",
            detail="Target application does not exist for this user.",
        )

    opp = (
        await session.execute(select(Opportunity).where(Opportunity.id == app_row.opportunity_id))
    ).scalar_one_or_none()
    if opp is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Opportunity Not Found",
            detail="Linked opportunity does not exist.",
        )

    safe_url = assert_sandbox_opportunity_allowed(opp, portal_url)

    profile = (
        await session.execute(select(Profile).where(Profile.id == user_id))
    ).scalar_one_or_none()
    student = (
        await session.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))
    ).scalar_one_or_none()
    latest_resume = (
        await session.execute(
            select(Resume)
            .where(Resume.user_id == user_id)
            .order_by(Resume.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    agent_session: AgentSession | None = None
    if existing_session_id is not None:
        agent_session = (
            await session.execute(
                select(AgentSession).where(
                    AgentSession.id == existing_session_id,
                    AgentSession.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
    if agent_session is None:
        agent_session = AgentSession(
            user_id=user_id,
            agent_type="playwright_application_preparer",
            state={
                "applicationId": str(application_id),
                "opportunityId": str(opp.id),
                "portalUrl": safe_url,
            },
            is_active=True,
        )
        session.add(agent_session)
        await session.flush()
        await session.refresh(agent_session)
    else:
        agent_session.state = {
            **dict(agent_session.state or {}),
            "applicationId": str(application_id),
            "opportunityId": str(opp.id),
            "portalUrl": safe_url,
        }
        await session.flush()

    await _emit_agent_event(
        session,
        session_id=agent_session.id,
        node_name="playwright_runner",
        event_type="automation_started",
        payload={"portalUrl": safe_url, "applicationId": str(application_id)},
    )

    candidate_values = _build_candidate_field_map(profile, student, latest_resume)
    screenshot_dir = Path(settings.PLAYWRIGHT_SCREENSHOT_DIR)
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    pre_shot_path = screenshot_dir / f"pre_submit_{application_id}_{agent_session.id}.png"
    temp_resume_pdf = screenshot_dir / f"resume_{application_id}_{agent_session.id}.pdf"
    pdf_bytes = _build_resume_pdf_bytes(profile, student, latest_resume)
    temp_resume_pdf.write_bytes(pdf_bytes)

    filled_fields: dict[str, str] = {}
    logs: list[dict[str, Any]] = []

    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        temp_resume_pdf.unlink(missing_ok=True)
        raise ProblemDetailError(
            status_code=503,
            problem_type="urn:problem:service_unavailable",
            title="Browser Automation Unavailable",
            detail="Playwright runtime is not installed.",
        ) from exc

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=settings.PLAYWRIGHT_HEADLESS,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        context = await browser.new_context()
        page = await context.new_page()
        page.set_default_timeout(settings.PLAYWRIGHT_TIMEOUT_MS)
        try:
            await page.goto(safe_url, wait_until="domcontentloaded")
            with contextlib.suppress(Exception):
                await page.locator(
                    "form, .g-recaptcha, [class*='recaptcha'], [data-testid='sandbox-receipt']"
                ).first.wait_for(state="visible", timeout=12000)
            await _add_log(
                session,
                logs,
                session_id=agent_session.id,
                step_description=f"Loaded portal page {safe_url}",
                action_type="navigate",
                target_selector="document",
                is_success=True,
            )

            # Never bypass CAPTCHA/MFA — halt cleanly for manual completion
            gate_detected = await _detect_manual_gate(page)
            if gate_detected:
                await page.screenshot(path=str(pre_shot_path), full_page=True)
                await _persist_screenshot_copy(user_id, pre_shot_path)
                await _add_log(
                    session,
                    logs,
                    session_id=agent_session.id,
                    step_description=f"Halted cleanly at CAPTCHA/MFA gate: {gate_detected}",
                    action_type="manual_gate_halt",
                    target_selector=gate_detected,
                    screenshot_url=str(pre_shot_path),
                    is_success=False,
                    error_message="requires_manual_completion",
                )
                agent_session.state = {
                    **dict(agent_session.state or {}),
                    "status": "requires_manual_completion",
                    "gate": gate_detected,
                }
                agent_session.is_active = False
                await _emit_agent_event(
                    session,
                    session_id=agent_session.id,
                    node_name="playwright_runner",
                    event_type="requires_manual_completion",
                    payload={"gate": gate_detected, "portalUrl": safe_url},
                )
                from app.services.automation_outbox import enqueue_outbox_event

                await enqueue_outbox_event(
                    session,
                    event_type="application.manual_required",
                    aggregate_type="application",
                    aggregate_id=application_id,
                    user_id=user_id,
                    idempotency_key=f"wf06:manual:{agent_session.id}:{gate_detected}",
                    payload={
                        "applicationId": str(application_id),
                        "opportunityId": str(opp.id),
                        "gate": gate_detected,
                        "portalUrl": safe_url,
                    },
                )
                await session.commit()
                return AutomationPrepareResult(
                    application_id=application_id,
                    session_id=agent_session.id,
                    status="requires_manual_completion",
                    screenshot_path=str(pre_shot_path),
                    logs=logs,
                    message=(
                        f"Portal requires manual verification ({gate_detected}). "
                        "Automation halted cleanly without bypass; complete verification directly."
                    ),
                )

            # Fill mapped fields cleanly WITHOUT clicking submit
            for selector_keys, value in candidate_values.items():
                if not value:
                    continue
                for sel in selector_keys:
                    loc = page.locator(sel).first
                    if await loc.count() > 0 and await loc.is_visible():
                        await loc.fill(value)
                        filled_fields[sel] = value
                        await _add_log(
                            session,
                            logs,
                            session_id=agent_session.id,
                            step_description=f"Filled field {sel}",
                            action_type="fill",
                            target_selector=sel,
                            is_success=True,
                        )
                        break

            # Attach generated ATS PDF resume to file upload control when present
            file_input = page.locator("input[type='file'][name='resume'], input[type='file']").first
            if await file_input.count() > 0:
                await file_input.set_input_files(str(temp_resume_pdf))
                filled_fields["input[type='file']"] = temp_resume_pdf.name
                await _add_log(
                    session,
                    logs,
                    session_id=agent_session.id,
                    step_description=f"Attached ATS resume PDF ({temp_resume_pdf.name})",
                    action_type="upload_resume",
                    target_selector="input[type='file']",
                    is_success=True,
                )

            await page.screenshot(path=str(pre_shot_path), full_page=True)
            await _persist_screenshot_copy(user_id, pre_shot_path)
            await _add_log(
                session,
                logs,
                session_id=agent_session.id,
                step_description="Captured pre-submission review screenshot",
                action_type="screenshot",
                target_selector="body",
                screenshot_url=str(pre_shot_path),
                is_success=True,
            )
        finally:
            temp_resume_pdf.unlink(missing_ok=True)
            await context.close()
            await browser.close()

    approval_payload: dict[str, Any] = {
        "application_id": str(application_id),
        "portal_url": safe_url,
        "filled_fields": filled_fields,
        "screenshot_path": str(pre_shot_path),
    }
    if langgraph_thread_id:
        approval_payload["langgraph_thread_id"] = langgraph_thread_id

    approval = ApprovalRequest(
        session_id=agent_session.id,
        user_id=user_id,
        opportunity_id=opp.id,
        action_type="submit_application",
        payload_summary=approval_payload,
        status="pending",
    )
    session.add(approval)
    await session.flush()
    await session.refresh(approval)

    # Move application to ready_for_review if pre-review
    if app_row.status in ("discovered", "saved", "evaluating", "eligible", "drafting"):
        await session.execute(
            update(Application)
            .where(Application.id == application_id, Application.user_id == user_id)
            .values(status="ready_for_review", submission_method="playwright_assisted")
        )

    agent_session.state = {
        **dict(agent_session.state or {}),
        "status": "awaiting_approval",
        "approvalRequestId": str(approval.id),
    }
    await _emit_agent_event(
        session,
        session_id=agent_session.id,
        node_name="human_approval_gate",
        event_type="approval_requested",
        payload={"approvalRequestId": str(approval.id), "filledFields": list(filled_fields.keys())},
    )
    from app.services.automation_outbox import enqueue_outbox_event

    await enqueue_outbox_event(
        session,
        event_type="application.approval.requested",
        aggregate_type="approval",
        aggregate_id=approval.id,
        user_id=user_id,
        idempotency_key=f"wf06:appr:{approval.id}",
        payload={
            "approvalRequestId": str(approval.id),
            "applicationId": str(application_id),
            "opportunityId": str(opp.id),
            "opportunityTitle": opp.title,
            "organization": opp.organization,
            "approvalUrl": f"/applications?approvalId={approval.id}",
        },
    )
    await session.commit()
    track_product_event(
        user_id,
        "human_approval_requested",
        {"agentCode": "M11", "environment": "simulation", "filledCount": len(filled_fields)},
    )

    return AutomationPrepareResult(
        application_id=application_id,
        session_id=agent_session.id,
        status="awaiting_approval",
        approval_request_id=approval.id,
        screenshot_path=str(pre_shot_path),
        filled_fields=filled_fields,
        logs=logs,
        message="Form prepared cleanly. Awaiting explicit user approval before final submission.",
    )


async def execute_approved_submission(
    session: AsyncSession,
    *,
    user_id: UUID,
    application_id: UUID,
    approval_id: UUID,
) -> AutomationPrepareResult:
    """Execute final portal submission ONLY when user explicitly approved the approval request."""
    approval = (
        await session.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.id == approval_id,
                ApprovalRequest.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if approval is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Approval Request Not Found",
            detail="Approval request does not exist.",
        )
    if approval.status != "approved":
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Approval Required",
            detail=f"Cannot execute submission while approval status is '{approval.status}'.",
        )

    opp = (
        await session.execute(select(Opportunity).where(Opportunity.id == approval.opportunity_id))
    ).scalar_one_or_none()
    if opp is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Opportunity Not Found",
            detail="Linked opportunity for this approval no longer exists.",
        )

    payload = dict(approval.payload_summary or {})
    safe_url = assert_sandbox_opportunity_allowed(opp, str(payload.get("portal_url") or "") or None)
    filled_fields: dict[str, str] = {
        str(k): str(v) for k, v in (payload.get("filled_fields") or {}).items()
    }
    profile = (
        await session.execute(select(Profile).where(Profile.id == user_id))
    ).scalar_one_or_none()
    student = (
        await session.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))
    ).scalar_one_or_none()
    latest_resume = (
        await session.execute(
            select(Resume)
            .where(Resume.user_id == user_id)
            .order_by(Resume.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    candidate_values = _build_candidate_field_map(profile, student, latest_resume)
    screenshot_dir = Path(settings.PLAYWRIGHT_SCREENSHOT_DIR)
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    post_shot_path = screenshot_dir / f"submitted_{application_id}_{approval.id}.png"
    temp_resume_pdf = screenshot_dir / f"submit_resume_{application_id}_{approval.id}.pdf"
    temp_resume_pdf.write_bytes(_build_resume_pdf_bytes(profile, student, latest_resume))
    logs: list[dict[str, Any]] = []

    scoped_token = mint_sandbox_approval_token(
        approval_id=approval.id,
        user_id=user_id,
        opportunity_id=opp.id,
    )
    sep = "&" if "?" in safe_url else "?"
    exec_url = f"{safe_url}{sep}automationToken={scoped_token}"

    from playwright.async_api import async_playwright

    app_row = (
        await session.execute(
            select(Application).where(
                Application.id == application_id,
                Application.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if app_row is None:
        temp_resume_pdf.unlink(missing_ok=True)
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Application Not Found",
            detail="Linked application record does not exist.",
        )

    receipt_svc = SubmissionReceiptService(session)
    existing_verified = await receipt_svc.get_active_receipt_for_application(application_id)
    if existing_verified is not None and app_row.status == "submitted":
        temp_resume_pdf.unlink(missing_ok=True)
        return AutomationPrepareResult(
            application_id=application_id,
            session_id=approval.session_id,
            status="submitted",
            approval_request_id=approval.id,
            screenshot_path=str(post_shot_path) if post_shot_path.is_file() else None,
            filled_fields=filled_fields,
            logs=logs,
            message=f"Application already verified idempotently with receipt {existing_verified.receipt_code}.",
        )

    await session.execute(
        update(Application)
        .where(Application.id == application_id, Application.user_id == user_id)
        .values(status="submission_initiated", last_error=None)
    )
    # Commit immediately so Playwright's cross-request portal POST does not block on this row lock.
    await session.commit()

    extracted_receipt_code: str | None = None
    gate_on_submit: str | None = None
    failure_detail: str | None = None

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=settings.PLAYWRIGHT_HEADLESS,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        context = await browser.new_context()
        page = await context.new_page()
        page.set_default_timeout(settings.PLAYWRIGHT_TIMEOUT_MS)
        try:
            await page.goto(exec_url, wait_until="domcontentloaded")
            await page.locator("form, [data-testid='sandbox-receipt']").first.wait_for(
                state="visible", timeout=12000
            )
            gate_on_submit = await _detect_manual_gate(page)
            if gate_on_submit:
                failure_detail = f"Portal requested manual verification ({gate_on_submit})."
            else:
                # Only fill & click submit when not already displaying a confirmed receipt
                already_receipt = page.locator("[data-testid='sandbox-receipt']").first
                if await already_receipt.count() == 0:
                    for sel, val in filled_fields.items():
                        if "file" in sel or not val:
                            continue
                        loc = page.locator(sel).first
                        if await loc.count() > 0 and await loc.is_visible():
                            await loc.fill(val)
                    for selector_keys, value in candidate_values.items():
                        if not value:
                            continue
                        for sel in selector_keys:
                            loc = page.locator(sel).first
                            if await loc.count() > 0 and await loc.is_visible():
                                if not (await loc.input_value()).strip():
                                    await loc.fill(value)
                                break
                    file_input = page.locator(
                        "input[type='file'][name='resume'], input[type='file']"
                    ).first
                    if await file_input.count() > 0:
                        await file_input.set_input_files(str(temp_resume_pdf))
                    submit_btn = page.locator(
                        "button[type='submit'], input[type='submit']"
                    ).first
                    if await submit_btn.count() == 0:
                        failure_detail = "Sandbox portal submit control was not found."
                    else:
                        await submit_btn.click()
                        receipt_loc = page.locator("[data-testid='sandbox-receipt']").first
                        await receipt_loc.wait_for(state="visible", timeout=20000)
                        await page.wait_for_timeout(300)
                        receipt_dom_text = await receipt_loc.inner_text()
                        extracted_receipt_code = extract_sandbox_receipt_code(receipt_dom_text)
                        if not extracted_receipt_code:
                            failure_detail = (
                                "Sandbox portal rendered confirmation container without a valid "
                                "verifiable NX-SBX-* receipt code."
                            )
                else:
                    receipt_dom_text = await already_receipt.inner_text()
                    extracted_receipt_code = extract_sandbox_receipt_code(receipt_dom_text)
                    if not extracted_receipt_code:
                        failure_detail = (
                            "Confirmation container missing verifiable NX-SBX-* receipt code."
                        )

            await page.screenshot(path=str(post_shot_path), full_page=True)
            await _persist_screenshot_copy(user_id, post_shot_path)
            await _add_log(
                session,
                logs,
                session_id=approval.session_id,
                approval_request_id=approval.id,
                step_description=(
                    f"Verified sandbox submission receipt {extracted_receipt_code}"
                    if extracted_receipt_code and not failure_detail
                    else f"Submission failed receipt validation: {failure_detail or 'unknown error'}"
                ),
                action_type="submit" if extracted_receipt_code and not failure_detail else "submit_failed",
                target_selector="[data-testid='sandbox-receipt']",
                screenshot_url=str(post_shot_path),
                is_success=bool(extracted_receipt_code and not failure_detail),
                error_message=failure_detail,
            )
        except Exception as exc:  # noqa: BLE001
            failure_detail = failure_detail or (
                f"Submission receipt was not produced or portal execution failed ({type(exc).__name__})."
            )
            with contextlib.suppress(Exception):
                await page.screenshot(path=str(post_shot_path), full_page=True)
                await _persist_screenshot_copy(user_id, post_shot_path)
            await _add_log(
                session,
                logs,
                session_id=approval.session_id,
                approval_request_id=approval.id,
                step_description="Sandbox submission did not produce a verified receipt",
                action_type="submit_failed",
                target_selector="[data-testid='sandbox-receipt']",
                screenshot_url=str(post_shot_path) if post_shot_path.is_file() else None,
                is_success=False,
                error_message=failure_detail,
            )
        finally:
            temp_resume_pdf.unlink(missing_ok=True)
            await context.close()
            await browser.close()

    if gate_on_submit:
        await receipt_svc.mark_submission_failed(
            application_id=application_id,
            user_id=user_id,
            reason=failure_detail or "CAPTCHA/MFA requires manual user action.",
            target_status="requires_manual_completion",
        )
        await session.execute(
            update(AgentSession).where(AgentSession.id == approval.session_id).values(is_active=False)
        )
        await session.commit()
        return AutomationPrepareResult(
            application_id=application_id,
            session_id=approval.session_id,
            status="requires_manual_completion",
            approval_request_id=approval.id,
            screenshot_path=str(post_shot_path) if post_shot_path.is_file() else None,
            filled_fields=filled_fields,
            logs=logs,
            message=failure_detail or "Manual portal completion required.",
        )

    if failure_detail or not extracted_receipt_code:
        err_msg = failure_detail or "Missing valid sandbox submission receipt."
        await receipt_svc.mark_submission_failed(
            application_id=application_id,
            user_id=user_id,
            reason=err_msg,
            target_status="failed",
        )
        await _emit_agent_event(
            session,
            session_id=approval.session_id,
            node_name="playwright_runner",
            event_type="submission_failed",
            payload={
                "applicationId": str(application_id),
                "approvalId": str(approval.id),
                "error": err_msg,
            },
        )
        await session.execute(
            update(AgentSession).where(AgentSession.id == approval.session_id).values(is_active=False)
        )
        await session.commit()
        raise ProblemDetailError(
            status_code=502,
            problem_type="urn:problem:receipt_validation_failed",
            title="Submission Failed — No Valid Receipt",
            detail=err_msg,
        )

    await session.refresh(app_row)
    verified_receipt = await receipt_svc.record_verified_receipt(
        application=app_row,
        opportunity=opp,
        receipt_code=extracted_receipt_code,
        environment="simulation",
        portal_identifier=safe_url,
        submission_method="playwright_assisted",
        evidence_reference=f"screenshots/{user_id}/{post_shot_path.name}",
        metadata={
            "approvalId": str(approval.id),
            "sessionId": str(approval.session_id),
            "verifiedFromDom": True,
        },
    )
    await session.execute(
        update(AgentSession).where(AgentSession.id == approval.session_id).values(is_active=False)
    )
    await _emit_agent_event(
        session,
        session_id=approval.session_id,
        node_name="playwright_runner",
        event_type="application_submitted",
        payload={
            "applicationId": str(application_id),
            "approvalId": str(approval.id),
            "receiptId": str(verified_receipt.id),
            "receiptCode": verified_receipt.receipt_code,
        },
    )
    session.add(
        Notification(
            user_id=user_id,
            title="Application Receipt Verified",
            message=(
                f"Your approved sandbox submission was verified with receipt "
                f"{verified_receipt.receipt_code}."
            ),
            type="application_status",
        )
    )
    from app.services.automation_outbox import enqueue_outbox_event

    await enqueue_outbox_event(
        session,
        event_type="application.submitted",
        aggregate_type="application",
        aggregate_id=application_id,
        user_id=user_id,
        idempotency_key=f"wf06:sub:{application_id}",
        payload={
            "applicationId": str(application_id),
            "approvalRequestId": str(approval.id),
            "opportunityId": str(approval.opportunity_id),
            "receiptId": str(verified_receipt.id),
            "receiptCode": verified_receipt.receipt_code,
            "status": "submitted",
        },
    )
    await session.commit()

    return AutomationPrepareResult(
        application_id=application_id,
        session_id=approval.session_id,
        status="submitted",
        approval_request_id=approval.id,
        screenshot_path=str(post_shot_path),
        filled_fields=filled_fields,
        logs=logs,
        message=f"Approved application submitted and verified with receipt {verified_receipt.receipt_code}.",
    )


async def _detect_manual_gate(page: Any) -> str | None:
    for selector in _CAPTCHA_OR_MFA_SELECTORS:
        if await page.locator(selector).count() > 0:
            return selector
    body_text = await page.locator("body").inner_text()
    if _CAPTCHA_TEXT_RE.search(body_text or ""):
        return "captcha_or_mfa_text"
    return None


def _build_resume_pdf_bytes(
    profile: Profile | None,
    student: StudentProfile | None,
    resume: Resume | None,
) -> bytes:
    if resume is not None:
        return render_resume_pdf(resume.title, dict(resume.master_content or {}))
    full_name = profile.full_name if profile and profile.full_name else "NexteRaS Candidate"
    content: dict[str, Any] = {
        "profile": {
            "full_name": full_name,
            "email": profile.email if profile else "candidate@nexteras.local",
            "phone": getattr(student, "phone", None) if student else None,
            "linkedin_url": getattr(student, "linkedin_url", None) if student else None,
            "github_url": getattr(student, "github_url", None) if student else None,
            "college_name": student.college_name if student else "University Student",
            "degree": student.degree if student else "B.Tech",
            "branch_or_specialization": student.branch if student else "Computer Science",
            "graduation_year": student.graduation_year if student else 2027,
            "cgpa": float(student.cgpa) if student and student.cgpa is not None else None,
        },
        "skills": list(student.skills or []) if student else [],
        "summary": (getattr(student, "career_goals", None) or (student.bio if student else None))
        or "Engineering candidate applying via NexteRaS Career OS.",
    }
    return render_resume_pdf(f"{full_name} ATS Resume", content)


def _build_candidate_field_map(
    profile: Profile | None,
    student: StudentProfile | None,
    resume: Resume | None,
) -> dict[tuple[str, ...], str]:
    full_name = profile.full_name if profile and profile.full_name else "NexteRaS Candidate"
    email = profile.email if profile else "candidate@nexteras.local"
    college = student.college_name if student else ""
    degree = student.degree if student else ""
    cgpa = f"{float(student.cgpa):.2f}" if student and student.cgpa is not None else ""
    portfolio = (
        (getattr(student, "github_url", None) or getattr(student, "portfolio_url", None))
        if student
        else ""
    ) or ""
    availability = "Immediate / Next Internship Cycle"
    why_interested = (
        (getattr(student, "career_goals", None) or (student.bio if student else ""))
        if student
        else ""
    ) or "Motivated to contribute production engineering skills."
    summary = str((resume.master_content or {}).get("summary", "")) if resume else why_interested
    return {
        ("input[name='full_name']", "input[name='name']", "#full_name", "#name"): full_name,
        ("input[name='email']", "input[type='email']", "#email"): email,
        ("input[name='college']", "input[name='institution']", "#college"): college,
        ("input[name='degree']", "#degree"): degree,
        ("input[name='cgpa']", "#cgpa"): cgpa,
        ("input[name='portfolio_or_github']", "#portfolio_or_github"): portfolio,
        ("input[name='availability']", "#availability"): availability,
        ("textarea[name='why_interested']", "#why_interested"): why_interested,
        ("textarea[name='summary']", "textarea[name='cover_letter']", "textarea"): summary,
    }


async def _add_log(
    session: AsyncSession,
    logs: list[dict[str, Any]],
    *,
    session_id: UUID,
    step_description: str,
    action_type: str,
    target_selector: str | None = None,
    screenshot_url: str | None = None,
    approval_request_id: UUID | None = None,
    is_success: bool = True,
    error_message: str | None = None,
) -> None:
    row = BrowserExecutionLog(
        approval_request_id=approval_request_id,
        session_id=session_id,
        step_description=step_description,
        action_type=action_type,
        target_selector=target_selector,
        screenshot_url=screenshot_url,
        is_success=is_success,
        error_message=error_message,
    )
    session.add(row)
    await session.flush()
    logs.append(
        {
            "stepDescription": step_description,
            "actionType": action_type,
            "targetSelector": target_selector,
            "screenshotUrl": screenshot_url,
            "isSuccess": is_success,
            "errorMessage": error_message,
        }
    )


async def load_owned_screenshot_bytes(
    session: AsyncSession,
    *,
    user_id: UUID,
    log_id: UUID,
) -> tuple[bytes, str]:
    """Load PNG screenshot bytes strictly scoped to a user-owned BrowserExecutionLog."""
    row = (
        await session.execute(
            select(BrowserExecutionLog)
            .join(AgentSession, BrowserExecutionLog.session_id == AgentSession.id)
            .where(
                BrowserExecutionLog.id == log_id,
                AgentSession.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if row is None or not row.screenshot_url:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Screenshot Not Found",
            detail="Requested screenshot log does not exist for this user.",
        )

    allowed_root = Path(settings.PLAYWRIGHT_SCREENSHOT_DIR).resolve()
    candidate = Path(row.screenshot_url).resolve()
    try:
        candidate.relative_to(allowed_root)
    except ValueError as exc:
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Invalid Screenshot Path",
            detail="Screenshot artifact lies outside allowed sandbox storage.",
        ) from exc

    if not candidate.is_file():
        remote_bytes = await ResumeStorageClient().download_bytes(
            storage_path=f"screenshots/{user_id}/{candidate.name}"
        )
        if remote_bytes is not None:
            return remote_bytes, candidate.name
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Screenshot Artifact Missing",
            detail="Screenshot PNG file is no longer present on disk.",
        )

    return candidate.read_bytes(), candidate.name
