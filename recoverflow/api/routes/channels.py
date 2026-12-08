"""Payment channel reliability and simulated degradation routes."""

from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from recoverflow.db.session import get_db
from recoverflow.schemas.phase3 import ChannelHealthRead, ChannelSimulationRequest
from recoverflow.services.channel_service import ensure_default_channels, toggle_channel_degradation

router = APIRouter(prefix="/api/v1/channels", tags=["channels"])


@router.get("", response_model=List[ChannelHealthRead])
def list_channels(db: Session = Depends(get_db)) -> List[ChannelHealthRead]:
    channels = ensure_default_channels(db)
    return [ChannelHealthRead.model_validate(c) for c in channels]


@router.post("/{rail_id}/simulate", response_model=ChannelHealthRead)
def simulate_channel_state(
    rail_id: str,
    payload: ChannelSimulationRequest,
    db: Session = Depends(get_db),
) -> ChannelHealthRead:
    channel = toggle_channel_degradation(
        db,
        rail_id=rail_id,
        degraded=payload.degraded,
        root_cause=payload.root_cause,
    )
    return ChannelHealthRead.model_validate(channel)

