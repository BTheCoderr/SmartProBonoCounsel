"""AI usage: what a user spent, and what every user spent (admins)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query

from app.config import settings

from app.services import usage as usage_service
from app.services.auth import TokenData, get_current_user
from app.services.hosted_quota import read_account_allowance
from app.services.permissions import require_permission

router = APIRouter(tags=["usage"])


@router.get("/usage/me")
async def my_usage(
    days: int = Query(30, ge=1, le=366),
    current_user: TokenData = require_permission("chat.use"),
) -> dict:
    """The caller's AI usage over the last ``days`` days, by day and by
    purpose, with today's spend on the instance's own keys against the
    daily quota (when one is set)."""
    return await usage_service.summary(days, user_id=current_user.user_id)


@router.get("/usage/allowances")
async def my_allowances(current_user: TokenData = Depends(get_current_user)) -> dict:
    """Only the caller's configured admission allowances; never provider credentials."""
    now = datetime.now(UTC)
    reset = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    daily = {}
    for scope, limit in (
        ("workspace", settings.hosted_account_daily_request_limit),
        ("research", settings.hosted_daily_research_limit),
        ("upload", settings.hosted_daily_upload_limit),
    ):
        daily[scope] = await asyncio.to_thread(
            read_account_allowance, scope, current_user.user_id, limit, now
        )
    return {
        "resets_at": reset.isoformat(),
        "daily": daily,
        "max_file_bytes": settings.hosted_max_file_bytes or None,
        "original_storage_limit_bytes": settings.hosted_account_storage_bytes or None,
        "active_background_jobs_limit": settings.hosted_account_active_jobs or None,
    }


@router.get("/admin/usage")
async def all_usage(
    days: int = Query(30, ge=1, le=366),
    current_user: TokenData = require_permission("admin.users"),
) -> dict:
    """Every user's AI usage over the last ``days`` days: totals, by day, by
    purpose and per user (most tokens first)."""
    return await usage_service.summary(days)
