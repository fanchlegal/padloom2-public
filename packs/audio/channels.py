from sqlmodel import Session, select

from models import BlockFlow

_CHANNEL_BLOCK_KINDS = {
    "audio_output", "audio_stop", "audio_fade_in", "audio_crossfade", "audio_excerpt", "audio_play_chosen",
}


def list_channels(session: Session) -> list[str]:
    """Canaux audio déjà utilisés à travers tous les BlockFlow — pour peupler un
    sélecteur plutôt que de taper un nom à la main à chaque bloc."""
    channels: set[str] = set()
    for flow in session.exec(select(BlockFlow)).all():
        for node in flow.graph_data.get("nodes", []):
            if node.get("type") in _CHANNEL_BLOCK_KINDS:
                channel = node.get("data", {}).get("channel")
                if channel:
                    channels.add(str(channel))
    return sorted(channels)
