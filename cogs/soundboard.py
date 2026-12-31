import asyncio
import logging
from pathlib import Path
import shutil

import discord
from discord import app_commands
from discord.ext import commands

from utils import (
    MAX_UPLOAD_BYTES,
    SOUND_EXTENSIONS,
    SOUNDS_DIR,
    find_media_file,
    list_media_files,
    safe_delete_message,
    sanitize_name,
)

logger = logging.getLogger("garciabot.soundboard")

AUTO_DISCONNECT_SECONDS = 5.0


def get_ffmpeg_executable() -> str | None:
    """Devuelve el binario de ffmpeg del sistema o el incluido en imageio-ffmpeg."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


class SoundButton(discord.ui.Button["SoundboardView"]):
    def __init__(self, sound_name: str, cog: "SoundboardCog") -> None:
        super().__init__(
            label=sound_name[:80],
            style=discord.ButtonStyle.primary,
        )
        self.sound_name = sound_name
        self.cog = cog

    async def callback(self, interaction: discord.Interaction) -> None:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message(
                "Esto solo funciona dentro de un servidor pa.", ephemeral=True
            )
            return

        if not interaction.user.voice or not interaction.user.voice.channel:
            await interaction.response.send_message(
                "Métete a un canal de voz primero pa.", ephemeral=True
            )
            return

        file_path = find_media_file(SOUNDS_DIR, self.sound_name, SOUND_EXTENSIONS)
        if not file_path:
            await interaction.response.send_message(
                f"Ya no encontré el sonido `{self.sound_name}`.", ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True)
        ok, message = await self.cog.play_in_voice(
            interaction.guild, interaction.user.voice.channel, file_path
        )
        await interaction.followup.send(message, ephemeral=True)


class SoundboardView(discord.ui.View):
    def __init__(self, files: list[Path], cog: "SoundboardCog") -> None:
        super().__init__(timeout=300.0)
        for path in files[:25]:
            self.add_item(SoundButton(path.stem, cog))


class SoundboardCog(commands.Cog, name="Soundboard"):
    """Reproduce clips de audio en canales de voz y se desconecta solo."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        SOUNDS_DIR.mkdir(exist_ok=True)
        self._guild_locks: dict[int, asyncio.Lock] = {}
        self._disconnect_tasks: dict[int, asyncio.Task[None]] = {}

    def _get_lock(self, guild_id: int) -> asyncio.Lock:
        lock = self._guild_locks.get(guild_id)
        if lock is None:
            lock = asyncio.Lock()
            self._guild_locks[guild_id] = lock
        return lock

    def _cancel_disconnect(self, guild_id: int) -> None:
        task = self._disconnect_tasks.pop(guild_id, None)
        if task and not task.done():
            task.cancel()

    def _schedule_disconnect(self, guild: discord.Guild) -> None:
        self._cancel_disconnect(guild.id)

        async def _delayed_leave() -> None:
            try:
                await asyncio.sleep(AUTO_DISCONNECT_SECONDS)
                vc = guild.voice_client
                if vc and vc.is_connected() and not vc.is_playing():
                    await vc.disconnect(force=False)
                    logger.info("Desconectado por inactividad en %s", guild.name)
            except asyncio.CancelledError:
                pass
            except Exception as exc:
                logger.warning("Error al desconectar de voz: %s", exc)

        self._disconnect_tasks[guild.id] = self.bot.loop.create_task(_delayed_leave())

    async def play_in_voice(
        self,
        guild: discord.Guild,
        channel: discord.VoiceChannel | discord.StageChannel,
        file_path: Path,
    ) -> tuple[bool, str]:
        ffmpeg_exe = get_ffmpeg_executable()
        if not ffmpeg_exe:
            return (
                False,
                "No encontré `ffmpeg` instalado. Instala `imageio-ffmpeg` o `ffmpeg` en el sistema.",
            )

        perms = channel.permissions_for(guild.me)
        if not perms.connect or not perms.speak:
            return False, "No tengo permisos de **Conectar** o **Hablar** en ese canal de voz."

        async with self._get_lock(guild.id):
            self._cancel_disconnect(guild.id)
            vc = guild.voice_client
            try:
                just_connected = False
                if vc is None or not vc.is_connected():
                    vc = await channel.connect(timeout=15.0)
                    just_connected = True
                elif vc.channel != channel:
                    await vc.move_to(channel)
                    just_connected = True

                if just_connected:
                    # Esperar a que termine la negociación DAVE E2EE antes de reproducir
                    conn = getattr(vc, "_connection", None)
                    for _ in range(30):
                        if conn is None or conn.dave_protocol_version == 0 or conn.can_encrypt:
                            break
                        await asyncio.sleep(0.1)
                    await asyncio.sleep(0.3)

                if vc.is_playing():
                    vc.stop()

                ffmpeg_source = discord.FFmpegPCMAudio(
                    str(file_path),
                    executable=ffmpeg_exe,
                    options="-vn -af dynaudnorm=f=150:g=15",
                )
                source = discord.PCMVolumeTransformer(ffmpeg_source, volume=1.0)

                def _after_playback(err: Exception | None) -> None:
                    if err:
                        logger.error("Error reproduciendo '%s': %s", file_path.name, err)
                    else:
                        logger.info("Terminó reproducción de '%s' en %s", file_path.name, guild.name)
                    self.bot.loop.call_soon_threadsafe(self._schedule_disconnect, guild)

                vc.play(source, after=_after_playback)
                conn = getattr(vc, "_connection", None)
                logger.info(
                    "Iniciando '%s' en '%s' (is_playing=%s, dave_v=%s, can_encrypt=%s, mode=%s)",
                    file_path.name,
                    channel.name,
                    vc.is_playing(),
                    getattr(conn, "dave_protocol_version", None),
                    getattr(conn, "can_encrypt", None),
                    getattr(conn, "mode", None),
                )
                return True, f"Reproduciendo **`{file_path.stem}`** en **{channel.name}** 🔊"
            except discord.Forbidden:
                return False, "No tengo permisos para entrar o hablar en ese canal de voz."
            except Exception as exc:
                logger.exception("Error en play_in_voice: %s", exc)
                return False, f"No pude reproducir el sonido: `{exc}`"

    @commands.hybrid_command(
        name="sonido",
        description="Reproduce un clip de audio en tu canal de voz.",
    )
    @app_commands.describe(nombre="Nombre del sonido (usa el autocompletado)")
    async def sonido(self, ctx: commands.Context, nombre: str) -> None:
        await safe_delete_message(ctx)
        if not ctx.guild or not isinstance(ctx.author, discord.Member):
            await ctx.send("Este comando solo sirve en servidores pa.", ephemeral=True)
            return

        if not ctx.author.voice or not ctx.author.voice.channel:
            await ctx.send("Métete a un canal de voz primero pa.", delete_after=5, ephemeral=True)
            return

        file_path = find_media_file(SOUNDS_DIR, nombre, SOUND_EXTENSIONS)
        if not file_path:
            await ctx.send(
                "No encontré ese sonido pa. Usa `/sonidos` para ver la lista o `/subir_sonido` para agregar uno.",
                delete_after=5,
                ephemeral=True,
            )
            return

        if ctx.interaction:
            await ctx.defer(ephemeral=True)

        _, msg = await self.play_in_voice(ctx.guild, ctx.author.voice.channel, file_path)
        await ctx.send(msg, delete_after=5, ephemeral=True)

    @sonido.autocomplete("nombre")
    async def sonido_autocomplete(
        self, interaction: discord.Interaction, current: str
    ) -> list[app_commands.Choice[str]]:
        query = current.lower().strip()
        files = list_media_files(SOUNDS_DIR, SOUND_EXTENSIONS)
        return [
            app_commands.Choice(name=f.stem, value=f.stem)
            for f in files
            if query in f.stem.lower()
        ][:25]

    @commands.hybrid_command(
        name="sonidos",
        description="Abre la botonera del Soundboard con todos los clips disponibles.",
    )
    async def sonidos(self, ctx: commands.Context) -> None:
        files = list_media_files(SOUNDS_DIR, SOUND_EXTENSIONS)
        if not files:
            await ctx.send(
                "Todavía no hay clips en la carpeta `sonidos/`. Sube uno con `/subir_sonido`.",
                ephemeral=True,
            )
            return

        embed = discord.Embed(
            title="Soundboard de GarciaBOT 🔊",
            description=(
                "Métete a un canal de voz y presiona un botón (o usa `/sonido <nombre>`).\n"
                f"Total de clips: **{len(files)}**"
            ),
            color=discord.Color.blurple(),
        )
        if len(files) > 25:
            embed.set_footer(text="Mostrando los primeros 25 en botones. Usa /sonido para el resto.")
        else:
            embed.set_footer(text="El bot entra, reproduce el clip y se sale solo.")

        view = SoundboardView(files, self)
        await ctx.send(embed=embed, view=view)

    @commands.hybrid_command(
        name="subir_sonido",
        description="Sube un nuevo clip de audio/video al Soundboard.",
    )
    @commands.has_permissions(manage_messages=True)
    @app_commands.describe(
        nombre="Nombre corto para el clip (solo letras, números, - o _)",
        archivo="Audio o video corto (.mp3, .wav, .ogg, .m4a, .opus, .mp4, .webm)",
    )
    async def subir_sonido(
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
        if ext not in SOUND_EXTENSIONS:
            allowed = ", ".join(sorted(SOUND_EXTENSIONS))
            await ctx.send(
                f"Formato no permitido (`{ext or 'sin extensión'}`). Usa: {allowed}",
                ephemeral=True,
            )
            return

        if archivo.size > MAX_UPLOAD_BYTES:
            await ctx.send("Ese archivo pesa demasiado (máximo 9 MB).", ephemeral=True)
            return

        if find_media_file(SOUNDS_DIR, clean_name, SOUND_EXTENSIONS):
            await ctx.send(
                f"Ya existe un sonido llamado `{clean_name}`. Elige otro nombre.",
                ephemeral=True,
            )
            return

        if ctx.interaction:
            await ctx.defer()

        target_path = SOUNDS_DIR / f"{clean_name}{ext}"
        await archivo.save(target_path)
        logger.info("Sonido '%s' subido por %s (%s)", target_path.name, ctx.author, ctx.author.id)

        embed = discord.Embed(
            title="Sonido guardado 🔊",
            description=f"Se guardó como **`{clean_name}`**. Pruébalo con `/sonido {clean_name}` o `/sonidos`.",
            color=discord.Color.green(),
        )
        embed.set_footer(text=f"Subido por {ctx.author.display_name}")
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="salir",
        description="Detiene el audio y saca al bot del canal de voz.",
    )
    async def salir(self, ctx: commands.Context) -> None:
        if not ctx.guild or not ctx.guild.voice_client:
            await ctx.send("Ni estoy en un canal de voz pa.", delete_after=4, ephemeral=True)
            return

        self._cancel_disconnect(ctx.guild.id)
        vc = ctx.guild.voice_client
        if vc.is_playing():
            vc.stop()
        await vc.disconnect(force=True)
        await ctx.send("Ahí nos vidrios 👋", delete_after=4, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(SoundboardCog(bot))
