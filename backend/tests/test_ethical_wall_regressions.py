"""Regression tests for ethical-wall precedence using real SQL queries."""
import uuid

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models.matters import Matter, MatterMember, MatterWall
from app.services import matters, walls


@pytest.mark.asyncio
async def test_wall_overrides_stale_membership_and_is_matter_scoped(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'walls.db'}")
    try:
        async with engine.begin() as conn:
            for model in (Matter, MatterMember, MatterWall):
                await conn.run_sync(model.__table__.create)
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            owner, member = str(uuid.uuid4()), str(uuid.uuid4())
            restricted = await matters.create_matter(session, owner, "Restricted")
            allowed = await matters.create_matter(session, owner, "Allowed")
            await matters.add_member(session, restricted.id, member, owner)
            await matters.add_member(session, allowed.id, member, owner)
            assert await matters.is_member(session, restricted.id, member)

            # Simulate a stale membership surviving a wall insertion.
            session.add(MatterWall(id=str(uuid.uuid4()), matter_id=restricted.id,
                                   user_id=member, created_by=owner))
            await session.commit()
            assert await walls.is_walled(session, restricted.id, member)
            assert not await walls.is_walled(session, allowed.id, member)
            assert await walls.walled_matter_ids(session, member) == {restricted.id}
            assert not await matters.is_member(session, restricted.id, member)
            assert await matters.is_member(session, allowed.id, member)
            assert set(await matters.get_member_matter_ids(session, member)) == {allowed.id}
            assert restricted.id not in {m.id for m in await matters.list_matters_for_user(session, member)}
            with pytest.raises(matters.MatterWalledError):
                await matters.add_member(session, restricted.id, member, owner)
            assert [w.user_id for w in await walls.list_walls(session, restricted.id)] == [member]
            assert await walls.list_walls(session, allowed.id) == []
            assert await matters.is_member(session, restricted.id, owner)

            # A normal revocation removes membership before the wall is lifted.
            assert await matters.remove_member(session, restricted.id, member)
            assert await walls.remove_wall(session, restricted.id, member)
            assert not await walls.remove_wall(session, restricted.id, member)
            assert not await matters.is_member(session, restricted.id, member)
            await matters.add_member(session, restricted.id, member, owner)
            assert await matters.is_member(session, restricted.id, member)
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_wall_rejects_personal_matter_and_owner():
    # These invariants must reject before touching persistence.
    personal = Matter(id="personal", owner_id="owner", is_personal=True)
    shared = Matter(id="shared", owner_id="owner", is_personal=False)
    with pytest.raises(walls.WallError, match="personal matter"):
        await walls.add_wall(None, personal, "other", reason=None, created_by="owner")
    with pytest.raises(walls.WallError, match="owner cannot"):
        await walls.add_wall(None, shared, "owner", reason=None, created_by="owner")
