import os
import discord
from discord.ext import commands
from datetime import date, timedelta
from sqlalchemy.orm import sessionmaker
from database import HostWindow, Session, SessionStatus, engine
from config import settings
import asyncio

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='/', intents=intents)
SessionLocal = sessionmaker(bind=engine)

# Import utilities
from utils.time_formatting import (
    parse_day_to_date, 
    parse_time_range, 
    format_hour_12,
    format_time_range,
    format_session_display,
    format_date_short,
    validate_time_range,
    is_within_booking_window
)

GUILD_ID = settings.discord_guild_id  # from env (.env), typed as int

@bot.event
async def on_ready():
    # Per-guild commands register instantly; global may take longer.
    try:
        synced = await bot.sync_commands()
        print(f"Synced {len(synced)} command(s). Logged in as {bot.user} ({bot.user.id})")
    except Exception as e:
        print(f"Error syncing commands: {e}")

@bot.slash_command(
    name="host",
    description="Set your availability to host labeling sessions",
    guild_ids=[GUILD_ID],
)
async def host_availability(ctx, day: str, time_range: str):
    """Example: /host tuesday 2pm-6pm"""
    try:
        target_date = parse_day_to_date(day)
        start_hour, end_hour = parse_time_range(time_range)

        # Validate booking window
        if not is_within_booking_window(target_date, settings.max_booking_days_ahead):
            await ctx.respond(
                f"❌ Can only schedule {settings.max_booking_days_ahead} day(s) in advance",
                ephemeral=True,
            )
            return

        # Validate time range
        validate_time_range(start_hour, end_hour)

        # Check for existing availability
        db = SessionLocal()
        existing = (
            db.query(HostWindow)
            .filter(
                HostWindow.host_id == str(ctx.author.id),
                HostWindow.date == target_date,
            )
            .first()
        )

        if existing:
            # Update existing
            existing.start_hour = start_hour
            existing.end_hour = end_hour
            action = "Updated"
        else:
            # Create new
            window = HostWindow(
                host_id=str(ctx.author.id),
                host_name=ctx.author.display_name,
                date=target_date,
                start_hour=start_hour,
                end_hour=end_hour,
            )
            db.add(window)
            action = "Created"

        db.commit()
        db.close()

        # Format response
        formatted_display = format_session_display(target_date, start_hour, end_hour)
        await ctx.respond(f"✅ {action} availability: **{formatted_display}**")

    except ValueError as e:
        await ctx.respond(f"❌ {str(e)}", ephemeral=True)
    except Exception as e:
        await ctx.respond("❌ Something went wrong. Try again.", ephemeral=True)
        print(f"Error in /host: {e}")

@bot.slash_command(
    name="join",
    description="Join a labeling session",
    guild_ids=[GUILD_ID],
)
async def join_session(ctx):
    """Show available slots and let user pick"""
    db = SessionLocal()
    try:
        today = date.today()
        max_date = today + timedelta(days=settings.max_booking_days_ahead)

        # Get available windows
        windows = (
            db.query(HostWindow)
            .filter(HostWindow.date >= today, HostWindow.date <= max_date)
            .order_by(HostWindow.date, HostWindow.start_hour)
            .all()
        )

        # Get existing sessions
        sessions = (
            db.query(Session)
            .filter(
                Session.date >= today,
                Session.date <= max_date,
                Session.status == SessionStatus.BOOKED,
            )
            .all()
        )

        if not windows:
            await ctx.respond("❌ No availability posted yet. Ask hosts to use `/host`!")
            return

        # Create selection view
        view = JoinSessionView(
            windows, sessions, str(ctx.author.id), ctx.author.display_name
        )

        embed = discord.Embed(title="📅 Join a Labeling Session", color=0x2ECC71)
        embed.description = "Select a time slot below:"

        for i, window in enumerate(windows[:10]):  # Limit to 10 options
            # Check if there's already a session for this host/date
            existing_session = next(
                (s for s in sessions if s.host_id == window.host_id and s.date == window.date),
                None,
            )

            if existing_session:
                formatted_display = format_session_display(
                    window.date, existing_session.start_hour, existing_session.end_hour
                )
                participant_count = len(existing_session.participants) + 1  # +1 for host
                embed.add_field(
                    name=formatted_display,
                    value=f"with {window.host_name} • {participant_count} signed up ✅",
                    inline=False,
                )
            else:
                formatted_display = format_session_display(
                    window.date, window.start_hour, window.end_hour
                )
                embed.add_field(
                    name=formatted_display,
                    value=f"with {window.host_name} • available",
                    inline=False,
                )

        await ctx.respond(embed=embed, view=view)

    finally:
        db.close()

@bot.slash_command(
    name="manage",
    description="Manage your hosted sessions",
    guild_ids=[GUILD_ID],
)
async def manage_sessions(ctx):
    """Let hosts cancel their availability"""
    db = SessionLocal()
    try:
        # Get user's windows
        windows = (
            db.query(HostWindow)
            .filter(HostWindow.host_id == str(ctx.author.id), HostWindow.date >= date.today())
            .order_by(HostWindow.date)
            .all()
        )

        if not windows:
            await ctx.respond("❌ You don't have any upcoming availability.", ephemeral=True)
            return

        view = ManageSessionView(windows, str(ctx.author.id))

        embed = discord.Embed(title="🔧 Manage Your Availability", color=0xE67E22)
        embed.description = "Select what to cancel:"

        for window in windows:
            date_str = window.date.strftime("%A %m/%d")
            time_str = f"{format_hour_12(window.start_hour)}–{format_hour_12(window.end_hour)}"
            embed.add_field(
                name=f"{date_str} | {time_str}",
                value="Click below to cancel",
                inline=False,
            )

        await ctx.respond(embed=embed, view=view, ephemeral=True)

    finally:
        db.close()


class JoinSessionView(discord.ui.View):
    def __init__(self, windows, sessions, user_id, user_name):
        super().__init__(timeout=300)
        self.windows = windows
        self.sessions = sessions
        self.user_id = user_id
        self.user_name = user_name

        # Add buttons for each window (up to 10)
        for i, window in enumerate(windows[:10]):
            button = JoinButton(window, i, sessions)
            self.add_item(button)

class JoinButton(discord.ui.Button):
    def __init__(self, window, index, sessions):
        self.window = window
        self.sessions = sessions

        date_str = format_date_short(window.date)
        time_str = format_time_range(window.start_hour, window.end_hour)

        super().__init__(
            label=f"{date_str} {time_str}",
            style=discord.ButtonStyle.primary,
            row=index // 5,  # 5 buttons per row
        )

    async def callback(self, interaction):
        # Handle joining logic here
        # This would create/extend Session records
        # Create Discord Events
        # etc.
        await interaction.response.send_message("Joining session logic here...", ephemeral=True)

class ManageSessionView(discord.ui.View):
    def __init__(self, windows, user_id):
        super().__init__(timeout=300)
        self.windows = windows
        self.user_id = user_id

        for i, window in enumerate(windows):
            button = CancelButton(window, i)
            self.add_item(button)

class CancelButton(discord.ui.Button):
    def __init__(self, window, index):
        self.window = window

        date_str = window.date.strftime("%m/%d")
        super().__init__(
            label=f"Cancel {date_str}",
            style=discord.ButtonStyle.danger,
            row=index // 5,
        )

    async def callback(self, interaction):
        # Handle cancellation logic
        await interaction.response.send_message("Cancellation logic here...", ephemeral=True)

bot.run(settings.discord_token)