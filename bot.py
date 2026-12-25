import os
import re
import time
import discord
from discord.ext import commands, tasks
from dotenv import load_dotenv
from mcstatus import JavaServer

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
SERVER_IP = os.getenv("SERVER_IP")
DISPLAY_IP = os.getenv("DISPLAY_IP", SERVER_IP)
CHANNEL_ID = int(os.getenv("CHANNEL_ID", 0))

MSG_FILE = "/app/data/msg_id.txt" if os.path.exists("/app/data") else "msg_id.txt"

if not TOKEN or not SERVER_IP or not CHANNEL_ID:
    raise ValueError("Ошибка: не заполнены DISCORD_TOKEN, SERVER_IP или CHANNEL_ID в .env!")

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)


def clean_motd(motd_obj) -> str:
    raw_text = motd_obj.to_plain() if hasattr(motd_obj, "to_plain") else str(motd_obj)
    return re.sub(r"§[0-9a-fk-or]", "", raw_text).strip()


def build_embed(is_online: bool, status=None) -> discord.Embed:
    unix_now = int(time.time())
    # <t:...:T> покажет каждому пользователю его локальное время (ЧЧ:ММ:СС),
    # а <t:...:R> покажет "только что / 20 сек. назад"
    update_line = f"🕒 Обновлено: <t:{unix_now}:T> (<t:{unix_now}:R>)"

    if is_online and status:
        embed = discord.Embed(
            title="📊 Мониторинг сервера",
            description=update_line,
            color=discord.Color.green(),
        )
        embed.add_field(name="Статус", value="🟢 **Онлайн**", inline=True)
        embed.add_field(name="Игроки", value=f"👥 **{status.players.online} / {status.players.max}**", inline=True)
        embed.add_field(name="Версия", value=f"⚙️ `1.16.5 - 1.21.11+`", inline=True)
        embed.add_field(name="IP-адрес", value=f"`{DISPLAY_IP}`", inline=False)

        motd_text = clean_motd(status.motd)
        if motd_text:
            embed.add_field(name="Описание (MOTD)", value=f"```{motd_text}```", inline=False)
    else:
        embed = discord.Embed(
            title="📊 Мониторинг сервера",
            description=update_line,
            color=discord.Color.red(),
        )
        embed.add_field(name="Статус", value="🔴 **Оффлайн**", inline=True)
        embed.add_field(name="Игроки", value="👥 **0 / 0**", inline=True)
        embed.add_field(name="IP-адрес", value=f"`{DISPLAY_IP}`", inline=False)
        embed.add_field(
            name="Информация",
            value="Сервер сейчас выключен или недоступен.",
            inline=False,
        )

    embed.set_footer(text="Автообновление каждые 30 сек.")
    return embed


@bot.event
async def on_ready():
    print(f"Бот {bot.user} запущен! Пингую адрес: {SERVER_IP}", flush=True)
    if not update_status_card.is_running():
        update_status_card.start()


@tasks.loop(seconds=30)
async def update_status_card():
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        print("Ошибка: канал не найден! Проверьте CHANNEL_ID.", flush=True)
        return

    try:
        # Пинг сервера
        server = await JavaServer.async_lookup(SERVER_IP, timeout=10.0)
        status = await server.async_status()
        embed = build_embed(is_online=True, status=status)
    except Exception as e:
        print(
            f"[{time.strftime('%H:%M:%S')}] Ошибка ({type(e).__name__}): {e}",
            flush=True,
        )
        embed = build_embed(is_online=False)


    message = None
    if os.path.exists(MSG_FILE):
        with open(MSG_FILE, "r") as f:
            msg_id_str = f.read().strip()
            if msg_id_str.isdigit():
                try:
                    message = await channel.fetch_message(int(msg_id_str))
                except discord.NotFound:
                    message = None

    try:
        if message:
            await message.edit(embed=embed)
        else:
            new_msg = await channel.send(embed=embed)
            os.makedirs(os.path.dirname(os.path.abspath(MSG_FILE)), exist_ok=True)
            with open(MSG_FILE, "w") as f:
                f.write(str(new_msg.id))
    except Exception as e:
        print(f"Ошибка при отправке/редактировании сообщения в Discord: {e}", flush=True)


bot.run(TOKEN)
