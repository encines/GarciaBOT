import random

import discord
from discord.ext import commands


class NumeroButton(discord.ui.Button["AdivinaNumeroView"]):
    def __init__(self, numero: int) -> None:
        super().__init__(
            label=str(numero),
            style=discord.ButtonStyle.secondary,
            row=0 if numero <= 5 else 1,
        )
        self.numero = numero

    async def callback(self, interaction: discord.Interaction) -> None:
        assert self.view is not None
        await self.view.procesar_intento(interaction, self)


class AdivinaNumeroView(discord.ui.View):
    def __init__(self, author_id: int, max_intentos: int = 3) -> None:
        super().__init__(timeout=60.0)
        self.author_id = author_id
        self.secreto = random.randint(1, 10)
        self.intentos_restantes = max_intentos
        self.message: discord.Message | None = None

        for num in range(1, 11):
            self.add_item(NumeroButton(num))

    def _disable_all(self, reveal_secret: bool = False) -> None:
        for item in self.children:
            if isinstance(item, NumeroButton):
                item.disabled = True
                if reveal_secret and item.numero == self.secreto:
                    item.style = discord.ButtonStyle.success

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                "Esta partida no es tuya pa, inicia la tuya con `/jugar`.",
                ephemeral=True,
            )
            return False
        return True

    async def procesar_intento(
        self, interaction: discord.Interaction, button: NumeroButton
    ) -> None:
        if button.numero == self.secreto:
            self._disable_all(reveal_secret=True)
            embed = discord.Embed(
                title="¡Ganaste!",
                description=(
                    f"Lo adivinaste (**{self.secreto}**), ahora eres todo un sigma."
                ),
                color=discord.Color.green(),
            )
            await interaction.response.edit_message(embed=embed, view=self)
            self.stop()
            return

        self.intentos_restantes -= 1
        button.disabled = True
        button.style = discord.ButtonStyle.danger

        if self.intentos_restantes <= 0:
            self._disable_all(reveal_secret=True)
            embed = discord.Embed(
                title="Perdiste pa",
                description=(
                    f"No adivinaste el número **{self.secreto}**, seguramente eres un edgy."
                ),
                color=discord.Color.red(),
            )
            await interaction.response.edit_message(embed=embed, view=self)
            self.stop()
            return

        pista = "más alto ⬆️" if button.numero < self.secreto else "más bajo ⬇️"
        embed = discord.Embed(
            title="Adivina el número (1 - 10)",
            description=(
                f"Fallaste con **{button.numero}**. El número es **{pista}**.\n"
                f"Te quedan **{self.intentos_restantes}** intento(s)."
            ),
            color=discord.Color.gold(),
        )
        await interaction.response.edit_message(embed=embed, view=self)

    async def on_timeout(self) -> None:
        self._disable_all(reveal_secret=True)
        if self.message:
            embed = discord.Embed(
                title="Se acabó el tiempo ⏳",
                description=f"Pero apúrate we. El número era **{self.secreto}**.",
                color=discord.Color.dark_grey(),
            )
            try:
                await self.message.edit(embed=embed, view=self)
            except discord.HTTPException:
                pass


class JuegosCog(commands.Cog, name="Juegos"):
    """Minijuegos interactivos."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.hybrid_command(
        name="jugar",
        description="Adivina el número secreto entre 1 y 10 usando botones.",
    )
    async def jugar(self, ctx: commands.Context) -> None:
        view = AdivinaNumeroView(author_id=ctx.author.id, max_intentos=3)
        embed = discord.Embed(
            title="Adivina el número (1 - 10)",
            description=(
                f"{ctx.author.mention}, elige un número con los botones.\n"
                "Tienes **3 intentos** y 60 segundos."
            ),
            color=discord.Color.blurple(),
        )
        msg = await ctx.send(embed=embed, view=view)
        view.message = msg


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(JuegosCog(bot))
