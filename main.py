import discord
from discord.ext import commands
import os
import random
import asyncio

import secrets_token

intents = discord.Intents.default()
intents.message_content = True
extensiones = ['.jpg', '.jpeg', '.png']

bot = commands.Bot(command_prefix=['$', '!'], intents=intents)

@bot.command()
async def say(ctx, *, message):
    try:
        await ctx.message.delete()
        await ctx.send(message)
    except Exception as e:
        print("Error: ",e)

@bot.command()
async def normas(ctx):
    try:
        await ctx.message.delete()
        await ctx.send("No hay normas pa, haz lo que quieras chavalon", delete_after = 3)

    except Exception as e:
        print("Error: ",e)


@bot.command()
async def aleatorio(ctx):
    try:
        await ctx.message.delete()
        folder_path = "imagenes"
        files = [f for f in os.listdir(folder_path) if os.path.splitext(f)[1].lower() in extensiones]
        if files:
            random_file = random.choice(files)
            file_path = os.path.join(folder_path, random_file)
            await ctx.send(file=discord.File(file_path), delete_after=3)
    except Exception as e:
        print("Error: ",e)


@bot.command()
async def garcia(ctx):
    try:
        await ctx.send("jotisimo ese wey si ono")

    except Exception as e:
        print("Error: ",e)
        
@bot.command()
async def foto(ctx, arg):
    try:
        await ctx.message.delete()
        folder_path = "imagenes"
        filename = f"{arg.lower()}.jpeg"
        file_path = os.path.join(folder_path, filename)
        if os.path.isfile(file_path):
            # Envía la imagen al canal
            await ctx.send(file=discord.File(file_path), delete_after=3)
        else:
            await ctx.send("no se encontro pa", delete_after = 3)
            
    except Exception as e:
        print("Error: ",e)
        
@foto.error
async def error_type(ctx,error):
    if isinstance(error, commands.errors.MissingRequiredArgument):
        await ctx.send("escribe algo wey")
    
@bot.event
async def on_ready():
    print(f'Prendido pa! {bot.user}')
    
@bot.command()
async def video(ctx, arg):
    try:
        await ctx.message.delete()
        folder_path = "videos"
        filename = f"{arg.lower()}.mp4"
        file_path = os.path.join(folder_path, filename)
        if os.path.isfile(file_path):
            # Envía el video al canal
            await ctx.send(file=discord.File(file_path), delete_after=15)
        else:
            await ctx.send("no se encontro pa", delete_after = 3)
            
    except Exception as e:
        print("Error: ",e)
        
@bot.command()
async def jugar(ctx):
    await ctx.send("Escribe un número entre 1 y 10: ")
    def check(message):
        return message.author == ctx.author and message.channel == ctx.channel and message.content.isdigit() and 1 <= int(message.content) <= 10
    # Genera un número aleatorio
    numero_aleatorio = random.randint(1, 10)   
    try:
        # Espera a que el usuario envíe un mensaje
        respuesta = await bot.wait_for('message', check=check, timeout=30.0)  # Tiempo de espera de 30 segundos
        numero_usuario = int(respuesta.content)
        # Compara el número del usuario con el número aleatorio
        if numero_usuario == numero_aleatorio:
            await ctx.send(f"Lo adivinaste ahora eres todo un sigma")
        else:
            await ctx.send(f"no adivinaste el numero {numero_aleatorio}, seguramente eres un edgy")
    
    except asyncio.TimeoutError:
        await ctx.send("pero apurate we")


bot.run(secrets_token.TOKEN)