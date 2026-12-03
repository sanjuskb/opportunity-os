"""Profile repository with explicit user_id ownership predicates."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.entities import Profile

logger = logging.getLogger("opportunity_os.repositories.profiles")


class ProfileRepository:
    """Data access for public.profiles."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_user_id(self, user_id: UUID) -> Profile | None:
        stmt = select(Profile).where(Profile.id == user_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def ensure_for_user(
        self,
        user_id: UUID,
        *,
        email: str | None = None,
        full_name: str | None = None,
        preferred_language: str | None = None,
        user_role: str | None = None,
    ) -> Profile | None:
        """Idempotently ensure auth.users + public.profiles exist for an authenticated JWT user.

        Bridges hosted Supabase Auth identities cleanly into local PostgreSQL dev databases
        while remaining disabled in production where GoTrue manages auth.users directly.
        """
        existing = await self.get_by_user_id(user_id)
        if existing is not None:
            return existing
        if settings.is_production:
            return None

        resolved_email = (email or "").strip() or f"user-{user_id.hex[:12]}@nexteras.local"
        try:
            async with self._session.begin_nested():
                await self._session.execute(
                    text(
                        "INSERT INTO auth.users (id, email) "
                        "VALUES (CAST(:uid AS uuid), :email) "
                        "ON CONFLICT (id) DO NOTHING"
                    ),
                    {"uid": str(user_id), "email": resolved_email},
                )
        except SQLAlchemyError as exc:
            logger.debug("auth.users local bridge skipped (%s).", type(exc).__name__)

        existing = await self.get_by_user_id(user_id)
        if existing is not None:
            return existing

        for candidate_email in (resolved_email, f"{user_id.hex[:8]}+{resolved_email}"[:250]):
            try:
                async with self._session.begin_nested():
                    await self._session.execute(
                        text(
                            "INSERT INTO public.profiles "
                            "(id, email, full_name, preferred_language, user_role) "
                            "VALUES (CAST(:uid AS uuid), :email, :full_name, :lang, :role) "
                            "ON CONFLICT (id) DO NOTHING"
                        ),
                        {
                            "uid": str(user_id),
                            "email": candidate_email,
                            "full_name": full_name,
                            "lang": preferred_language or "en",
                            "role": user_role or "student",
                        },
                    )
                break
            except SQLAlchemyError as exc:
                if candidate_email == f"{user_id.hex[:8]}+{resolved_email}"[:250]:
                    logger.warning(
                        "public.profiles auto-provision failed (%s).", type(exc).__name__
                    )
                    return None

        return await self.get_by_user_id(user_id)

    async def update_by_user_id(
        self,
        user_id: UUID,
        *,
        full_name: str | None = None,
        avatar_url: str | None = None,
        preferred_language: str | None = None,
        user_role: str | None = None,
    ) -> Profile | None:
        profile = await self.get_by_user_id(user_id)
        if profile is None:
            return None
        if full_name is not None:
            profile.full_name = full_name
        if avatar_url is not None:
            profile.avatar_url = avatar_url
        if preferred_language is not None:
            profile.preferred_language = preferred_language
        if user_role is not None:
            profile.user_role = user_role
        await self._session.flush()
        await self._session.refresh(profile)
        return profile
