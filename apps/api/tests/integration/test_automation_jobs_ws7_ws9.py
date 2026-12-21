"""Unit and live-browser sandbox tests for WS7 ARQ jobs, WS9 Playwright runner, and agent contracts."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.agents.contracts import AgentStateEnvelope, build_postgres_checkpoint_config
from app.automation.playwright_runner import (
    execute_approved_submission,
    prepare_application_automation,
)
from app.core.errors import ProblemDetailError
from app.db.session import DatabaseManager, check_db_health
from app.models.entities import (
    Application,
    ApprovalRequest,
    Opportunity,
    Profile,
    Resume,
    StudentProfile,
)
from app.tasks.jobs import aggregate_analytics_metrics


def _start_sandbox_portal_server() -> tuple[HTTPServer, str]:
    submitted_payloads: list[str] = []

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802
            if self.path.startswith("/sandbox/captcha-portal"):
                html = (
                    "<html><body><h1>Security Gate</h1>"
                    "<p>Please verify you are human before continuing.</p>"
                    "<div class='g-recaptcha'></div>"
                    "<form><input name='full_name' /><button type='submit'>Apply</button></form>"
                    "</body></html>"
                )
            elif self.path.startswith("/sandbox/submitted"):
                html = (
                    "<html><body>"
                    "<h1>Application Confirmed</h1>"
                    "<div data-testid='sandbox-receipt'>Confirmation Receipt: NX-SBX-TEST0001</div>"
                    "</body></html>"
                )
            elif self.path.startswith("/sandbox/no-receipt"):
                html = (
                    "<html><body><h1>Broken Portal</h1>"
                    "<form action='/sandbox/silent-fail' method='get'>"
                    "<input name='full_name' /><button type='submit'>Submit</button>"
                    "</form></body></html>"
                )
            elif self.path.startswith("/sandbox/silent-fail"):
                html = "<html><body><p>Form closed without confirmation receipt.</p></body></html>"
            else:
                html = (
                    "<html><body><h1>Intern Portal</h1>"
                    "<form action='/sandbox/submitted' method='get'>"
                    "<input name='full_name' /><input name='email' type='email' />"
                    "<input name='college' /><input name='cgpa' />"
                    "<textarea name='summary'></textarea>"
                    "<button type='submit'>Submit Application</button>"
                    "</form></body></html>"
                )
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(html.encode("utf-8"))

    server = HTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    _ = submitted_payloads
    return server, f"http://127.0.0.1:{port}"


def test_agent_checkpoint_contract_and_envelope() -> None:
    cfg = build_postgres_checkpoint_config()
    assert cfg.conn_uri.startswith("postgresql://")
    assert "submit_application" in cfg.interrupt_before_nodes
    env = AgentStateEnvelope(
        session_id=uuid4(),
        user_id=uuid4(),
        agent_type="application_orchestrator",
        current_stage="awaiting_human_approval",
    )
    assert env.current_stage == "awaiting_human_approval"


@pytest.mark.asyncio
async def test_playwright_sandbox_prepare_halt_captcha_and_approved_submit_live() -> None:
    db = DatabaseManager()
    if not await db.health_check(timeout_seconds=15.0):
        await db.dispose()
        pytest.skip("Live PostgreSQL instance unavailable for WS7/WS9 automation integration test")

    from playwright.async_api import async_playwright

    # Skip gracefully only if browser binary isn't installed in this host image
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(headless=True)
            await b.close()
    except Exception as exc:
        await db.dispose()
        pytest.skip(f"Playwright Chromium unavailable: {exc}")

    server, base_url = _start_sandbox_portal_server()
    user_id = uuid4()
    opp_id = uuid4()
    app_id = uuid4()
    no_receipt_opp_id = uuid4()
    no_receipt_app_id = uuid4()

    try:
        async with db.session_factory() as session:
            await session.execute(
                text("INSERT INTO auth.users (id, email) VALUES (:uid, :email)"),
                {"uid": str(user_id), "email": f"playwright-{user_id.hex[:8]}@iitb.ac.in"},
            )
            prof = await session.get(Profile, user_id)
            if prof is not None:
                prof.full_name = "Aarav Sharma"
            session.add(
                StudentProfile(
                    user_id=user_id,
                    college_name="IIT Bombay",
                    degree="B.Tech",
                    branch="CSE",
                    graduation_year=2027,
                    cgpa=9.12,
                )
            )
            session.add(
                Resume(
                    user_id=user_id,
                    title="Master SWE Resume",
                    master_content={"summary": "FastAPI & PyTorch builder.", "skills": ["Python"]},
                )
            )
            session.add(
                Opportunity(
                    id=opp_id,
                    title="Sandbox Internship",
                    organization="Sandbox Corp",
                    location="Bangalore",
                    description="Playwright sandbox test role.",
                    type="internship",
                    source_url=f"{base_url}/sandbox/apply",
                    source_provider="simulation_sandbox",
                    opportunity_environment="simulation",
                    is_simulated=True,
                    source_type="simulation_sandbox",
                    application_execution_mode="sandbox_autonomous",
                    is_active=True,
                )
            )
            real_opp_id = uuid4()
            real_app_id = uuid4()
            session.add(
                Opportunity(
                    id=real_opp_id,
                    title="External Real Corp Intern",
                    organization="External Real Corp",
                    location="Bengaluru",
                    description="External real employer opportunity.",
                    type="internship",
                    source_url="https://careers.example.com/jobs/123",
                    source_provider="olostep",
                    opportunity_environment="real",
                    is_simulated=False,
                    source_type="external_web",
                    application_execution_mode="external_manual",
                    is_active=True,
                )
            )
            await session.flush()
            session.add(
                Application(
                    id=app_id,
                    user_id=user_id,
                    opportunity_id=opp_id,
                    status="drafting",
                )
            )
            session.add(
                Application(
                    id=real_app_id,
                    user_id=user_id,
                    opportunity_id=real_opp_id,
                    status="drafting",
                )
            )
            await session.commit()

        # 0. Autonomous Playwright MUST fail 403 on real-world Environment A opportunities
        async with db.session_factory() as session:
            with pytest.raises(ProblemDetailError) as exc_real:
                await prepare_application_automation(
                    session,
                    user_id=user_id,
                    application_id=real_app_id,
                )
            assert exc_real.value.status_code == 403

        # 1. Prepare automation: fills form, captures screenshot, STOPS at awaiting_approval
        async with db.session_factory() as session:
            prep = await prepare_application_automation(
                session,
                user_id=user_id,
                application_id=app_id,
                portal_url=f"{base_url}/sandbox/apply",
            )
            assert prep.status == "awaiting_approval"
            assert prep.approval_request_id is not None
            assert prep.screenshot_path and Path(prep.screenshot_path).exists()
            assert prep.filled_fields.get("input[name='full_name']") == "Aarav Sharma"

        # 2. Executing before explicit approval MUST fail 403
        async with db.session_factory() as session:
            with pytest.raises(ProblemDetailError) as exc_unapproved:
                await execute_approved_submission(
                    session,
                    user_id=user_id,
                    application_id=app_id,
                    approval_id=prep.approval_request_id,
                )
            assert exc_unapproved.value.status_code == 403

        # 3. Approve request and execute submission
        async with db.session_factory() as session:
            approval = await session.get(ApprovalRequest, prep.approval_request_id)
            assert approval is not None
            approval.status = "approved"
            await session.commit()

            submitted = await execute_approved_submission(
                session,
                user_id=user_id,
                application_id=app_id,
                approval_id=prep.approval_request_id,
            )
            assert submitted.status == "submitted"
            assert submitted.screenshot_path and Path(submitted.screenshot_path).exists()

        # 4. CAPTCHA portal must NEVER bypass -> halts cleanly as requires_manual_completion
        async with db.session_factory() as session:
            halted = await prepare_application_automation(
                session,
                user_id=user_id,
                application_id=app_id,
                portal_url=f"{base_url}/sandbox/captcha-portal",
            )
            assert halted.status == "requires_manual_completion"
            assert halted.approval_request_id is None

        # 4b. Portal missing [data-testid='sandbox-receipt'] MUST fail 502 and NEVER become submitted
        async with db.session_factory() as session:
            session.add(
                Opportunity(
                    id=no_receipt_opp_id,
                    title="No Receipt Sandbox Internship",
                    organization="Broken Portal Corp",
                    location="Bengaluru",
                    description="Sandbox portal omitting confirmation receipt.",
                    type="internship",
                    source_url=f"{base_url}/sandbox/no-receipt",
                    source_provider="simulation_sandbox",
                    opportunity_environment="simulation",
                    is_simulated=True,
                    source_type="simulation_sandbox",
                    application_execution_mode="sandbox_autonomous",
                    is_active=True,
                )
            )
            await session.flush()
            session.add(
                Application(
                    id=no_receipt_app_id,
                    user_id=user_id,
                    opportunity_id=no_receipt_opp_id,
                    status="drafting",
                )
            )
            await session.commit()

            prep_bad = await prepare_application_automation(
                session,
                user_id=user_id,
                application_id=no_receipt_app_id,
                portal_url=f"{base_url}/sandbox/no-receipt",
            )
            assert prep_bad.status == "awaiting_approval"
            assert prep_bad.approval_request_id is not None

            bad_approval = await session.get(ApprovalRequest, prep_bad.approval_request_id)
            assert bad_approval is not None
            bad_approval.status = "approved"
            await session.commit()

            with pytest.raises(ProblemDetailError) as exc_no_receipt:
                await execute_approved_submission(
                    session,
                    user_id=user_id,
                    application_id=no_receipt_app_id,
                    approval_id=prep_bad.approval_request_id,
                )
            assert exc_no_receipt.value.status_code == 502

            session.expire_all()
            bad_app = await session.get(Application, no_receipt_app_id)
            assert bad_app is not None
            assert bad_app.status == "failed"
            assert bad_app.receipt_id is None
            assert bad_app.last_error is not None

        # 5. ARQ domain analytics aggregator executes cleanly against live DB
        agg = await aggregate_analytics_metrics({"session_factory": db.session_factory})
        assert agg["status"] == "aggregated"
        assert agg["total_users"] >= 1
    finally:
        async with db.session_factory() as session:
            for cleanup_id in (opp_id, real_opp_id, no_receipt_opp_id):
                opp_obj = await session.get(Opportunity, cleanup_id)
                if opp_obj is not None:
                    await session.delete(opp_obj)
            await session.execute(
                text("DELETE FROM auth.users WHERE id = CAST(:uid AS uuid)"),
                {"uid": str(user_id)},
            )
            await session.commit()
        await db.dispose()
        server.shutdown()
