import logging
import random
from pathlib import Path
from typing import Literal

import discord
from discord import app_commands
from discord.ext import commands

from utils import (
    IMAGE_EXTENSIONS,
    IMAGES_DIR,
    MAX_UPLOAD_BYTES,
    VIDEO_EXTENSIONS,
    VIDEOS_DIR,
    find_media_file,
    list_media_files,
    safe_delete_message,
    sanitize_name,
)

logger = logging.getLogger("garciabot.media")


class MediaCog(commands.Cog, name="Media"):
    """Comandos de fotos, videos y gestión de memes."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        IMAGES_DIR.mkdir(exist_ok=True)
        VIDEOS_DIR.mkdir(exist_ok=True)

    @commands.hybrid_command(
        name="foto",
        description="Envía una foto guardada por su nombre.",
    )
    @app_commands.describe(nombre="Nombre de la foto (usa el autocompletado)")
    async def foto(self, ctx: commands.Context, nombre: str) -> None:
        await safe_delete_message(ctx)
        file_path = find_media_file(IMAGES_DIR, nombre, IMAGE_EXTENSIONS)
        if not file_path:
            await ctx.send(
                "No se encontró esa foto pa. Usa `/lista` para ver las disponibles.",
                delete_after=4,
                ephemeral=True,
            )
            return

        if ctx.interaction:
            await ctx.defer()
        await ctx.send(file=discord.File(file_path), delete_after=3)

    @foto.autocomplete("nombre")
    async def foto_autocomplete(
        self, interaction: discord.Interaction, current: str
    ) -> list[app_commands.Choice[str]]:
        query = current.lower().strip()
        files = list_media_files(IMAGES_DIR, IMAGE_EXTENSIONS)
        matches = [
            app_commands.Choice(name=f.stem, value=f.stem)
            for f in files
            if query in f.stem.lower()
        ]
        return matches[:25]

    @commands.hybrid_command(
        name="video",
        description="Envía un video guardado por su nombre.",
    )
    @app_commands.describe(nombre="Nombre del video (usa el autocompletado)")
    async def video(self, ctx: commands.Context, nombre: str) -> None:
        await safe_delete_message(ctx)
        file_path = find_media_file(VIDEOS_DIR, nombre, VIDEO_EXTENSIONS)
        if not file_path:
            await ctx.send(
                "No se encontró ese video pa. Usa `/lista` para ver los disponibles.",
                delete_after=4,
                ephemeral=True,
            )
            return

        if ctx.interaction:
            await ctx.defer()
        await ctx.send(file=discord.File(file_path), delete_after=15)

    @video.autocomplete("nombre")
    async def video_autocomplete(
        self, interaction: discord.Interaction, current: str
    ) -> list[app_commands.Choice[str]]:
        query = current.lower().strip()
        files = list_media_files(VIDEOS_DIR, VIDEO_EXTENSIONS)
        matches = [
            app_commands.Choice(name=f.stem, value=f.stem)
            for f in files
            if query in f.stem.lower()
        ]
        return matches[:25]

    @commands.hybrid_command(
        name="aleatorio",
        description="Envía una foto aleatoria de la galería.",
    )
    async def aleatorio(self, ctx: commands.Context) -> None:
        await safe_delete_message(ctx)
        files = list_media_files(IMAGES_DIR, IMAGE_EXTENSIONS)
        if not files:
            await ctx.send("No hay fotos en la carpeta todavía pa.", delete_after=4, ephemeral=True)
            return

        if ctx.interaction:
            await ctx.defer()
        random_file = random.choice(files)
        await ctx.send(file=discord.File(random_file), delete_after=3)

    @commands.hybrid_command(
        name="lista",
        description="Muestra todas las fotos y videos disponibles.",
    )
    @app_commands.describe(tipo="Filtra por fotos, videos o todo")
    async def lista(
        self,
        ctx: commands.Context,
        tipo: Literal["todo", "fotos", "videos"] = "todo",
    ) -> None:
        embed = discord.Embed(
            title="Galería de GarciaBOT",
            color=discord.Color.blurple(),
        )

        if tipo in ("todo", "fotos"):
            fotos = list_media_files(IMAGES_DIR, IMAGE_EXTENSIONS)
            texto_fotos = (
                ", ".join(f"`{f.stem}`" for f in fotos)
                if fotos
                else "_No hay fotos guardadas._"
            )
            embed.add_field(
                name=f"Fotos ({len(fotos)})",
                value=texto_fotos[:1024],
                inline=False,
            )

        if tipo in ("todo", "videos"):
            videos = list_media_files(VIDEOS_DIR, VIDEO_EXTENSIONS)
            texto_videos = (
                ", ".join(f"`{v.stem}`" for v in videos)
                if videos
                else "_No hay videos guardados._"
            )
            embed.add_field(
                name=f"Videos ({len(videos)})",
                value=texto_videos[:1024],
                inline=False,
            )

        embed.set_footer(text="Usa /foto <nombre> o /video <nombre> para enviarlos.")
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="subir_foto",
        description="Guarda una nueva foto en la galería del bot.",
    )
    @commands.has_permissions(manage_messages=True)
    @app_commands.describe(
        nombre="Nombre corto para guardar la foto (solo letras, números, - o _)",
        archivo="Imagen a guardar (.jpg, .jpeg, .png, .gif, .webp)",
    )
    async def subir_foto(
        self,
        ctx: commands.Context,
        nombre: str,
        archivo: discord.Attachment,
    ) -> None:
        clean_name = sanitize_name(nombre)
        if not clean_name:
            await ctx.send(
                "Nombre inválido pa. Usa solo letras, números, `-` o `_` (máx. 32 caracteres).",
                ephemeral=True,
            )
            return

        ext = Path(archivo.filename).suffix.lower()
        if ext not in IMAGE_EXTENSIONS:
            allowed = ", ".join(sorted(IMAGE_EXTENSIONS))
            await ctx.send(
                f"Formato no permitido (`{ext or 'sin extensión'}`). Usa: {allowed}",
                ephemeral=True,
            )
            return

        if archivo.size > MAX_UPLOAD_BYTES:
            await ctx.send(
                "Esa imagen pesa demasiado (máximo 9 MB).",
                ephemeral=True,
            )
            return

        if find_media_file(IMAGES_DIR, clean_name, IMAGE_EXTENSIONS):
            await ctx.send(
                f"Ya existe una foto llamada `{clean_name}`. Elige otro nombre.",
                ephemeral=True,
            )
            return

        if ctx.interaction:
            await ctx.defer()

        target_path = IMAGES_DIR / f"{clean_name}{ext}"
        await archivo.save(target_path)
        logger.info("Foto '%s' subida por %s (%s)", target_path.name, ctx.author, ctx.author.id)

        embed = discord.Embed(
            title="Foto guardada",
            description=f"Se guardó como **`{clean_name}`**. Ya puedes usarla con `/foto {clean_name}`.",
            color=discord.Color.green(),
        )
        embed.set_thumbnail(url=archivo.url)
        embed.set_footer(text=f"Subida por {ctx.author.display_name}")
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(MediaCog(bot))
