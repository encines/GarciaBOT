import asyncio
from collections import deque
import logging
import os

import discord
from discord import app_commands
from discord.ext import commands
from google import genai
from google.genai import types

logger = logging.getLogger("garciabot.ia")

DEFAULT_MODEL = "gemini-2.5-flash"
DEFAULT_SYSTEM_PROMPT = (
    "Eres GarciaBOT, el bot oficial de un servidor de Discord de amigos en México. "
    "Hablas en español mexicano relajado, con buen humor, sarcasmo ligero y cotorreo sano "
    "(puedes usar expresiones como 'pa', 'wey', 'qué onda', 'chavalón' de forma natural sin exagerar). "
    "Respondes de forma breve y directa (1 a 3 párrafos cortos máximo) salvo que te pidan algo largo. "
    "Si te hacen una pregunta técnica o seria, ayudas bien sin perder tu toque relajado. "
    "Nunca uses @everyone ni @here."
)
MAX_HISTORY_MESSAGES = 12
DISCORD_MAX_LEN = 1950


class IACog(commands.Cog, name="IA"):
    """Chat con IA (Gemini) con personalidad del grupo y memoria corta por canal."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.model_name = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
        self.system_prompt = (
            os.getenv("AI_SYSTEM_PROMPT", "").strip() or DEFAULT_SYSTEM_PROMPT
        )
        self.client: genai.Client | None = (
            genai.Client(api_key=self.api_key) if self.api_key else None
        )
        # Historial corto por canal: list[types.Content]
        self._history: dict[int, deque[types.Content]] = {}
        self._channel_locks: dict[int, asyncio.Lock] = {}

        if not self.client:
            logger.warning(
                "GEMINI_API_KEY no configurada en .env. Los comandos de IA avisarán al usuario."
            )

    def _get_lock(self, channel_id: int) -> asyncio.Lock:
        lock = self._channel_locks.get(channel_id)
        if lock is None:
            lock = asyncio.Lock()
            self._channel_locks[channel_id] = lock
        return lock

    def _get_history(self, channel_id: int) -> deque[types.Content]:
        hist = self._history.get(channel_id)
        if hist is None:
            hist = deque(maxlen=MAX_HISTORY_MESSAGES)
            self._history[channel_id] = hist
        return hist

    async def _generate_reply(
        self, channel_id: int, author_name: str, user_text: str
    ) -> str:
        if self.client is None:
            return (
                "Todavía no tengo configurada mi `GEMINI_API_KEY` en el archivo `.env` pa. "
                "Consigue una gratis en Google AI Studio y reinicia el bot."
            )

        async with self._get_lock(channel_id):
            history = self._get_history(channel_id)
            prompt_text = f"{author_name}: {user_text}"
            user_content = types.Content(
                role="user",
                parts=[types.Part.from_text(text=prompt_text)],
            )
            contents = [*history, user_content]

            config = types.GenerateContentConfig(
                system_instruction=self.system_prompt,
                temperature=0.85,
                max_output_tokens=600,
            )

            try:
                response = await asyncio.to_thread(
                    self.client.models.generate_content,
                    model=self.model_name,
                    contents=contents,
                    config=config,
                )
                reply_text = (response.text or "").strip()
                if not reply_text:
                    reply_text = "Me quedé en blanco pa, pregúntame otra cosa."

                history.append(user_content)
                history.append(
                    types.Content(
                        role="model",
                        parts=[types.Part.from_text(text=reply_text)],
                    )
                )
                return reply_text[:DISCORD_MAX_LEN]
            except Exception as exc:
                logger.exception("Error consultando Gemini API: %s", exc)
                return "Se me trabó el cerebro con la IA pa, intenta de nuevo en un momento."

    @commands.hybrid_command(
        name="hablar",
        description="Platica con la IA de GarciaBOT.",
    )
    @commands.cooldown(1, 4, commands.BucketType.user)
    @app_commands.describe(mensaje="Qué le quieres decir o preguntar al bot")
    async def hablar(self, ctx: commands.Context, *, mensaje: str) -> None:
        if ctx.interaction:
            await ctx.defer()
        else:
            await ctx.typing()

        reply = await self._generate_reply(
            ctx.channel.id, ctx.author.display_name, mensaje
        )
        await ctx.send(reply, allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(
        name="ia_reset",
        description="Borra la memoria reciente de la IA en este canal.",
    )
    async def ia_reset(self, ctx: commands.Context) -> None:
        self._history.pop(ctx.channel.id, None)
        await ctx.send("Memoria reiniciada en este canal 🧠✨", delete_after=5)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or not self.bot.user:
            return

        # Evitar doble respuesta si el mensaje es un comando con prefijo
        if message.content.startswith(("!", "$")):
            return

        bot_mentioned = self.bot.user in message.mentions
        replied_to_bot = (
            message.reference is not None
            and isinstance(message.reference.resolved, discord.Message)
            and message.reference.resolved.author.id == self.bot.user.id
        )

        if not (bot_mentioned or replied_to_bot):
            return

        # Quitar la mención del texto antes de enviarlo a la IA
        clean_text = (
            message.content.replace(f"<@{self.bot.user.id}>", "")
            .replace(f"<@!{self.bot.user.id}>", "")
            .strip()
        )
        if not clean_text:
            clean_text = "Hola, ¿qué onda?"

        async with message.channel.typing():
            reply = await self._generate_reply(
                message.channel.id, message.author.display_name, clean_text
            )
        await message.reply(reply, allowed_mentions=discord.AllowedMentions.none())


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(IACog(bot))
