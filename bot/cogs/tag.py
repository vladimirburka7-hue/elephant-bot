import discord
from discord import app_commands
from discord.ext import commands, tasks
from pathlib import Path

from bot.emojis import EMOJI_DATA, emoji_tag

# ================= НАСТРОЙКИ =================
ALLOWED_USER_ID = 1485861121679294504   # <--- ВПИШИ СЮДА ЧИСЛОВОЙ ID АККАУНТА thep1neyyy
GUILD_ID = 1562151128278507600        # <--- ВПИШИ СЮДА ID ТВОЕГО СЕРВЕРА
TAG_ROLE_ID = 1562151128299216952      # <--- ВПИШИ СЮДА ID РОЛИ @MOUE

BANNER_PATH = Path("assets/assets.tag_banner.png")
GUIDE_PATH = Path("assets/assetstag_guide.png")
# =============================================


def resolve_file(primary: Path, fallback: Path) -> Path | None:
    """Ищет файл по основному пути или в папке assets/ на всякий случай."""
    if primary.exists():
        return primary
    if fallback.exists():
        return fallback
    return None


def get_partial_emoji(key: str) -> discord.PartialEmoji:
    """Берёт кастомный эмодзи из EMOJI_DATA для кнопок."""
    name, emoji_id = EMOJI_DATA[key]
    return discord.PartialEmoji(name=name, id=emoji_id)


def has_server_tag(member: discord.Member, guild_id: int) -> bool:
    """Проверяет, стоит ли у пользователя тег именно этого сервера."""
    pg = getattr(member, "primary_guild", None)
    if pg is None:
        return False
    return bool(pg.identity_enabled and pg.identity_guild_id == guild_id)


def is_thep1neyyy():
    """Проверка, что команду вызвал строго thep1neyyy."""
    async def predicate(interaction: discord.Interaction) -> bool:
        return interaction.user.id == ALLOWED_USER_ID or interaction.user.name == "thep1neyyy"
    return app_commands.check(predicate)


class TagPanelView(discord.ui.LayoutView):
    """Контейнер (Components V2) с баннером, текстом и двумя серыми кнопками."""
    def __init__(self):
        super().__init__(timeout=None)

        # Кнопка 1: Получить роль (серая, с кастомной молнией boost_new)
        claim_btn = discord.ui.Button(
            label="Получить роль",
            style=discord.ButtonStyle.secondary,
            custom_id="moue_tag:claim",
            emoji=get_partial_emoji("boost"),
        )
        claim_btn.callback = self.on_claim

        # Кнопка 2: Инструкция (серая, с кастомным вопросом question)
        guide_btn = discord.ui.Button(
            label="Инструкция",
            style=discord.ButtonStyle.secondary,
            custom_id="moue_tag:guide",
            emoji=get_partial_emoji("question"),
        )
        guide_btn.callback = self.on_guide

        container = discord.ui.Container(
            discord.ui.MediaGallery(
                discord.MediaGalleryItem(media="attachment://tag_banner.png")
            ),
            discord.ui.TextDisplay(
                f"## {emoji_tag('flag')} Роль за тег\n"
                f"Поставьте тег нашего сервера в профиле и нажмите кнопку ниже, чтобы получить роль <@&{TAG_ROLE_ID}>."
            ),
            discord.ui.Separator(spacing=discord.SeparatorSpacing.small),
            discord.ui.ActionRow(claim_btn, guide_btn),
        )
        self.add_item(container)

    async def on_claim(self, interaction: discord.Interaction):
        guild = interaction.guild
        member = interaction.user
        role = guild.get_role(TAG_ROLE_ID)

        if role is None:
            return await interaction.response.send_message(
                f"{emoji_tag('question')} Роль не найдена на сервере. Сообщите администрации.",
                ephemeral=True,
            )

        # Запрашиваем свежие данные юзера через API, чтобы обойти старый кэш Discord
        try:
            fresh_user = await interaction.client.fetch_user(member.id)
            pg = getattr(fresh_user, "primary_guild", None)
            tag_active = bool(pg and pg.identity_enabled and pg.identity_guild_id == guild.id)
        except discord.HTTPException:
            tag_active = has_server_tag(member, guild.id)

        if not tag_active:
            if role in member.roles:
                try:
                    await member.remove_roles(role, reason="Тег сервера не установлен")
                except discord.Forbidden:
                    pass
            return await interaction.response.send_message(
                f"{emoji_tag('question')} **У вас не установлен тег нашего сервера!**\n"
                f"Поставьте тег в профиле сервера (нажмите кнопку **«Инструкция»**, если не знаете как) и попробуйте снова.",
                ephemeral=True,
            )

        if role in member.roles:
            return await interaction.response.send_message(
                f"{emoji_tag('yes')} У вас уже есть роль {role.mention}!",
                ephemeral=True,
            )

        try:
            await member.add_roles(role, reason="Установлен тег сервера")
            await interaction.response.send_message(
                f"{emoji_tag('yes')} Тег подтверждён! Вам выдана роль {role.mention}.",
                ephemeral=True,
            )
        except discord.Forbidden:
            await interaction.response.send_message(
                f"{emoji_tag('question')} У бота недостаточно прав, чтобы выдать роль (поднимите роль бота выше {role.mention}).",
                ephemeral=True,
            )

    async def on_guide(self, interaction: discord.Interaction):
        guide_text = (
            f"### {emoji_tag('question')} Как поставить тег сервера\n"
            f"{emoji_tag('num1')} Нажмите на **название сервера** в левом верхнем углу.\n"
            f"{emoji_tag('num2')} Откройте пункт **«Профиль сервера»** (*Edit Server Profile*).\n"
            f"{emoji_tag('num3')} В разделе **«Тег сервера»** выберите тег **MOUE**.\n"
            f"{emoji_tag('num4')} Нажмите **«Сохранить изменения»**, а затем — кнопку **«Получить роль»**."
        )

        guide_file_path = resolve_file(GUIDE_PATH, Path("assets/tag_guide.png"))
        if guide_file_path:
            file = discord.File(guide_file_path, filename="tag_guide.png")
            await interaction.response.send_message(content=guide_text, file=file, ephemeral=True)
        else:
            await interaction.response.send_message(content=guide_text, ephemeral=True)


class TagCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.enforce_tag_role_loop.start()

    def cog_unload(self):
        self.enforce_tag_role_loop.cancel()

    async def _strip_if_no_tag(self, member: discord.Member):
        """Снимает роль за тег у любого участника (включая админов), если тег снят."""
        if member.bot or member.guild.id != GUILD_ID:
            return
        role = member.guild.get_role(TAG_ROLE_ID)
        if role is None or role not in member.roles:
            return

        if not has_server_tag(member, member.guild.id):
            try:
                await member.remove_roles(role, reason="Снят тег сервера (автопроверка)")
            except discord.Forbidden:
                pass

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        # Мгновенная реакция на изменение профиля или выдачу роли вручную (даже админом)
        await self._strip_if_no_tag(after)

    @commands.Cog.listener()
    async def on_user_update(self, before: discord.User, after: discord.User):
        # Реакция на смену глобального тега в профиле Discord
        guild = self.bot.get_guild(GUILD_ID)
        if guild:
            member = guild.get_member(after.id)
            if member:
                await self._strip_if_no_tag(member)

    @tasks.loop(minutes=2)
    async def enforce_tag_role_loop(self):
        """Страховочная проверка каждые 2 минуты на случай, если событие не дошло."""
        guild = self.bot.get_guild(GUILD_ID)
        if not guild:
            return
        role = guild.get_role(TAG_ROLE_ID)
        if not role:
            return

        for member in list(role.members):
            await self._strip_if_no_tag(member)

    @enforce_tag_role_loop.before_loop
    async def before_loop(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="tag", description="Отправить панель получения роли за тег")
    @is_thep1neyyy()
    async def tag_command(self, interaction: discord.Interaction):
        banner_file_path = resolve_file(BANNER_PATH, Path("assets/tag_banner.png"))
        if not banner_file_path:
            return await interaction.response.send_message(
                f"Файл баннера не найден (`{BANNER_PATH}`). Проверьте, что он загружен в корень проекта.",
                ephemeral=True,
            )

        view = TagPanelView()
        banner_file = discord.File(banner_file_path, filename="tag_banner.png")

        await interaction.channel.send(view=view, file=banner_file)
        await interaction.response.send_message(
            f"{emoji_tag('yes')} Панель роли за тег отправлена!", ephemeral=True
        )

    @tag_command.error
    async def tag_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CheckFailure):
            await interaction.response.send_message(
                f"{emoji_tag('question')} Эта команда доступна только **thep1neyyy**.",
                ephemeral=True,
            )


async def setup(bot: commands.Bot):
    bot.add_view(TagPanelView())
    await bot.add_cog(TagCog(bot))
