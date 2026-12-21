"""Persistent voice session, AI conversation, and multilingual tool execution services."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ProblemDetailError
from app.integrations.gemini import GeminiClient
from app.models.entities import (
    Application,
    CareerPassport,
    Conversation,
    ConversationMessage,
    VoiceSession,
)
from app.repositories.profiles import ProfileRepository
from app.repositories.student_profiles import StudentProfileRepository
from app.repositories.voice_sessions import VoiceSessionRepository
from app.schemas.common import (
    AiChatRequest,
    AiChatResponse,
    ConversationDetailResponse,
    ConversationMessageResponse,
    ConversationSummaryResponse,
    OpportunityDiscoverRequest,
    VoiceSessionCreateRequest,
    VoiceSessionResponse,
)
from app.services.eligibility import EligibilityService
from app.services.opportunities import OpportunityService

logger = logging.getLogger("opportunity_os.voice.sessions")


class VoiceSessionService:
    """Business logic for public.voice_sessions enforcing strict user ownership."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = VoiceSessionRepository(session)
        self._profile_repo = ProfileRepository(session)

    async def create_session(
        self, user_id: UUID, payload: VoiceSessionCreateRequest
    ) -> VoiceSessionResponse:
        try:
            if await self._profile_repo.get_by_user_id(user_id) is None:
                raise ProblemDetailError(
                    status_code=404,
                    problem_type="urn:problem:not_found",
                    title="Profile Not Found",
                    detail="User profile must exist before recording a voice session.",
                )
            created = await self._repo.create_for_user(
                user_id,
                detected_language=payload.detected_language,
                audio_duration_seconds=payload.audio_duration_seconds,
                transcript=payload.transcript,
                status=payload.status,
            )
            from app.services.automation_outbox import enqueue_outbox_event

            await enqueue_outbox_event(
                self._session,
                event_type="voice_session.completed",
                aggregate_type="interview",
                aggregate_id=created.id,
                user_id=user_id,
                idempotency_key=f"wf_k:voice:{created.id}",
                payload={
                    "voiceSessionId": str(created.id),
                    "language": payload.detected_language,
                    "durationSeconds": float(payload.audio_duration_seconds),
                    "status": payload.status,
                },
            )
            await self._session.commit()
        except ProblemDetailError:
            raise
        except (SQLAlchemyError, OSError) as exc:
            await self._session.rollback()
            logger.warning("Database error while creating voice session.")
            raise ProblemDetailError(
                status_code=503,
                problem_type="urn:problem:service_unavailable",
                title="Service Unavailable",
                detail="Database is temporarily unavailable.",
            ) from exc
        return self._to_response(created)

    async def list_sessions(
        self, user_id: UUID, *, limit: int = 20, offset: int = 0
    ) -> list[VoiceSessionResponse]:
        records = await self._repo.list_for_user(user_id, limit=limit, offset=offset)
        return [self._to_response(r) for r in records]

    @staticmethod
    def _to_response(record: VoiceSession) -> VoiceSessionResponse:
        return VoiceSessionResponse(
            id=record.id,
            user_id=record.user_id,
            detected_language=record.detected_language or "en",
            audio_duration_seconds=record.audio_duration_seconds
            if record.audio_duration_seconds is not None
            else Decimal("0"),
            transcript=record.transcript,
            status=record.status or "completed",
            created_at=record.created_at,
        )


class ConversationService:
    """Orchestrates multilingual Gemini AI chat + live DB function calling + transcript persistence."""

    def __init__(self, session: AsyncSession, gemini_client: GeminiClient | None = None) -> None:
        self._session = session
        self._gemini = gemini_client or GeminiClient()

    async def chat(self, user_id: UUID, payload: AiChatRequest) -> AiChatResponse:
        conv: Conversation | None = None
        if payload.conversation_id is not None:
            conv = (
                await self._session.execute(
                    select(Conversation).where(
                        Conversation.id == payload.conversation_id,
                        Conversation.user_id == user_id,
                    )
                )
            ).scalar_one_or_none()
            if conv is None:
                raise ProblemDetailError(
                    status_code=404,
                    problem_type="urn:problem:not_found",
                    title="Conversation Not Found",
                    detail="Conversation was not found for this user.",
                )
        else:
            title = payload.message.strip()[:80] or "Career Consultation"
            conv = Conversation(user_id=user_id, title=title)
            self._session.add(conv)
            await self._session.flush()
            await self._session.refresh(conv)

        prior_rows = list(
            (
                await self._session.execute(
                    select(ConversationMessage)
                    .where(ConversationMessage.conversation_id == conv.id)
                    .order_by(ConversationMessage.created_at.asc())
                )
            )
            .scalars()
            .all()
        )
        history = [{"role": row.role, "content": row.content} for row in prior_rows]

        async def _execute_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
            return await execute_career_tool(self._session, user_id, name, args)

        result = await self._gemini.chat_with_tools(
            user_message=payload.message,
            history=history,
            language=payload.language,
            tool_executor=_execute_tool,
        )

        self._session.add(
            ConversationMessage(
                conversation_id=conv.id,
                role="user",
                content=payload.message,
                language=payload.language,
            )
        )
        self._session.add(
            ConversationMessage(
                conversation_id=conv.id,
                role="assistant",
                content=result.reply,
                language=payload.language,
            )
        )
        await self._session.commit()

        return AiChatResponse(
            conversation_id=conv.id,
            language=payload.language,
            reply=result.reply,
            provider=result.provider,
            model=result.model,
            tool_calls=result.tool_calls_executed,
        )

    async def list_conversations(
        self, user_id: UUID, limit: int = 20
    ) -> list[ConversationSummaryResponse]:
        rows = list(
            (
                await self._session.execute(
                    select(Conversation)
                    .where(Conversation.user_id == user_id)
                    .order_by(Conversation.created_at.desc())
                    .limit(max(1, min(limit, 50)))
                )
            )
            .scalars()
            .all()
        )
        return [
            ConversationSummaryResponse(
                id=row.id,
                title=row.title or "Career Consultation",
                created_at=row.created_at,
            )
            for row in rows
        ]

    async def get_conversation(
        self, user_id: UUID, conversation_id: UUID
    ) -> ConversationDetailResponse:
        conv = (
            await self._session.execute(
                select(Conversation).where(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if conv is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Conversation Not Found",
                detail="Conversation was not found for this user.",
            )
        msgs = list(
            (
                await self._session.execute(
                    select(ConversationMessage)
                    .where(ConversationMessage.conversation_id == conv.id)
                    .order_by(ConversationMessage.created_at.asc())
                )
            )
            .scalars()
            .all()
        )
        return ConversationDetailResponse(
            id=conv.id,
            title=conv.title or "Career Consultation",
            created_at=conv.created_at,
            messages=[
                ConversationMessageResponse(
                    id=m.id,
                    role=m.role,
                    content=m.content,
                    language=m.language or "en",
                    created_at=m.created_at,
                )
                for m in msgs
            ],
        )


async def execute_career_tool(
    session: AsyncSession,
    user_id: UUID,
    tool_name: str,
    args: dict[str, Any],
) -> dict[str, Any]:
    """Safely execute grounded Career OS database tools on behalf of Gemini Live / REST."""
    if tool_name == "search_opportunities":
        query = str(args.get("query") or "")
        opp_type = args.get("opportunity_type")
        limit = int(args.get("limit") or 5)
        page = await OpportunityService(session).discover(
            user_id,
            OpportunityDiscoverRequest(
                query=query if len(query) >= 2 else "internship",
                type=opp_type if isinstance(opp_type, str) else None,
                limit=max(1, min(limit, 10)),
            ),
        )
        return {
            "opportunities": [
                {
                    "id": str(item.id),
                    "title": item.title,
                    "organization": item.organization,
                    "type": item.type,
                    "location": item.location,
                    "matchScore": item.match_score,
                }
                for item in page.items
            ]
        }

    if tool_name == "check_eligibility":
        raw_id = args.get("opportunity_id")
        if not raw_id:
            return {"error": "opportunity_id is required"}
        try:
            opp_uuid = UUID(str(raw_id))
        except ValueError:
            return {"error": "Invalid opportunity_id UUID"}
        res = await EligibilityService(session).evaluate(user_id, opp_uuid)
        return res.model_dump(mode="json")

    if tool_name == "get_career_passport":
        from app.services.career_passports import CareerPassportService

        try:
            canonical = await CareerPassportService(session).get_canonical_passport(user_id)
            return canonical.model_dump(mode="json")
        except Exception:
            profile = await StudentProfileRepository(session).get_by_user_id(user_id)
            passport = (
                await session.execute(
                    select(CareerPassport).where(CareerPassport.student_id == profile.id)
                )
                if profile is not None
                else None
            )
            cp_row = passport.scalar_one_or_none() if passport is not None else None
            return {
                "profile": {
                    "collegeName": profile.college_name if profile else None,
                    "degree": profile.degree if profile else None,
                    "branch": profile.branch if profile else None,
                    "cgpa": float(profile.cgpa) if profile and profile.cgpa is not None else None,
                    "graduationYear": profile.graduation_year if profile else None,
                    "skills": list(profile.skills or []) if profile else [],
                },
                "careerPassport": {
                    "projects": list(cp_row.projects or []) if cp_row else [],
                    "workExperience": list(getattr(cp_row, "work_experience", None) or [])
                    if cp_row
                    else [],
                    "certifications": list(cp_row.certifications or []) if cp_row else [],
                    "coursework": list(cp_row.coursework or []) if cp_row else [],
                    "verifiedAchievements": list(cp_row.verified_achievements or [])
                    if cp_row
                    else [],
                },
            }

    if tool_name == "update_career_passport":
        from decimal import Decimal

        from app.schemas.common import CanonicalCareerPassportPatchRequest
        from app.services.career_passports import CareerPassportService

        patch_kwargs: dict[str, Any] = {}
        for key in (
            "full_name",
            "college_name",
            "degree",
            "branch",
            "current_academic_year",
            "graduation_year",
            "career_goals",
            "preferred_language",
            "skills",
            "preferred_roles",
            "preferred_locations",
        ):
            if args.get(key) is not None:
                patch_kwargs[key] = args[key]
        if args.get("cgpa") is not None:
            patch_kwargs["cgpa"] = Decimal(str(args["cgpa"]))
        if patch_kwargs.get("college_name") and patch_kwargs.get("college_name") != "Pending College Details":
            patch_kwargs["complete_onboarding"] = True

        svc = CareerPassportService(session)
        updated = await svc.patch_canonical_passport(
            user_id,
            CanonicalCareerPassportPatchRequest(**patch_kwargs),
        )
        return {
            "saved": True,
            "completenessScore": updated.completeness_score,
            "missingSections": list(updated.missing_sections),
            "canonicalPassport": updated.model_dump(mode="json"),
        }

    if tool_name == "add_career_passport_item":
        from app.schemas.common import CareerPassportItemCreateRequest
        from app.services.career_passports import CareerPassportService

        raw_cat = str(args.get("category") or "projects")
        valid_cat = (
            raw_cat
            if raw_cat
            in (
                "verified_achievements",
                "coursework",
                "certifications",
                "projects",
                "work_experience",
            )
            else "projects"
        )
        title = str(args.get("title") or "Career Entry").strip()
        desc = str(args.get("description") or title).strip()
        updated_cp = await CareerPassportService(session).add_item(
            user_id,
            CareerPassportItemCreateRequest(
                category=valid_cat,  # type: ignore[arg-type]
                data={"title": title, "description": desc, "verifiedSource": "voice_copilot"},
            ),
        )
        return {
            "saved": True,
            "category": valid_cat,
            "passportId": str(updated_cp.id),
        }

    if tool_name == "list_applications":
        apps = list(
            (
                await session.execute(
                    select(Application)
                    .where(Application.user_id == user_id)
                    .order_by(Application.created_at.desc())
                    .limit(10)
                )
            )
            .scalars()
            .all()
        )
        return {
            "applications": [
                {
                    "id": str(app.id),
                    "opportunityId": str(app.opportunity_id),
                    "status": app.status,
                    "confirmationCode": getattr(app, "confirmation_code", None),
                }
                for app in apps
            ]
        }

    if tool_name == "generate_resume_from_passport":
        from app.services.resumes import ResumeService

        gen_opp_uuid: UUID | None = None
        if args.get("opportunity_id"):
            try:
                gen_opp_uuid = UUID(str(args["opportunity_id"]))
            except ValueError:
                gen_opp_uuid = None
        gen_res = await ResumeService(session).generate_from_passport(
            user_id,
            title=str(args["title"]) if args.get("title") else None,
            opportunity_id=gen_opp_uuid,
            custom_focus=str(args["custom_focus"]) if args.get("custom_focus") else None,
        )
        return {
            "resumeId": str(gen_res.id),
            "title": gen_res.title,
            "pdfUrl": f"/api/v1/resumes/{gen_res.id}/pdf",
            "docxUrl": f"/api/v1/resumes/{gen_res.id}/docx",
        }

    if tool_name == "tailor_resume":
        from app.repositories.resumes import ResumeRepository
        from app.schemas.common import ResumeTailorRequest
        from app.services.resumes import ResumeService

        raw_opp_id = args.get("opportunity_id")
        if not raw_opp_id:
            return {"error": "opportunity_id is required"}
        try:
            tailor_opp_uuid = UUID(str(raw_opp_id))
        except ValueError:
            return {"error": "Invalid opportunity_id UUID"}
        res_svc = ResumeService(session)
        existing = await ResumeRepository(session).list_for_user(user_id, limit=1)
        master_id = (
            existing[0].id
            if existing
            else (await res_svc.generate_from_passport(user_id, opportunity_id=tailor_opp_uuid)).id
        )
        custom = await res_svc.tailor_resume(
            master_id,
            user_id,
            ResumeTailorRequest(
                opportunity_id=tailor_opp_uuid,
                custom_focus=str(args["custom_focus"]) if args.get("custom_focus") else None,
            ),
        )
        return {
            "resumeId": str(master_id),
            "versionNumber": custom.version_number,
            "alignmentScore": custom.alignment_score,
            "verifiedClaimsCount": len(custom.verified_claims),
        }

    if tool_name == "prepare_application":
        from app.agents.contracts import AgentRunRequest, record_agent_event
        from app.agents.orchestrator import AgentOrchestratorService

        prep_opp_uuid: UUID | None = None
        if args.get("opportunity_id"):
            try:
                prep_opp_uuid = UUID(str(args["opportunity_id"]))
            except ValueError:
                prep_opp_uuid = None
        lang = str(args.get("language") or "en")
        valid_lang = (
            lang if lang in ("en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu") else "en"
        )
        run_res = await AgentOrchestratorService(session).launch_workflow(
            user_id,
            AgentRunRequest(
                query=str(args.get("query") or "Prepare internship application"),
                workflow_type="full_pipeline",
                language=valid_lang,  # type: ignore[arg-type]
                target_opportunity_id=prep_opp_uuid,
                run_playwright=False,
            ),
        )
        await record_agent_event(
            session,
            session_id=run_res.session_id,
            node_name="agent-voice-copilot",
            event_type="delegation",
            payload={"agentCode": "M13", "trigger": "voice_or_chat_tool"},
        )
        await session.commit()
        return {
            "sessionId": str(run_res.session_id),
            "status": run_res.status,
            "applicationId": str(run_res.application_id) if run_res.application_id else None,
            "approvalRequestId": str(run_res.approval_request_id)
            if run_res.approval_request_id
            else None,
            "message": run_res.message,
        }

    if tool_name == "start_mock_interview":
        from app.services.interview import create_starter_interview_session

        iv = await create_starter_interview_session(
            session,
            user_id=user_id,
            target_role=str(args.get("target_role") or "Software Engineering Intern"),
            language=str(args.get("language") or "en"),
        )
        await session.commit()
        return {
            "sessionId": str(iv.id),
            "targetRole": iv.target_role,
            "language": iv.language,
            "questionCount": len(iv.questions or []),
        }

    if tool_name == "create_watchtower_monitor":
        from app.schemas.common import MonitorCreateRequest
        from app.services.intelligence import IntelligenceService

        freq = str(args.get("frequency") or "daily")
        safe_freq = freq if freq in ("hourly", "daily", "weekly") else "daily"
        mon = await IntelligenceService(session).create_monitor(
            user_id,
            MonitorCreateRequest(
                target_organization=str(args.get("target_organization") or "Target Company"),
                target_url=str(args["target_url"]) if args.get("target_url") else None,
                frequency=safe_freq,  # type: ignore[arg-type]
            ),
        )
        return {
            "monitorId": str(mon.id),
            "targetOrganization": mon.target_organization,
            "isActive": mon.is_active,
        }

    return {"error": f"Unknown tool: {tool_name}"}
