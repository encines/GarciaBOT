import logging
from logging.handlers import RotatingFileHandler
import os
import sys

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

from utils import LOGS_DIR

load_dotenv()

INITIAL_EXTENSIONS = [
    "cogs.media",
    "cogs.juegos",
    "cogs.utilidades",
    "cogs.soundboard",
    "cogs.ia",
]


def setup_logging() -> logging.Logger:
    LOGS_DIR.mkdir(exist_ok=True)
    log_format = logging.Formatter(
        "[%(asctime)s] [%(levelname)-8s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(log_format)

    file_handler = RotatingFileHandler(
        LOGS_DIR / "bot.log",
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(log_format)

    root_logger = logging.getLogger("garciabot")
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    for voice_log_name in ("discord.voice_client", "discord.player", "discord.voice_state"):
        v_logger = logging.getLogger(voice_log_name)
        v_logger.setLevel(logging.INFO)
        v_logger.addHandler(console_handler)
        v_logger.addHandler(file_handler)

    return root_logger


logger = setup_logging()


class GarciaBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(
            command_prefix=["$", "!"],
            intents=intents,
            help_command=None,
        )

        self._guilds_synced = False

    async def setup_hook(self) -> None:
        for ext in INITIAL_EXTENSIONS:
            try:
                await self.load_extension(ext)
                logger.info("Cog cargado: %s", ext)
            except Exception:
                logger.exception("Error cargando el cog: %s", ext)

        guild_id_raw = os.getenv("DISCORD_GUILD_ID", "").strip()
        if guild_id_raw.isdigit():
            guild = discord.Object(id=int(guild_id_raw))
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            self._guilds_synced = True
            logger.info("Slash commands sincronizados en servidor %s (%d)", guild_id_raw, len(synced))
        else:
            synced = await self.tree.sync()
            logger.info("Slash commands sincronizados globalmente (%d)", len(synced))

    async def on_ready(self) -> None:
        logger.info("Prendido pa! Conectado como %s (ID: %s)", self.user, self.user.id if self.user else "?")
        await self.change_presence(
            activity=discord.Game(name="Usa /ayuda | GarciaBOT")
        )
        if not self._guilds_synced:
            self._guilds_synced = True
            for guild in self.guilds:
                try:
                    # Limpia comandos duplicados por servidor para dejar solo los globales
                    self.tree.clear_commands(guild=guild)
                    await self.tree.sync(guild=guild)
                    logger.info(
                        "Comandos duplicados limpiados en '%s' (%s)",
                        guild.name,
                        guild.id,
                    )
                except discord.Forbidden:
                    logger.error(
                        "Sin permiso 'applications.commands' en '%s' (%s).",
                        guild.name,
                        guild.id,
                    )
                except Exception as exc:
                    logger.warning("Error limpiando comandos en '%s': %s", guild.name, exc)


bot = GarciaBot()


@bot.event
async def on_command_error(ctx: commands.Context, error: commands.CommandError) -> None:
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(
            f"Te faltó escribir `{error.param.name}` wey. Usa `/ayuda` para ver cómo va.",
            delete_after=5,
        )
        return
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("No tienes permisos para usar ese comando pa.", delete_after=5)
        return
    if isinstance(error, commands.BadArgument):
        await ctx.send("Ese argumento no es válido pa.", delete_after=5)
        return
    if isinstance(error, commands.CommandOnCooldown):
        await ctx.send(
            f"Tranquilo pa, espera **{error.retry_after:.1f}s** antes de volver a usarlo.",
            delete_after=4,
        )
        return

    logger.error("Error en comando '%s': %s", ctx.command, error, exc_info=error)
    await ctx.send("Ocurrió un error ejecutando el comando.", delete_after=5)


@bot.tree.error
async def on_app_command_error(
    interaction: discord.Interaction, error: app_commands.AppCommandError
) -> None:
    if isinstance(error, app_commands.MissingPermissions):
        msg = "No tienes permisos para usar este comando pa."
    elif isinstance(error, app_commands.CommandOnCooldown):
        msg = f"Tranquilo pa, espera **{error.retry_after:.1f}s** antes de volver a usarlo."
    else:
        logger.error("Error en slash command: %s", error, exc_info=error)
        msg = "Ocurrió un error ejecutando el comando."

    if interaction.response.is_done():
        await interaction.followup.send(msg, ephemeral=True)
    else:
        await interaction.response.send_message(msg, ephemeral=True)


@bot.command(name="sync")
@commands.is_owner()
async def sync_commands(ctx: commands.Context) -> None:
    """Sincroniza manualmente los Slash Commands (solo dueño del bot)."""
    synced = await bot.tree.sync()
    await ctx.send(f"Slash commands sincronizados ({len(synced)}).", delete_after=5)


def get_token() -> str:
    token = os.getenv("DISCORD_TOKEN", "").strip()
    if token:
        return token
    try:
        import secrets_token  # type: ignore

        logger.warning(
            "Usando secrets_token.py como respaldo. Configura DISCORD_TOKEN en .env."
        )
        return secrets_token.TOKEN
    except ImportError:
        logger.critical("No se encontró DISCORD_TOKEN en .env ni en secrets_token.py.")
        sys.exit(1)


if __name__ == "__main__":
    bot.run(get_token(), log_handler=None)
