"""HTTP routes for user skill profiles."""

from fastapi import APIRouter

from devmentor.memory.long_term import LongTermMemory

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("/{user_id}")
def read_profile(user_id: str) -> dict[str, object]:
    """Return the user's long-term skill profile."""
    memory = LongTermMemory()
    profile = memory.get_profile(user_id)
    return profile.to_dict()
