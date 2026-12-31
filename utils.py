import logging
import re
from pathlib import Path

import discord
from discord.ext import commands

logger = logging.getLogger("garciabot.utils")

BASE_DIR = Path(__file__).resolve().parent
IMAGES_DIR = BASE_DIR / "imagenes"
VIDEOS_DIR = BASE_DIR / "videos"
SOUNDS_DIR = BASE_DIR / "sonidos"
LOGS_DIR = BASE_DIR / "logs"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm"}
SOUND_EXTENSIONS = {".mp3", ".wav", ".ogg", ".m4a", ".opus", ".mp4", ".webm"}
MAX_UPLOAD_BYTES = 9 * 1024 * 1024  # 9 MB

_VALID_NAME_RE = re.compile(r"^[a-z0-9_-]{1,32}$")


def sanitize_name(raw_name: str) -> str | None:
    """Normaliza y valida un nombre de archivo seguro (sin rutas ni caracteres raros)."""
    if not raw_name:
        return None
    cleaned = raw_name.strip().lower().replace(" ", "_")
    if ".." in cleaned or "/" in cleaned or "\\" in cleaned:
        return None
    if not _VALID_NAME_RE.match(cleaned):
        return None
    return cleaned


def list_media_files(folder: Path, extensions: set[str]) -> list[Path]:
    """Devuelve la lista ordenada de archivos válidos dentro de una carpeta."""
    if not folder.is_dir():
        return []
    files = [
        path
        for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in extensions
    ]
    return sorted(files, key=lambda p: p.stem.lower())


def find_media_file(folder: Path, query: str, extensions: set[str]) -> Path | None:
    """Busca un archivo por nombre sin construir rutas desde la entrada del usuario."""
    if not query:
        return None
    normalized = query.strip().lower()
    if ".." in normalized or "/" in normalized or "\\" in normalized:
        return None

    for path in list_media_files(folder, extensions):
        if path.stem.lower() == normalized or path.name.lower() == normalized:
            return path
    return None


async def safe_delete_message(ctx: commands.Context) -> None:
    """Intenta borrar el mensaje original solo en comandos con prefijo, sin romper el comando."""
    if ctx.interaction is not None or ctx.message is None:
        return
    try:
        await ctx.message.delete()
    except (discord.Forbidden, discord.NotFound, discord.HTTPException) as exc:
        logger.debug("No se pudo borrar el mensaje del comando: %s", exc)
