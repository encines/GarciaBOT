from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from utils import safe_delete_message


class UtilidadesCog(commands.Cog, name="Utilidades"):
    """Comandos generales y de diversión."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_command(
        name="say",
        description="Hace que el bot repita un mensaje (sin menciones masivas).",
    )
    @app_commands.describe(mensaje="Texto que dirá el bot")
    async def say(self, ctx: commands.Context, *, mensaje: str) -> None:
        no_pings = discord.AllowedMentions.none()
        if ctx.interaction:
            await ctx.send("Mensaje enviado.", ephemeral=True)
            await ctx.channel.send(mensaje, allowed_mentions=no_pings)
        else:
            await safe_delete_message(ctx)
            await ctx.send(mensaje, allowed_mentions=no_pings)

    @commands.hybrid_command(
        name="normas",
        description="Muestra las normas del servidor.",
    )
    async def normas(self, ctx: commands.Context) -> None:
        await safe_delete_message(ctx)
        await ctx.send("No hay normas pa, haz lo que quieras chavalon", delete_after=3)

    @commands.hybrid_command(
        name="garcia",
        description="Un clásico del servidor.",
    )
    async def garcia(self, ctx: commands.Context) -> None:
        await ctx.send("jotisimo ese wey si ono")

    @commands.hybrid_command(
        name="avatar",
        description="Muestra el avatar de un usuario en alta calidad.",
    )
    @app_commands.describe(miembro="Usuario del que quieres ver el avatar")
    async def avatar(
        self, ctx: commands.Context, miembro: Optional[discord.User] = None
    ) -> None:
        await safe_delete_message(ctx)
        target = miembro or ctx.author
        avatar_url = target.display_avatar.url

        embed = discord.Embed(
            title=f"Avatar de {target.display_name}",
            color=discord.Color.blurple(),
        )
        embed.set_image(url=avatar_url)
        embed.set_footer(text=f"Pedido por {ctx.author.display_name}")

        view = discord.ui.View()
        view.add_item(
            discord.ui.Button(
                label="Abrir imagen original",
                url=avatar_url,
                style=discord.ButtonStyle.link,
            )
        )
        await ctx.send(embed=embed, view=view)

    @commands.hybrid_command(
        name="ayuda",
        description="Muestra todos los comandos disponibles del bot.",
    )
    async def ayuda(self, ctx: commands.Context) -> None:
        embed = discord.Embed(
            title="Comandos de GarciaBOT",
            description="Puedes usar comandos con `/` (recomendado) o con prefijo `!` / `$`.",
            color=discord.Color.blurple(),
        )
        embed.add_field(
            name="Media",
            value=(
                "`/foto <nombre>` — Envía una foto (con autocompletado)\n"
                "`/video <nombre>` — Envía un video (con autocompletado)\n"
                "`/aleatorio` — Envía una foto al azar\n"
                "`/lista [tipo]` — Muestra todas las fotos y videos\n"
                "`/subir_foto <nombre> <archivo>` — Guarda una foto nueva (mods)"
            ),
            inline=False,
        )
        embed.add_field(
            name="Juegos",
            value="`/jugar` — Adivina el número (1-10) con botones y pistas",
            inline=False,
        )
        embed.add_field(
            name="Soundboard (Voz)",
            value=(
                "`/sonido <nombre>` — Reproduce un clip en tu canal de voz\n"
                "`/sonidos` — Abre la botonera interactiva del Soundboard\n"
                "`/subir_sonido <nombre> <archivo>` — Sube un clip nuevo (mods)\n"
                "`/salir` — Saca al bot del canal de voz"
            ),
            inline=False,
        )
        embed.add_field(
            name="IA (Gemini)",
            value=(
                "`/hablar <mensaje>` — Platica con la IA del grupo\n"
                "`@GarciaBOT <mensaje>` — También responde si lo mencionas o le contestas\n"
                "`/ia_reset` — Limpia la memoria de la IA en el canal"
            ),
            inline=False,
        )
        embed.add_field(
            name="Utilidades",
            value=(
                "`/say <mensaje>` — El bot repite tu mensaje\n"
                "`/avatar [usuario]` — Muestra el avatar en grande\n"
                "`/normas` — Las normas del server\n"
                "`/garcia` — Clásico del grupo"
            ),
            inline=False,
        )
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(UtilidadesCog(bot))
