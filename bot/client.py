from __future__ import annotations

import logging
import os

import discord
from discord.ext import commands

from bot.services.storage import init_storage
from bot.ui.containers import ApplicationsPanelView, GuidePanelView

log = logging.getLogger("community_bot")

MAIN_GUILD_ID = 1562151128278507600


class CommunityBot(commands.Bot):
    async def setup_hook(self) -> None:
        init_storage()

        # Загружаем модули
        await self.load_extension("bot.cogs.panels")
        await self.load_extension("bot.cogs.applications")
        await self.load_extension("bot.cogs.welcome")
        await self.load_extension("bot.cogs.market")
        await self.load_extension("bot.cogs.temp_voice")
        await self.load_extension("bot.cogs.moderation")
        await self.load_extension("bot.cogs.media")
        await self.load_extension("bot.cogs.setup_system")
        await self.load_extension("bot.cogs.license")
        await self.load_extension("bot.cogs.staff_panel")

        # Новые модули (Премиум фичи)
        await self.load_extension("bot.cogs.tickets")
        await self.load_extension("bot.cogs.economy")
        await self.load_extension("bot.cogs.reaction_roles")
        await self.load_extension("bot.cogs.tag")

        # Регистрируем постоянные кнопки
        self.add_view(ApplicationsPanelView())
        self.add_view(GuidePanelView())

        # Мгновенная синхронизация всех команд (включая /tag) для твоего сервера
        guild = discord.Object(id=MAIN_GUILD_ID)
        self.tree.copy_global_to(guild=guild)
        synced = await self.tree.sync(guild=guild)
        log.info("Мгновенно синхронизировано %d команд для сервера %s", len(synced), MAIN_GUILD_ID)

        # Глобальная синхронизация
        await self.tree.sync()

    async def on_ready(self) -> None:
        log.info("Бот вошёл в Discord как %s", self.user)


def create_bot() -> CommunityBot:
    intents = discord.Intents.default()
    intents.members = True
    intents.message_content = True
    return CommunityBot(command_prefix="!", intents=intents)
