"""Static schema, security, M11 boundary, and secret-hygiene tests for n8n workflow exports."""

from __future__ import annotations

import json
import re
from pathlib import Path

WORKFLOWS_DIR = Path(__file__).resolve().parents[4] / "infra" / "n8n" / "workflows"

EXPECTED_WORKFLOWS = {
    "WF-00a_Shared_HMAC_Router.json",
    "WF-00b_Resend_Notification_Dispatcher.json",
    "WF-01_Smart_Registration_And_Welcome.json",
    "WF-02_Career_Passport_Assistant.json",
    "WF-03a_Opportunity_Discovery_Sync.json",
    "WF-03b_Dead_Link_And_Expiration_Sweep.json",
    "WF-04_Personalized_Matching_And_Alerts.json",
    "WF-05_Resume_Processing_Coordinator.json",
    "WF-06a_Application_Approval_M11_Gate.json",
    "WF-06b_Post_Application_FollowUp_Tracker.json",
    "WF-07_Deadline_Watchtower_And_Reminders.json",
    "WF-08_Interview_Prep_And_Calendar.json",
    "WF-09a_Weekly_Career_Intelligence_Digest.json",
    "WF-09b_University_And_Voice_Recap.json",
    "WF-10_Platform_Ops_And_Recovery.json",
}

FORBIDDEN_SECRET_PATTERNS = [
    re.compile(r"SUPABASE_SERVICE_ROLE_KEY", re.IGNORECASE),
    re.compile(r"SUPABASE_JWT_SECRET", re.IGNORECASE),
    re.compile(r"sntry[a-z]?_[A-Za-z0-9_-]{12,}"),
    re.compile(r"phc_[A-Za-z0-9]{20,}"),
    re.compile(r"\bre_[A-Za-z0-9_]{16,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
    re.compile(r"sb_secret_[A-Za-z0-9_-]{12,}"),
    re.compile(r"postgresql(?:\+\w+)?://[^$\s\"']{10,}"),
]

FORBIDDEN_M11_URL_PATHS = (
    "/execute-approved",
    "/prepare-automation",
    "/approvals/",
    "/decision",
    "/users/me/role-request",
)


def test_all_expected_n8n_workflow_exports_exist_and_parse() -> None:
    files = {p.name: p for p in WORKFLOWS_DIR.glob("*.json")}
    assert EXPECTED_WORKFLOWS.issubset(files.keys())

    for fname in EXPECTED_WORKFLOWS:
        raw = files[fname].read_text(encoding="utf-8")
        data = json.loads(raw)
        assert isinstance(data.get("name"), str) and data["name"].startswith("NexteRaS WF-")
        assert isinstance(data.get("nodes"), list) and len(data["nodes"]) >= 3
        assert isinstance(data.get("connections"), dict)
        assert data.get("active") is False
        assert data.get("meta", {}).get("sanitizedExport") is True

        settings = data.get("settings") or {}
        if fname == "WF-10_Platform_Ops_And_Recovery.json":
            assert settings.get("errorWorkflow") is None
        else:
            assert settings.get("errorWorkflow") == "WF-10_Platform_Ops_And_Recovery"


def test_workflows_contain_zero_secrets_and_no_m11_bypass_urls() -> None:
    for path in sorted(WORKFLOWS_DIR.glob("*.json")):
        raw = path.read_text(encoding="utf-8")
        for pat in FORBIDDEN_SECRET_PATTERNS:
            assert not pat.search(raw), (
                f"Forbidden secret pattern {pat.pattern} found in {path.name}"
            )

        data = json.loads(raw)
        for node in data.get("nodes", []):
            params = node.get("parameters") or {}
            url = str(params.get("url") or "")
            for bad_url in FORBIDDEN_M11_URL_PATHS:
                assert bad_url not in url, f"Forbidden M11/privileged URL {bad_url} in {path.name}"

            if node.get("type") == "n8n-nodes-base.httpRequest":
                headers = (params.get("headerParameters") or {}).get("parameters") or []
                for h in headers:
                    if str(h.get("name", "")).lower() == "authorization":
                        val = str(h.get("value", ""))
                        assert "$vars." in val or "$credentials" in val, (
                            f"Plaintext Authorization header in {path.name}: {val}"
                        )


def test_security_controls_inside_router_dispatcher_and_discovery_workflows() -> None:
    router = json.loads(
        (WORKFLOWS_DIR / "WF-00a_Shared_HMAC_Router.json").read_text(encoding="utf-8")
    )
    verify_code = next(n["parameters"]["jsCode"] for n in router["nodes"] if "HMAC" in n["name"])
    assert "x-nexteras-signature" in verify_code
    assert "x-nexteras-timestamp" in verify_code
    assert "300" in verify_code
    assert "timingSafeEqual" in verify_code
    assert "WEBHOOK_HMAC_PREVIOUS_SECRET" in verify_code

    dispatcher = json.loads(
        (WORKFLOWS_DIR / "WF-00b_Resend_Notification_Dispatcher.json").read_text(encoding="utf-8")
    )
    raw_disp = json.dumps(dispatcher)
    assert "List-Unsubscribe" in raw_disp
    assert "List-Unsubscribe=One-Click" in raw_disp
    assert "httpBearerAuth" in raw_disp

    discovery = json.loads(
        (WORKFLOWS_DIR / "WF-03a_Opportunity_Discovery_Sync.json").read_text(encoding="utf-8")
    )
    raw_disc = json.dumps(discovery)
    assert "<untrusted_opportunity_description>" in raw_disc
    assert "/api/v1/internal/opportunities/ingest-batch" in raw_disc

    m11_wf = json.loads(
        (WORKFLOWS_DIR / "WF-06a_Application_Approval_M11_Gate.json").read_text(encoding="utf-8")
    )
    assert "HUMAN_APPROVAL_REQUIRED_NO_BYPASS" in json.dumps(m11_wf)

    for path in sorted(WORKFLOWS_DIR.glob("*.json")):
        wf = json.loads(path.read_text(encoding="utf-8"))
        for node in wf.get("nodes", []):
            if node.get("type") == "n8n-nodes-base.executeWorkflowTrigger":
                assert node.get("parameters", {}).get("inputSource") == "passthrough", (
                    f"{path.name} executeWorkflowTrigger must set inputSource=passthrough"
                )
