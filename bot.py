import os
import json
import re
import math
from dotenv import load_dotenv
import discord
from discord import app_commands

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True

KEYWORDS = ["蠻", "挺", "不賴", "滿", "呃"]
PATTERN = re.compile("((?:" + "|".join(map(re.escape, KEYWORDS)) + ")+)")

DATA_FILE = "data.json"

def load_data():
    """check server toggle and stats"""
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"channels": [], "stats": {}}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

bot_data = load_data()

class KeywordBot(discord.Client):
    def __init__(self):
        super().__init__(
            intents=intents,
            allowed_mentions=discord.AllowedMentions.none()
        )
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.tree.sync()
        print("slash sync ok yay")

client = KeywordBot()

@client.event
async def on_ready():
    print(f"徐或警告已上線：{client.user}")

# /listen 
@client.tree.command(name="listen", description="開啟/關閉這個頻道的徐或警告偵測")
async def listen(interaction: discord.Interaction):
    channel_id = interaction.channel_id
    channels = bot_data.setdefault("channels", [])

    if channel_id in channels:
        channels.remove(channel_id)
        save_data(bot_data)
        await interaction.response.send_message(f"🔇 已**關閉** {interaction.channel.mention} 的徐或警告偵測。")
    else:
        channels.append(channel_id)
        save_data(bot_data)
        await interaction.response.send_message(f"👂 已**開啟** {interaction.channel.mention} 的徐或警告偵測！再打一次 `/listen` 可關閉。")

# /check
@client.tree.command(name="check", description="測試這句話發出去會不會觸發徐或警告")
@app_commands.describe(text="test text")
async def check(interaction: discord.Interaction, text: str):
    if PATTERN.search(text):
        highlighted = PATTERN.sub(r"**\1**", text)
        await interaction.response.send_message(
            f"⚠️ **這句話會觸發徐或警告！** 偵測到違禁詞：\n> {highlighted}",
            # ephemeral=True  
        )
    else:
        await interaction.response.send_message(
            f"✅ **這句話沒毛！** 這句話不會觸發徐或警告：\n> {text}",
            # ephemeral=True
        )

# /rank
class RankView(discord.ui.View):
    def __init__(self, guild: discord.Guild, sorted_stats: list, per_page: int = 5):
        super().__init__(timeout=60)  
        self.guild = guild
        self.sorted_stats = sorted_stats
        self.per_page = per_page
        self.current_page = 0
        self.total_pages = max(1, math.ceil(len(sorted_stats) / per_page))
        self.update_buttons()

    def update_buttons(self):
        self.prev_button.disabled = (self.current_page == 0)
        self.next_button.disabled = (self.current_page >= self.total_pages - 1)

    def create_embed(self):
        start = self.current_page * self.per_page
        end = start + self.per_page
        page_items = self.sorted_stats[start:end]

        embed = discord.Embed(
            title=f"🏆 {self.guild.name} :thinking: 誰觸發了最多次徐或警告？",
            color=discord.Color.orange()
        )

        lines = []
        for idx, (user_id, count) in enumerate(page_items, start=start + 1):
            medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(idx, f"`#{idx}`")
            lines.append(f"{medal} <@{user_id}> — **{count}** 次")

        embed.description = "\n".join(lines)
        embed.set_footer(text=f"第 {self.current_page + 1} / {self.total_pages} 頁 • 共 {len(self.sorted_stats)} 人上榜")
        return embed

    @discord.ui.button(label="上一頁", style=discord.ButtonStyle.secondary)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page -= 1
        self.update_buttons()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    @discord.ui.button(label="下一頁", style=discord.ButtonStyle.primary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page += 1
        self.update_buttons()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

@client.tree.command(name="rank", description="查看本伺服器的徐或警告排行榜")
async def rank(interaction: discord.Interaction):
    all_stats = bot_data.get("stats", {})

    if not all_stats:
        await interaction.response.send_message("目前還沒有人觸發過徐或警告，還蠻了不起的 :joy_cat:")
        return

    sorted_stats = sorted(all_stats.items(), key=lambda x: x[1], reverse=True)
    view = RankView(interaction.guild, sorted_stats, per_page=5)
    await interaction.response.send_message(embed=view.create_embed(), view=view)

# listen events
@client.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    if message.channel.id not in bot_data.get("channels", []):
        return

    content = message.content
    if PATTERN.search(content):
        user_id = str(message.author.id)

        # saving stats
        stats = bot_data.setdefault("stats", {})
        stats[user_id] = stats.get(user_id, 0) + 1
        count = stats[user_id]
        save_data(bot_data)

        highlighted_text = PATTERN.sub(r"**\1**", content)

        reply_msg = (
            f"⚠️ {message.author.mention} **觸發了徐或警告！你已經觸發了 {count} 次徐或警告。**\n"
            f"> {highlighted_text}"
        )
        await message.channel.send(reply_msg)
client.run(TOKEN)