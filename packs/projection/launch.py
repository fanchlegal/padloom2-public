"""Ce que les trois blocs vidéo ont en commun : trouver le fichier, l'envoyer à l'écran."""

from . import files, screen


def video(ctx: dict, config: dict, end: str) -> str:
    video = config.get("video")
    if not video:
        ctx["projection_error"] = "Aucune vidéo choisie"
        return "error"
    try:
        path, _ = files.find(str(video), files.VIDEO)
        url = files.url(path, files.VIDEO)
    except (files.FileMissing, OSError):
        ctx["projection_error"] = f"Vidéo « {video} » introuvable"
        return "error"  # l'écran reste tel quel
    screen.play(url, end, float(config.get("fade", 1) or 0))
    return "success"
