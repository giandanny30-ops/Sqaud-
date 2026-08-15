import discord
import asyncio
import json
import os
import random
import re
import sys
from discord.ext import commands
from discord import app_commands
from datetime import datetime, timezone, timedelta

# ══════════════════════════════════════════════
#              KONFIGURACIJA
# ══════════════════════════════════════════════
BOT_NAME   = "SQUAD"
VERSION    = "v4.0"
TOKEN      = os.environ.get("DISCORD_TOKEN")
BOT_PREFIX = "."

_LP = 0xE53935  # Crvena za sve embed poruke

try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

# Uklanja Discord blockquote oznake iz svih embed poruka.
# Ovo važi za opise, field vrijednosti, footer i author tekst,
# pa nijedan embed više neće prikazivati neželjeni znak ">".
_ORIGINAL_EMBED_TO_DICT = discord.Embed.to_dict

def _remove_embed_blockquotes(value):
    if isinstance(value, str):
        cleaned = re.sub(r"(?m)^> ?", "", value)
        return re.sub(r"\n{2,}", "\n", cleaned).strip()
    if isinstance(value, list):
        return [_remove_embed_blockquotes(item) for item in value]
    if isinstance(value, dict):
        return {
            key: _remove_embed_blockquotes(item)
            for key, item in value.items()
        }
    return value

def _clean_embed_to_dict(self):
    payload = _ORIGINAL_EMBED_TO_DICT(self)
    return _remove_embed_blockquotes(payload)

discord.Embed.to_dict = _clean_embed_to_dict

# ══════════════════════════════════════════════
#              DATA — JSON fajl
# ══════════════════════════════════════════════
DATA_FILE = "ljubav_data.json"

def load_data() -> dict:
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "relationships": {},
        "stanovi": {},
        "ribolov": {},
        "kanali": {},
        "ekonomija": {},
        "albumi": {},
        "zakletva": {},
        "welcome_greetings": {},
        "support": {},
    }

def save_data(data: dict):
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[ERROR] save_data: {e}")

# ── Ljubavni profil ───────────────────────────
def get_profile(data: dict, uid: int) -> dict:
    key = str(uid)
    if key not in data["relationships"]:
        data["relationships"][key] = {
            "partner_id":   None,
            "status":       None,
            "love":         0,
            "xp":           0,
            "last_sleep":   0,
            "last_srce":    0,
            "last_zagrljaj": 0,
            "last_poljubac": 0,
            "last_izlet":   0,
            "last_vecera":  0,
            "last_putovanje": 0,
            "last_obnova":  0,
            "veza_date":    None,
            "brak_date":    None,
            "prsten":       None,
            "djeca":        [],
            "ljubomora":    0,
            "uspomene":     [],
        }
    p = data["relationships"][key]
    # Dodaj nova polja ako nedostaju (backwards compat)
    defaults = {
        "xp": 0, "last_zagrljaj": 0, "last_poljubac": 0,
        "last_izlet": 0, "last_vecera": 0, "last_putovanje": 0,
        "last_obnova": 0, "djeca": [], "ljubomora": 0, "uspomene": [],
    }
    for k, v in defaults.items():
        if k not in p:
            p[k] = v
    return p

def couple_key(uid1: int, uid2: int) -> str:
    a, b = sorted([uid1, uid2])
    return f"{a}_{b}"

def get_stan(data: dict, uid1: int, uid2: int) -> dict:
    key = couple_key(uid1, uid2)
    if "stanovi" not in data:
        data["stanovi"] = {}
    if key not in data["stanovi"]:
        data["stanovi"][key] = {
            "level": 0,
            "items": [],
            "sobe": {
                "kuhinja":  False,
                "spavaca":  False,
                "kupatilo": False,
                "vrt":      False,
                "bazen":    False,
                "garaza":   False,
            },
            "kuca_kupljena": False,
        }
    s = data["stanovi"][key]
    if "sobe" not in s:
        s["sobe"] = {"kuhinja": False, "spavaca": False, "kupatilo": False,
                     "vrt": False, "bazen": False, "garaza": False}
    if "kuca_kupljena" not in s:
        s["kuca_kupljena"] = False
    return s

# ── Ekonomija profil ──────────────────────────
def get_ekonomija(data: dict, uid: int) -> dict:
    if "ekonomija" not in data:
        data["ekonomija"] = {}
    key = str(uid)
    if key not in data["ekonomija"]:
        data["ekonomija"][key] = {
            "novac":       0,
            "banka":       0,
            "last_rad":    0,
            "last_plata":  0,
            "posao":       "Nezaposlen",
            "inventar":    {},
        }
    e = data["ekonomija"][key]
    defaults = {"banka": 0, "last_plata": 0, "posao": "Nezaposlen", "inventar": {}}
    for k, v in defaults.items():
        if k not in e:
            e[k] = v
    return e

# ── Ribolov profil ────────────────────────────
def get_ribolov(data: dict, uid: int) -> dict:
    key = str(uid)
    if "ribolov" not in data:
        data["ribolov"] = {}
    if key not in data["ribolov"]:
        data["ribolov"][key] = {
            "inventar":     {},
            "coins":        0,
            "ukupno_riba":  0,
            "last_pecanje": 0,
            "najrjedja":    None,
        }
    return data["ribolov"][key]

# ── Kanali ────────────────────────────────────
def get_kanali(data: dict, guild_id: int) -> dict:
    if "kanali" not in data:
        data["kanali"] = {}
    key = str(guild_id)
    if key not in data["kanali"]:
        data["kanali"][key] = {"ljubav": None, "pecanje": None}
    return data["kanali"][key]

def get_welcome(data: dict, guild_id: int) -> dict:
    """Podešavanja welcome sistema po Discord serveru."""
    if "welcome" not in data:
        data["welcome"] = {}
    key = str(guild_id)
    if key not in data["welcome"]:
        data["welcome"][key] = {
            "channel_id": None,
            "pravila_channel_id": None,
            "chat_channel_id": None,
            "music_channel_id": None,
            "pozdrav_channel_id": None,
            "role_id": None,
        }
    cfg = data["welcome"][key]
    defaults = {
        "channel_id": None,
        "pravila_channel_id": None,
        "chat_channel_id": None,
        "music_channel_id": None,
        "pozdrav_channel_id": None,
        "role_id": None,
    }
    for k, v in defaults.items():
        if k not in cfg:
            cfg[k] = v
    return cfg

def get_info(data: dict, guild_id: int) -> dict:
    """Podešavanja informativnog panela po Discord serveru."""
    if "info" not in data:
        data["info"] = {}
    key = str(guild_id)
    if key not in data["info"]:
        data["info"][key] = {
            "channel_id": None,
            "gws_channel_id": None,
            "events_channel_id": None,
        }
    cfg = data["info"][key]
    defaults = {
        "channel_id": None,
        "gws_channel_id": None,
        "events_channel_id": None,
    }
    for k, v in defaults.items():
        if k not in cfg:
            cfg[k] = v
    return cfg

def get_support(data: dict, guild_id: int) -> dict:
    """Podešavanja Staff prijava i ticket sistema po serveru."""
    if "support" not in data:
        data["support"] = {}
    key = str(guild_id)
    if key not in data["support"]:
        data["support"][key] = {
            "staff_channel_id": None,
            "staff_role_id": None,
            "ticket_category_id": None,
            "ticket_panel_channel_id": None,
        }
    cfg = data["support"][key]
    defaults = {
        "staff_channel_id": None,
        "staff_role_id": None,
        "ticket_category_id": None,
        "ticket_panel_channel_id": None,
    }
    for k, v in defaults.items():
        if k not in cfg:
            cfg[k] = v
    return cfg

def now_ts() -> int:
    return int(datetime.now(timezone.utc).timestamp())

# ══════════════════════════════════════════════
#         CHANNEL CHECK
# ══════════════════════════════════════════════
async def check_kanal(ctx: commands.Context, tip: str) -> bool:
    if not ctx.guild:
        return True
    data   = load_data()
    kanali = get_kanali(data, ctx.guild.id)
    dozvola = kanali.get(tip)
    if dozvola is None:
        return True
    if ctx.channel.id != dozvola:
        kanal_obj = ctx.guild.get_channel(dozvola)
        naziv     = kanal_obj.mention if kanal_obj else f"<#{dozvola}>"
        await ctx.send(embed=discord.Embed(
            description=f"> ❌ Ova komanda je dostupna samo u {naziv}!",
            color=_LP
        ))
        return False
    return True

# ══════════════════════════════════════════════
#              POMOCNE FUNKCIJE
# ══════════════════════════════════════════════
def love_bar(love: int, max_love: int = 1000) -> str:
    pct    = min(love / max_love, 1.0)
    filled = int(pct * 15)
    empty  = 15 - filled
    return f"{'💗' * filled}{'🤍' * empty} **{love}/{max_love}**"

def xp_bar(xp: int, max_xp: int = 500) -> str:
    pct    = min(xp / max_xp, 1.0)
    filled = int(pct * 10)
    empty  = 10 - filled
    return f"{'⭐' * filled}{'▫️' * empty} **{xp}/{max_xp} XP**"

# ── Level sistem za parove ────────────────────
PARA_LEVELI = [
    (1,   0,    "❤️ Poznanici"),
    (2,   100,  "❤️ Zaljubljeni"),
    (3,   300,  "❤️ Par"),
    (4,   600,  "💍 Vjerenici"),
    (5,   1000, "💍 Bračni par"),
    (6,   2000, "💰 Bogati par"),
    (7,   3500, "🏆 Legendarni par"),
    (8,   5000, "👑 Kraljevski par"),
    (9,   7500, "🌟 Besmrtna ljubav"),
    (10,  10000,"✨ Soulmates"),
]

def get_level(xp: int) -> tuple:
    current = PARA_LEVELI[0]
    for lvl in PARA_LEVELI:
        if xp >= lvl[1]:
            current = lvl
    next_lvl = None
    for lvl in PARA_LEVELI:
        if lvl[1] > xp:
            next_lvl = lvl
            break
    return current, next_lvl

def add_xp(data: dict, uid1: int, uid2: int, amount: int):
    for uid in [uid1, uid2]:
        p = get_profile(data, uid)
        p["xp"] = p.get("xp", 0) + amount

def cd_txt(proslo: int, limit: int) -> str:
    if proslo >= limit:
        return "✅ Dostupno"
    pre = limit - proslo
    h   = pre // 3600
    m   = (pre % 3600) // 60
    s   = pre % 60
    if h > 0:
        return f"⏳ {h}h {m}m"
    elif m > 0:
        return f"⏳ {m}m {s}s"
    return f"⏳ {s}s"

# ══════════════════════════════════════════════
#         PRSTENOVI — 7 tierova
# ══════════════════════════════════════════════
PRSTENOVI = [
    {"id": 1, "naziv": "Common Ring",    "emoji": "💍", "love": 0,    "opis": "Običan prsten, ali pun ljubavi."},
    {"id": 2, "naziv": "Uncommon Ring",  "emoji": "💙", "love": 150,  "opis": "Malo posebniji — za malo posebniju vezu."},
    {"id": 3, "naziv": "Rare Ring",      "emoji": "💜", "love": 300,  "opis": "Rijedak prsten za rijetku ljubav."},
    {"id": 4, "naziv": "Epic Ring",      "emoji": "⚡", "love": 500,  "opis": "Epska ljubav zaslužuje epski prsten!"},
    {"id": 5, "naziv": "Mythical Ring",  "emoji": "🌟", "love": 700,  "opis": "Mitska ljubav — kao iz priče."},
    {"id": 6, "naziv": "Legendary Ring", "emoji": "👑", "love": 900,  "opis": "Legendarno! Samo rijetki dostižu ovo."},
    {"id": 7, "naziv": "Fabled Ring",    "emoji": "✨", "love": 1000, "opis": "Savršena ljubav. Nema višeg nivoa."},
]

def get_best_prsten(love: int) -> dict:
    best = PRSTENOVI[0]
    for p in PRSTENOVI:
        if love >= p["love"]:
            best = p
    return best

# ══════════════════════════════════════════════
#         EKONOMIJA — Predmeti i tržište
# ══════════════════════════════════════════════
MARKET_ITEMS = {
    # Ljubavni pokloni
    "ruza":       {"naziv": "Ruža",          "emoji": "🌹", "cijena": 50,   "opis": "Klasični romantični poklon.", "kategorija": "poklon"},
    "ogrlica":    {"naziv": "Ogrlica",        "emoji": "📿", "cijena": 200,  "opis": "Elegantna ogrlica.", "kategorija": "poklon"},
    "sat":        {"naziv": "Sat",            "emoji": "⌚", "cijena": 500,  "opis": "Luksuzni sat.", "kategorija": "poklon"},
    "parfem":     {"naziv": "Parfem",         "emoji": "🌸", "cijena": 150,  "opis": "Mirisni parfem.", "kategorija": "poklon"},
    "cokolada":   {"naziv": "Čokolada",       "emoji": "🍫", "cijena": 30,   "opis": "Slatki poklon.", "kategorija": "poklon"},
    "plisana":    {"naziv": "Plišana igračka","emoji": "🧸", "cijena": 80,   "opis": "Mekana i slatka.", "kategorija": "poklon"},
    # Luksuz
    "auto":       {"naziv": "Automobil",      "emoji": "🚗", "cijena": 5000, "opis": "Luksuzni automobil.", "kategorija": "luksuz"},
    "jahta":      {"naziv": "Jahta",          "emoji": "⛵", "cijena": 20000,"opis": "Privatna jahta.", "kategorija": "luksuz"},
    # Kuca
    "kuca":       {"naziv": "Kuća",           "emoji": "🏠", "cijena": 10000,"opis": "Lijepa porodična kuća.", "kategorija": "nekretnina"},
    # Sobe
    "kuhinja":    {"naziv": "Kuhinja",        "emoji": "🍳", "cijena": 500,  "opis": "Opremljena kuhinja.", "kategorija": "soba"},
    "spavaca":    {"naziv": "Spavaća soba",   "emoji": "🛏️", "cijena": 400,  "opis": "Udobna spavaća soba.", "kategorija": "soba"},
    "kupatilo":   {"naziv": "Kupatilo",       "emoji": "🛁", "cijena": 300,  "opis": "Moderno kupatilo.", "kategorija": "soba"},
    "vrt":        {"naziv": "Vrt",            "emoji": "🌿", "cijena": 600,  "opis": "Prelijep vrt.", "kategorija": "soba"},
    "bazen":      {"naziv": "Bazen",          "emoji": "🏊", "cijena": 2000, "opis": "Privatni bazen.", "kategorija": "soba"},
    "garaza":     {"naziv": "Garaža",         "emoji": "🏗️", "cijena": 800,  "opis": "Prostrana garaža.", "kategorija": "soba"},
}

POSLOVI = [
    {"naziv": "Konobar/ica",   "plata_min": 80,  "plata_max": 150, "rad_min": 60,  "rad_max": 120},
    {"naziv": "Prodavač/ica",  "plata_min": 100, "plata_max": 200, "rad_min": 80,  "rad_max": 150},
    {"naziv": "Vozač/ica",     "plata_min": 120, "plata_max": 220, "rad_min": 100, "rad_max": 180},
    {"naziv": "Programer/ka",  "plata_min": 300, "plata_max": 600, "rad_min": 150, "rad_max": 300},
    {"naziv": "Doktor/ica",    "plata_min": 400, "plata_max": 800, "rad_min": 200, "rad_max": 400},
    {"naziv": "Direktor/ica",  "plata_min": 600, "plata_max": 1200,"rad_min": 300, "rad_max": 600},
]

# ══════════════════════════════════════════════
#         RIBOLOV SISTEM
# ══════════════════════════════════════════════
RIBE = [
    ("cizma",       "Stara Cizma",     "👟",  0,    30,  "Đubre"),
    ("kesa",        "Plastična Kesa",  "🛍️",  0,    25,  "Đubre"),
    ("sardina",     "Sardina",         "🐟",  5,    20,  "Obična"),
    ("saran",       "Šaran",           "🐠",  15,   12,  "Uobičajena"),
    ("smudj",       "Smudž",           "🐡",  35,   6,   "Rijetka"),
    ("som",         "Som",             "🦈",  80,   4,   "Epska"),
    ("hobotnica",   "Hobotnica",       "🐙",  200,  2,   "Mitska"),
    ("lignja",      "Lignja Diva",     "🦑",  500,  0.8, "Legendarna"),
    ("kit",         "Zlatni Kit",      "🐋",  2000, 0.2, "Bajkovita"),
]

RARITET_EMOJI = {
    "Đubre":      "🗑️", "Obična": "⬜", "Uobičajena": "🟩",
    "Rijetka":    "🟦", "Epska":  "🟪", "Mitska":     "🌟",
    "Legendarna": "👑", "Bajkovita": "✨",
}
RARITET_POREDAK = ["Đubre","Obična","Uobičajena","Rijetka","Epska","Mitska","Legendarna","Bajkovita"]

def pecaj_ribu() -> dict:
    ukupno = sum(r[4] for r in RIBE)
    roll   = random.uniform(0, ukupno)
    kum    = 0
    for r in RIBE:
        kum += r[4]
        if roll <= kum:
            return {"id": r[0], "naziv": r[1], "emoji": r[2], "coins": r[3], "raritet": r[5]}
    r = RIBE[0]
    return {"id": r[0], "naziv": r[1], "emoji": r[2], "coins": r[3], "raritet": r[5]}

def riba_po_id(rid: str) -> dict | None:
    for r in RIBE:
        if r[0] == rid:
            return {"id": r[0], "naziv": r[1], "emoji": r[2], "coins": r[3], "raritet": r[5]}
    return None

def ribar_nivo(ukupno: int) -> tuple:
    pragovi = [0, 10, 25, 50, 100, 200, 400, 700, 1000, 1500, 2000]
    nivo = 1
    for i, p in enumerate(pragovi):
        if ukupno >= p:
            nivo = i + 1
    sljedeci = pragovi[min(nivo, len(pragovi)-1)] if nivo < len(pragovi) else None
    return nivo, sljedeci

PECANJE_PORUKE = [
    "Bacaš udicu u dubinu...",
    "Sjeđiš mirno i čekaš ribu...",
    "Voda je mirna kao ogledalo...",
    "Osjećaš kako nešto vuče...",
]
PECANJE_PROMASI = [
    "Riba je ukrala mamac! Ne boj se, sljedeći put ćeš uhvatiti nešto!",
    "Vidio/la si veliku ribu ali je pobjegla...",
    "Niću udica, niću riba. Budi strpljiv/a!",
]

# ══════════════════════════════════════════════
#     DJEČIJA IMENA
# ══════════════════════════════════════════════
DJECIJA_IMENA_M = [
    "Luka", "Marko", "Nikola", "Stefan", "Aleksa", "David", "Filip", "Ivan",
    "Jovan", "Milan", "Ognjen", "Petar", "Rastko", "Sava", "Vuk"
]
DJECIJA_IMENA_Z = [
    "Ana", "Mia", "Sara", "Nina", "Lena", "Sofia", "Maja", "Lea",
    "Jana", "Tara", "Una", "Iva", "Mila", "Nora", "Petra"
]

# ══════════════════════════════════════════════
#              BOT SETUP
# ══════════════════════════════════════════════
intents = discord.Intents.default()
intents.message_content = True
intents.members         = True
intents.reactions       = True

bot = commands.Bot(command_prefix=BOT_PREFIX, intents=intents, help_command=None)

# Pamti welcome poruke koje su već dobile jednu dobrodošlicu.
# Svaka welcome poruka može imati samo jedan uspješan klik.
WELCOME_GREETINGS = set()
WELCOME_GREETING_LOCK = asyncio.Lock()
PERSISTENT_VIEWS_REGISTERED = False

class WelcomeView(discord.ui.View):
    """Dugmad koja se prikazuju ispod welcome poruke."""

    def __init__(
        self,
        novi_clan_id: int,
        music_channel_id: int = None,
        guild_id: int = None,
        pozdrav_channel_id: int = None,
    ):
        super().__init__(timeout=None)
        self.novi_clan_id = novi_clan_id
        self.pozdrav_channel_id = pozdrav_channel_id

        if music_channel_id and guild_id:
            self.add_item(discord.ui.Button(
                label="play music",
                emoji="🎀",
                style=discord.ButtonStyle.link,
                url=f"https://discord.com/channels/{guild_id}/{music_channel_id}",
            ))
        else:
            self.add_item(discord.ui.Button(
                label="play music",
                emoji="🎀",
                style=discord.ButtonStyle.secondary,
                disabled=True,
            ))

    @discord.ui.button(
        label="Poželi dobrodošlicu",
        emoji="🐱",
        style=discord.ButtonStyle.secondary,
        custom_id="squad_welcome_greet",
    )
    async def pozeli_dobrodoslicu(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if interaction.user.bot:
            await interaction.response.send_message(
                "Botovi ne mogu slati dobrodošlice.", ephemeral=True
            )
            return

        message_id = interaction.message.id
        async with WELCOME_GREETING_LOCK:
            data = load_data()
            saved_greetings = data.setdefault("welcome_greetings", {})
            if message_id in WELCOME_GREETINGS or str(message_id) in saved_greetings:
                await interaction.response.send_message(
                    "🌹 Dobrodošlicu je već poslala druga osoba. "
                    "Ovo dugme može biti iskorišteno samo jednom.",
                    ephemeral=True,
                )
                return

            WELCOME_GREETINGS.add(message_id)
            saved_greetings[str(message_id)] = {
                "user_id": interaction.user.id,
                "guild_id": interaction.guild.id if interaction.guild else None,
                "timestamp": now_ts(),
            }
            save_data(data)

            # Odmah ugasi dugme na originalnoj poruci.
            for child in self.children:
                if isinstance(child, discord.ui.Button) and child.custom_id == "squad_welcome_greet":
                    child.disabled = True
            try:
                await interaction.message.edit(view=self)
            except discord.HTTPException:
                pass

        target = interaction.guild.get_member(self.novi_clan_id) if interaction.guild else None
        target_mention = target.mention if target else f"<@{self.novi_clan_id}>"
        guild_name = interaction.guild.name if interaction.guild else "server"

        await interaction.response.send_message(
            "✅ Hvala! Tvoja dobrodošlica je uspješno poslana. "
            "Dugme je sada iskorišteno i više niko ne može kliknuti na njega.",
            ephemeral=True,
        )
        output_channel = interaction.channel
        if interaction.guild and self.pozdrav_channel_id:
            configured_channel = interaction.guild.get_channel(self.pozdrav_channel_id)
            if configured_channel and hasattr(configured_channel, "send"):
                output_channel = configured_channel

        if output_channel:
            embed = discord.Embed(
                title="🌹 Dobrodošlica je poslata!",
                description=(
                    f"> 🌹 **{interaction.user.display_name}** je poslao/la "
                    f"dobrodošlicu {target_mention} na **{guild_name}**! 🌿\n"
                    f">\n"
                    f"> Prva osoba koja je kliknula dugme poželjela je dobrodošlicu "
                    f"novom članu."
                ),
                color=_LP,
            )
            embed.set_footer(
                text=f"{BOT_NAME} {VERSION} • dobrodošlica"
            )
            await output_channel.send(embed=embed)

class InfoView(discord.ui.View):
    """Dugmad za detaljne informacije o serveru."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Info",
        emoji="ℹ️",
        style=discord.ButtonStyle.secondary,
        custom_id="squad_info_details",
    )
    async def info_details(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if interaction.guild is None:
            await interaction.response.send_message(
                "Ova opcija radi samo na serveru.", ephemeral=True
            )
            return

        data = load_data()
        cfg = get_info(data, interaction.guild.id)
        embed = discord.Embed(
            title=f"ℹ️ Informacije — {interaction.guild.name}",
            description=(
                "> Dobrodošao/la na naš server! Ovdje možeš upoznati nove ljude, "
                "zabaviti se i učestvovati u raznim aktivnostima."
            ),
            color=_LP,
        )
        embed.add_field(
            name="📜 Pravila servera",
            value=(
                "> • Poštuj sve članove i osoblje.\n"
                "> • Bez vrijeđanja, spama i nepotrebnog tagovanja.\n"
                "> • Bez reklama i nepoželjnog sadržaja.\n"
                "> • Koristi odgovarajuće kanale za odgovarajuće teme.\n"
                "> • Poštuj Discord pravila i odluke osoblja."
            ),
            inline=False,
        )
        embed.add_field(
            name="🏠 O serveru",
            value=(
                f"> **{interaction.guild.name}** je zajednica za druženje, "
                "razgovor i zabavu.\n"
                f"> Trenutno imamo **{interaction.guild.member_count or '?'}** članova."
            ),
            inline=False,
        )
        embed.add_field(
            name="🎮 Kako da se zabaviš",
            value=(
                "> `.pomoc` — sve komande bota\n"
                "> `.veza @Korisnik` — ljubavni sistem\n"
                "> `.rad` i `.market` — virtuelna ekonomija\n"
                "> `.pecanje` — ribolov i skupljanje coina\n"
                "> `.topljubav`, `.topbogati` i `.top-ribar` — rang-liste\n"
                "> Prati razgovore, upoznaj ekipu i učestvuj u eventima!"
            ),
            inline=False,
        )
        if cfg.get("events_channel_id"):
            embed.add_field(
                name="📅 Eventi",
                value=f"> Najave i detalji: <#{cfg['events_channel_id']}>",
                inline=False,
            )
        if interaction.guild.icon:
            embed.set_thumbnail(url=interaction.guild.icon.url)
        embed.set_footer(text=f"{BOT_NAME} {VERSION} • informacije")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(
        label="GWS & Events",
        emoji="🎉",
        style=discord.ButtonStyle.secondary,
        custom_id="squad_info_gws_events",
    )
    async def gws_events(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if interaction.guild is None:
            await interaction.response.send_message(
                "Ova opcija radi samo na serveru.", ephemeral=True
            )
            return

        data = load_data()
        cfg = get_info(data, interaction.guild.id)
        gws = f"<#{cfg['gws_channel_id']}>" if cfg.get("gws_channel_id") else "nije podešen"
        events = f"<#{cfg['events_channel_id']}>" if cfg.get("events_channel_id") else "nije podešen"

        embed = discord.Embed(
            title="🎉 Giveaways & Events",
            description=(
                "> Ovdje možeš pratiti nagradne igre, server evente i posebne objave.\n"
                ">\n"
                "> Uključi obavještenja na kanalima kako ne bi propustio/la novu objavu."
            ),
            color=_LP,
        )
        embed.add_field(
            name="🎁 Giveaways",
            value=f"> Aktivni giveaway-i i nagrade: {gws}",
            inline=False,
        )
        embed.add_field(
            name="📅 Events",
            value=f"> Događaji i takmičenja: {events}",
            inline=False,
        )
        embed.add_field(
            name="💡 Kako učestvovati",
            value=(
                "> Pročitaj uslove u objavi, klikni traženu reakciju ili dugme "
                "i prati rok za prijavu."
            ),
            inline=False,
        )
        embed.set_footer(text=f"{BOT_NAME} {VERSION} • GWS & Events")
        await interaction.response.send_message(embed=embed, ephemeral=True)

class StaffApplicationModal(discord.ui.Modal, title="Staff prijava"):
    godine = discord.ui.TextInput(
        label="Koliko imaš godina?",
        placeholder="Npr. 18",
        max_length=3,
        required=True,
    )
    iskustvo = discord.ui.TextInput(
        label="Prethodno iskustvo",
        placeholder="Napiši ukratko gdje si ranije bio/bila staff.",
        style=discord.TextStyle.paragraph,
        max_length=800,
        required=True,
    )
    motivacija = discord.ui.TextInput(
        label="Zašto želiš biti staff?",
        placeholder="Šta bi donio/donijela našem serveru?",
        style=discord.TextStyle.paragraph,
        max_length=1000,
        required=True,
    )
    aktivnost = discord.ui.TextInput(
        label="Aktivnost i dostupnost",
        placeholder="Koliko često si online i kada si dostupan/dostupna?",
        style=discord.TextStyle.paragraph,
        max_length=800,
        required=True,
    )

    async def on_submit(self, interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message(
                "Ova prijava se može poslati samo na serveru.", ephemeral=True
            )
            return

        data = load_data()
        cfg = get_support(data, interaction.guild.id)
        channel_id = cfg.get("staff_channel_id")
        staff_channel = interaction.guild.get_channel(channel_id) if channel_id else None
        if staff_channel is None or not hasattr(staff_channel, "send"):
            await interaction.response.send_message(
                "Staff prijave trenutno nisu podešene. Obrati se administratoru.",
                ephemeral=True,
            )
            return

        embed = discord.Embed(
            title="📋 Nova Staff prijava",
            description=(
                f"Prijava korisnika {interaction.user.mention} "
                f"(**{interaction.user.display_name}**)"
            ),
            color=_LP,
        )
        embed.add_field(name="📌 Godine", value=str(self.godine.value), inline=True)
        embed.add_field(name="🕒 Aktivnost", value=str(self.aktivnost.value), inline=False)
        embed.add_field(name="🎓 Prethodno iskustvo", value=str(self.iskustvo.value), inline=False)
        embed.add_field(name="💡 Motivacija", value=str(self.motivacija.value), inline=False)
        embed.set_footer(text=f"{BOT_NAME} {VERSION} • Staff prijava")

        staff_role = interaction.guild.get_role(cfg.get("staff_role_id")) if cfg.get("staff_role_id") else None
        content = staff_role.mention if staff_role else None
        try:
            await staff_channel.send(content=content, embed=embed)
        except discord.Forbidden:
            await interaction.response.send_message(
                "Ne mogu poslati prijavu u staff kanal. Provjeri dozvole bota.",
                ephemeral=True,
            )
            return
        except discord.HTTPException:
            await interaction.response.send_message(
                "Prijava nije mogla biti poslata. Pokušaj ponovo.",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            "✅ Prijava je poslata staff timu. Hvala ti!",
            ephemeral=True,
        )

class StaffPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Staff Apply",
        emoji="📋",
        style=discord.ButtonStyle.danger,
        custom_id="squad_staff_apply",
    )
    async def staff_apply(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if interaction.user.bot:
            await interaction.response.send_message(
                "Botovi ne mogu slati prijave.", ephemeral=True
            )
            return
        await interaction.response.send_modal(StaffApplicationModal())

class TicketCloseView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Zatvori tiket",
        emoji="🔒",
        style=discord.ButtonStyle.danger,
        custom_id="squad_ticket_close",
    )
    async def close_ticket(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if interaction.guild is None or interaction.channel is None:
            await interaction.response.send_message(
                "Ovaj tiket više nije dostupan.", ephemeral=True
            )
            return

        topic = getattr(interaction.channel, "topic", "") or ""
        owner_id = None
        if topic.startswith("squad-ticket:"):
            try:
                owner_id = int(topic.split(":", 1)[1])
            except (TypeError, ValueError):
                owner_id = None

        data = load_data()
        cfg = get_support(data, interaction.guild.id)
        staff_role = (
            interaction.guild.get_role(cfg.get("staff_role_id"))
            if cfg.get("staff_role_id")
            else None
        )
        is_staff = (
            interaction.user.guild_permissions.administrator
            or interaction.user.guild_permissions.manage_channels
            or (staff_role is not None and staff_role in getattr(interaction.user, "roles", []))
        )
        if owner_id != interaction.user.id and not is_staff:
            await interaction.response.send_message(
                "Samo vlasnik ticketa ili staff može zatvoriti ovaj tiket.",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            "🔒 Tiket se zatvara...", ephemeral=True
        )
        await asyncio.sleep(1)
        try:
            await interaction.channel.delete(reason="SQUAD ticket zatvoren")
        except discord.Forbidden:
            pass

class TicketPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Otvori Tiket",
        emoji="🎫",
        style=discord.ButtonStyle.danger,
        custom_id="squad_ticket_open",
    )
    async def open_ticket(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if interaction.guild is None:
            await interaction.response.send_message(
                "Ticketi rade samo na serveru.", ephemeral=True
            )
            return

        existing = next(
            (
                channel
                for channel in interaction.guild.text_channels
                if (getattr(channel, "topic", "") or "") == f"squad-ticket:{interaction.user.id}"
            ),
            None,
        )
        if existing:
            await interaction.response.send_message(
                f"Već imaš otvoren tiket: {existing.mention}",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)
        data = load_data()
        cfg = get_support(data, interaction.guild.id)
        category = (
            interaction.guild.get_channel(cfg.get("ticket_category_id"))
            if cfg.get("ticket_category_id")
            else getattr(interaction.channel, "category", None)
        )
        staff_role = (
            interaction.guild.get_role(cfg.get("staff_role_id"))
            if cfg.get("staff_role_id")
            else None
        )
        safe_name = re.sub(
            r"[^a-z0-9-]+",
            "-",
            interaction.user.name.lower(),
        ).strip("-")[:20] or str(interaction.user.id)
        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(
                view_channel=False
            ),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
            ),
        }
        if staff_role:
            overwrites[staff_role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_messages=True,
            )
        if interaction.guild.me:
            overwrites[interaction.guild.me] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True,
                manage_messages=True,
            )

        try:
            ticket_channel = await interaction.guild.create_text_channel(
                name=f"ticket-{safe_name}",
                category=category if isinstance(category, discord.CategoryChannel) else None,
                overwrites=overwrites,
                topic=f"squad-ticket:{interaction.user.id}",
                reason="SQUAD ticket otvoren",
            )
        except discord.Forbidden:
            await interaction.edit_original_response(
                content="Ne mogu otvoriti tiket. Provjeri Manage Channels dozvolu bota."
            )
            return
        except discord.HTTPException:
            await interaction.edit_original_response(
                content="Ticket nije mogao biti otvoren. Pokušaj ponovo."
            )
            return

        embed = discord.Embed(
            title="🎫 Otvoren tiket",
            description=(
                f"Dobrodošao/la {interaction.user.mention}.\n"
                "Napiši kako možemo pomoći i sačekaj odgovor staff tima."
            ),
            color=_LP,
        )
        embed.set_footer(text=f"{BOT_NAME} • Ticket Sistem")
        staff_mention = staff_role.mention if staff_role else None
        await ticket_channel.send(
            content=staff_mention,
            embed=embed,
            view=TicketCloseView(),
        )
        await interaction.edit_original_response(
            content=f"✅ Tvoj tiket je otvoren: {ticket_channel.mention}"
        )

# ══════════════════════════════════════════════
#              EVENTS
# ══════════════════════════════════════════════
@bot.event
async def on_ready():
    global PERSISTENT_VIEWS_REGISTERED
    await bot.tree.sync()
    if not PERSISTENT_VIEWS_REGISTERED:
        bot.add_view(InfoView())
        bot.add_view(StaffPanelView())
        bot.add_view(TicketPanelView())
        bot.add_view(TicketCloseView())
        PERSISTENT_VIEWS_REGISTERED = True
    print(f"[{BOT_NAME} {VERSION}] Prijavljen kao {bot.user} ({bot.user.id})")
    print(f"[{BOT_NAME} {VERSION}] Prefix: '{BOT_PREFIX}' | Svi sistemi aktivni!")

@bot.event
async def on_member_join(member: discord.Member):
    """Šalje welcome poruku u kanal koji je admin podesio."""
    data = load_data()
    cfg = get_welcome(data, member.guild.id)
    channel_id = cfg.get("channel_id")
    if not channel_id:
        return

    channel = member.guild.get_channel(channel_id)
    if channel is None or not hasattr(channel, "send"):
        print(
            f"[WELCOME] Kanal {channel_id} nije pronađen na serveru "
            f"{member.guild.id}."
        )
        return

    def mention(channel_key: str, fallback: str) -> str:
        channel_value = cfg.get(channel_key)
        return f"<#{channel_value}>" if channel_value else fallback

    pravila = mention("pravila_channel_id", "#pravila")
    chat = mention("chat_channel_id", "#chat")
    music = mention("music_channel_id", "#music")
    sada = datetime.now(timezone.utc).strftime("%H:%M")

    embed = discord.Embed(
        description=(
            f"🌸 Dobrodošao/la {member.mention} na 🥂 **{member.guild.name}**! 🌿\n"
            f"\n"
            f"🌿 Pročitaj {pravila} i {chat}.\n"
            f"\n"
            f"💗 **Dobrodošao/la na party** — uzmi {chat}.\n"
            f"🎶 Klikni na **PLAY** i ukrasi profil!\n"
            f"\n"
            f"Sada nas je **{member.guild.member_count or '?'}** članova!"
        ),
        color=_LP,
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text=f"{BOT_NAME} {VERSION} • danas u {sada}")

    view = WelcomeView(
        member.id,
        cfg.get("music_channel_id"),
        member.guild.id,
        cfg.get("pozdrav_channel_id"),
    )
    try:
        await channel.send(embed=embed, view=view)
    except discord.Forbidden:
        print(f"[WELCOME] Bot nema dozvolu za slanje u kanal {channel_id}.")
        return
    except discord.HTTPException as e:
        print(f"[WELCOME] Discord greška za kanal {channel_id}: {e}")
        return

    role_id = cfg.get("role_id")
    if role_id:
        role = member.guild.get_role(role_id)
        if role:
            try:
                await member.add_roles(role, reason="SQUAD welcome automatska uloga")
            except discord.Forbidden:
                print(f"[WELCOME] Bot ne može dodijeliti ulogu {role_id}.")

@bot.event
async def on_command_error(ctx: commands.Context, error):
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(embed=discord.Embed(
            description="> ❌ Nedostaje argument. Ukucaj `.pomoc` za pomoć.",
            color=_LP
        ))
    elif isinstance(error, commands.MemberNotFound):
        await ctx.send(embed=discord.Embed(
            description="> ❌ Korisnik nije pronađen.",
            color=_LP
        ))
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send(embed=discord.Embed(
            description="> ❌ Nemaš dozvolu za ovu komandu!",
            color=_LP
        ))
    elif isinstance(error, commands.CommandNotFound):
        pass
    else:
        print(f"[ERROR] {error}")

# ══════════════════════════════════════════════
#   /setkanal — Admin
# ══════════════════════════════════════════════
@bot.tree.command(name="setkanal", description="[ADMIN] Postavi kanal za ljubavne ili ribolov komande")
@app_commands.describe(tip="Vrsta komandi: ljubav ili pecanje", kanal="Kanal u kome će komande biti dostupne")
@app_commands.choices(tip=[
    app_commands.Choice(name="ljubav",  value="ljubav"),
    app_commands.Choice(name="pecanje", value="pecanje"),
])
@app_commands.default_permissions(administrator=True)
async def setkanal(interaction: discord.Interaction, tip: str, kanal: discord.TextChannel):
    data   = load_data()
    kanali = get_kanali(data, interaction.guild.id)
    kanali[tip] = kanal.id
    save_data(data)
    naziv_tip = "Ljubavne komande" if tip == "ljubav" else "Ribolov komande"
    await interaction.response.send_message(embed=discord.Embed(
        title="✅ Kanal podešen",
        description=f"> **{naziv_tip}** su sada dostupne samo u {kanal.mention}!",
        color=_LP
    ))

@bot.tree.command(name="ukloni-kanal", description="[ADMIN] Ukloni ograničenje kanala")
@app_commands.describe(tip="Vrsta komandi: ljubav ili pecanje")
@app_commands.choices(tip=[
    app_commands.Choice(name="ljubav",  value="ljubav"),
    app_commands.Choice(name="pecanje", value="pecanje"),
])
@app_commands.default_permissions(administrator=True)
async def ukloni_kanal(interaction: discord.Interaction, tip: str):
    data   = load_data()
    kanali = get_kanali(data, interaction.guild.id)
    kanali[tip] = None
    save_data(data)
    naziv_tip = "Ljubavne komande" if tip == "ljubav" else "Ribolov komande"
    await interaction.response.send_message(embed=discord.Embed(
        description=f"> ✅ Ograničenje za **{naziv_tip}** je uklonjeno. Komande su dostupne svuda.",
        color=_LP
    ))

# ══════════════════════════════════════════════
#   WELCOME SISTEM — Admin podešavanja
# ══════════════════════════════════════════════
@bot.tree.command(name="welcome-podesi", description="[ADMIN] Podesi welcome kanale i automatsku ulogu")
@app_commands.describe(
    kanal="Kanal u koji se šalje welcome poruka",
    pravila="Kanal sa pravilima (opcionalno)",
    chat="Glavni/chat kanal (opcionalno)",
    music="Kanal za music dugme (opcionalno)",
    pozdrav="Kanal za poruke nakon klika na Poželi dobrodošlicu (opcionalno)",
    uloga="Uloga koja se automatski dodjeljuje novom članu (opcionalno)",
)
@app_commands.default_permissions(administrator=True)
async def welcome_podesi(
    interaction: discord.Interaction,
    kanal: discord.TextChannel,
    pravila: discord.TextChannel = None,
    chat: discord.TextChannel = None,
    music: discord.TextChannel = None,
    pozdrav: discord.TextChannel = None,
    uloga: discord.Role = None,
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Ova komanda se koristi samo na serveru.", ephemeral=True
        )
        return

    data = load_data()
    cfg = get_welcome(data, interaction.guild.id)
    cfg["channel_id"] = kanal.id
    cfg["pravila_channel_id"] = pravila.id if pravila else None
    cfg["chat_channel_id"] = chat.id if chat else None
    cfg["music_channel_id"] = music.id if music else None
    cfg["pozdrav_channel_id"] = pozdrav.id if pozdrav else None
    cfg["role_id"] = uloga.id if uloga else None
    save_data(data)

    pravila_txt = pravila.mention if pravila else "nije podešen"
    chat_txt = chat.mention if chat else "nije podešen"
    music_txt = music.mention if music else "nije podešen"
    pozdrav_txt = pozdrav.mention if pozdrav else "welcome kanal"
    role_txt = uloga.mention if uloga else "nije podešena"

    embed = discord.Embed(title="✅ Welcome podešavanja sačuvana", color=_LP)
    embed.description = (
        f"> **Welcome kanal:** {kanal.mention}\n"
        f"> **Pravila:** {pravila_txt}\n"
        f"> **Chat:** {chat_txt}\n"
        f"> **Music:** {music_txt}\n"
        f"> **Poruka dobrodošlice:** {pozdrav_txt}\n"
        f"> **Automatska uloga:** {role_txt}\n"
        f">\n"
        f"> ID-evi su sačuvani po serveru. Novi članovi će odmah dobijati welcome poruku."
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="welcome-status", description="[ADMIN] Prikaži trenutna welcome podešavanja")
@app_commands.default_permissions(administrator=True)
async def welcome_status(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Ova komanda se koristi samo na serveru.", ephemeral=True
        )
        return

    data = load_data()
    cfg = get_welcome(data, interaction.guild.id)

    def mention(channel_id):
        return f"<#{channel_id}>" if channel_id else "nije podešen"

    role = interaction.guild.get_role(cfg.get("role_id")) if cfg.get("role_id") else None
    embed = discord.Embed(title="⚙️ Welcome status", color=_LP)
    embed.description = (
        f"> **Welcome kanal:** {mention(cfg.get('channel_id'))}\n"
        f"> **Pravila:** {mention(cfg.get('pravila_channel_id'))}\n"
        f"> **Chat:** {mention(cfg.get('chat_channel_id'))}\n"
        f"> **Music:** {mention(cfg.get('music_channel_id'))}\n"
        f"> **Poruka dobrodošlice:** {mention(cfg.get('pozdrav_channel_id'))}\n"
        f"> **Automatska uloga:** {role.mention if role else 'nije podešena'}"
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="welcome-test", description="[ADMIN] Pošalji test welcome poruku")
@app_commands.default_permissions(administrator=True)
async def welcome_test(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Ova komanda se koristi samo na serveru.", ephemeral=True
        )
        return

    data = load_data()
    cfg = get_welcome(data, interaction.guild.id)
    channel_id = cfg.get("channel_id")
    channel = interaction.guild.get_channel(channel_id) if channel_id else None
    if channel is None or not hasattr(channel, "send"):
        await interaction.response.send_message(
            "Prvo podesi welcome kanal komandom `/welcome-podesi`.",
            ephemeral=True,
        )
        return

    def mention(channel_key: str, fallback: str) -> str:
        value = cfg.get(channel_key)
        return f"<#{value}>" if value else fallback

    embed = discord.Embed(
        description=(
            f"🌸 Dobrodošao/la {interaction.user.mention} na 🥂 "
            f"**{interaction.guild.name}**! 🌿\n"
            f"\n"
            f"🌿 Pročitaj {mention('pravila_channel_id', '#pravila')} i "
            f"{mention('chat_channel_id', '#chat')}.\n"
            f"\n"
            f"💗 **Dobrodošao/la na party** — uzmi "
            f"{mention('chat_channel_id', '#chat')}.\n"
            f"🎶 Klikni na **PLAY** i ukrasi profil!"
        ),
        color=_LP,
    )
    embed.set_thumbnail(url=interaction.user.display_avatar.url)
    embed.set_footer(text=f"{BOT_NAME} {VERSION} • TEST")
    await interaction.response.send_message(
        f"Test welcome poruka je poslata u {channel.mention}.", ephemeral=True
    )
    await channel.send(
        content=f"🧪 Test welcome za {interaction.user.mention}",
        embed=embed,
        view=WelcomeView(
            interaction.user.id,
            cfg.get("music_channel_id"),
            interaction.guild.id,
            cfg.get("pozdrav_channel_id"),
        ),
    )

@bot.tree.command(name="welcome-iskljuci", description="[ADMIN] Isključi automatske welcome poruke")
@app_commands.default_permissions(administrator=True)
async def welcome_iskljuci(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Ova komanda se koristi samo na serveru.", ephemeral=True
        )
        return

    data = load_data()
    cfg = get_welcome(data, interaction.guild.id)
    cfg["channel_id"] = None
    save_data(data)
    await interaction.response.send_message(
        "✅ Automatske welcome poruke su isključene. Podešavanja ostalih kanala su sačuvana.",
        ephemeral=True,
    )

# ══════════════════════════════════════════════
#   INFO PANEL — Admin podešavanja
# ══════════════════════════════════════════════
@bot.tree.command(name="info-podesi", description="[ADMIN] Podesi kanal za Info i GWS & Events panel")
@app_commands.describe(
    kanal="Kanal u koji se šalje mali informativni embed",
    gws="Kanal za giveawaye (opcionalno)",
    events="Kanal za evente (opcionalno)",
)
@app_commands.default_permissions(administrator=True)
async def info_podesi(
    interaction: discord.Interaction,
    kanal: discord.TextChannel,
    gws: discord.TextChannel = None,
    events: discord.TextChannel = None,
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Ova komanda se koristi samo na serveru.", ephemeral=True
        )
        return

    data = load_data()
    cfg = get_info(data, interaction.guild.id)
    cfg["channel_id"] = kanal.id
    cfg["gws_channel_id"] = gws.id if gws else None
    cfg["events_channel_id"] = events.id if events else None
    save_data(data)

    embed = discord.Embed(title="✅ Info panel podešen", color=_LP)
    embed.description = (
        f"> **Info kanal:** {kanal.mention}\n"
        f"> **Giveaways:** {gws.mention if gws else 'nije podešen'}\n"
        f"> **Events:** {events.mention if events else 'nije podešen'}\n"
        ">\n"
        "> ID-evi su sačuvani po serveru."
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="info-postavi", description="[ADMIN] Pošalji mali Info panel u podešeni kanal")
@app_commands.default_permissions(administrator=True)
async def info_postavi(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Ova komanda se koristi samo na serveru.", ephemeral=True
        )
        return

    data = load_data()
    cfg = get_info(data, interaction.guild.id)
    channel_id = cfg.get("channel_id")
    channel = interaction.guild.get_channel(channel_id) if channel_id else None
    if channel is None or not hasattr(channel, "send"):
        await interaction.response.send_message(
            "Prvo podesi kanal komandom `/info-podesi`.", ephemeral=True
        )
        return

    embed = discord.Embed(
        title=f"💜 {interaction.guild.name} — informacije",
        description=(
            "> Klikni dugme ispod da pročitaš pravila, saznaš više o serveru "
            "ili pogledaš giveawaye i evente."
        ),
        color=_LP,
    )
    if interaction.guild.icon:
        embed.set_thumbnail(url=interaction.guild.icon.url)
    embed.set_footer(text=f"{BOT_NAME} {VERSION} • klikni za više informacija")

    await interaction.response.send_message(
        f"Info panel je poslat u {channel.mention}.", ephemeral=True
    )
    await channel.send(embed=embed, view=InfoView())

@bot.tree.command(name="info-status", description="[ADMIN] Prikaži Info panel podešavanja")
@app_commands.default_permissions(administrator=True)
async def info_status(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Ova komanda se koristi samo na serveru.", ephemeral=True
        )
        return

    data = load_data()
    cfg = get_info(data, interaction.guild.id)

    def mention(channel_id):
        return f"<#{channel_id}>" if channel_id else "nije podešen"

    embed = discord.Embed(title="⚙️ Info panel status", color=_LP)
    embed.description = (
        f"> **Info kanal:** {mention(cfg.get('channel_id'))}\n"
        f"> **Giveaways:** {mention(cfg.get('gws_channel_id'))}\n"
        f"> **Events:** {mention(cfg.get('events_channel_id'))}"
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)

# ══════════════════════════════════════════════
#   STAFF PRIJAVE I TICKET SISTEM
# ══════════════════════════════════════════════
@bot.tree.command(name="staff-podesi", description="[ADMIN] Podesi kanal i ulogu za Staff prijave")
@app_commands.describe(
    kanal="Kanal u koji stižu Staff prijave",
    uloga="Staff uloga koja dobija obavijest (opcionalno)",
)
@app_commands.default_permissions(administrator=True)
async def staff_podesi(
    interaction: discord.Interaction,
    kanal: discord.TextChannel,
    uloga: discord.Role = None,
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Ova komanda se koristi samo na serveru.", ephemeral=True
        )
        return

    data = load_data()
    cfg = get_support(data, interaction.guild.id)
    cfg["staff_channel_id"] = kanal.id
    cfg["staff_role_id"] = uloga.id if uloga else None
    save_data(data)

    embed = discord.Embed(
        title="✅ Staff sistem podešen",
        description=(
            f"**Kanal prijava:** {kanal.mention}\n"
            f"**Staff uloga:** {uloga.mention if uloga else 'nije podešena'}"
        ),
        color=_LP,
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="staff-postavi", description="[ADMIN] Postavi Staff Prijava panel")
@app_commands.describe(kanal="Kanal za panel (opcionalno, podrazumijeva trenutni kanal)")
@app_commands.default_permissions(administrator=True)
async def staff_postavi(
    interaction: discord.Interaction,
    kanal: discord.TextChannel = None,
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Ova komanda se koristi samo na serveru.", ephemeral=True
        )
        return

    target = kanal or interaction.channel
    if not isinstance(target, discord.TextChannel):
        await interaction.response.send_message(
            "Izaberi tekstualni kanal za Staff panel.", ephemeral=True
        )
        return

    embed = discord.Embed(
        title="📋 STAFF PRIJAVA",
        description=(
            "Otvorene su prijave za Staff tim servera!\n"
            "📌 Klikni dugme ispod i popuni svoje podatke.\n"
            "🔒 Odgovori su privatni dok ne pošalješ prijavu."
        ),
        color=_LP,
    )
    embed.set_footer(text=f"{BOT_NAME} • Staff Prijava")
    try:
        await target.send(embed=embed, view=StaffPanelView())
    except discord.Forbidden:
        await interaction.response.send_message(
            "Ne mogu poslati panel u taj kanal. Provjeri dozvole bota.",
            ephemeral=True,
        )
        return

    await interaction.response.send_message(
        f"✅ Staff panel je postavljen u {target.mention}.",
        ephemeral=True,
    )

@bot.tree.command(name="ticket-podesi", description="[ADMIN] Podesi kategoriju i ulogu za tickete")
@app_commands.describe(
    kategorija="Kategorija u kojoj će se otvarati privatni ticketi (opcionalno)",
    uloga="Staff uloga koja vidi tickete (opcionalno)",
)
@app_commands.default_permissions(administrator=True)
async def ticket_podesi(
    interaction: discord.Interaction,
    kategorija: discord.CategoryChannel = None,
    uloga: discord.Role = None,
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Ova komanda se koristi samo na serveru.", ephemeral=True
        )
        return

    data = load_data()
    cfg = get_support(data, interaction.guild.id)
    cfg["ticket_category_id"] = kategorija.id if kategorija else None
    cfg["staff_role_id"] = uloga.id if uloga else cfg.get("staff_role_id")
    save_data(data)

    embed = discord.Embed(
        title="✅ Ticket sistem podešen",
        description=(
            f"**Kategorija:** {kategorija.name if kategorija else 'trenutna kategorija'}\n"
            f"**Staff uloga:** {uloga.mention if uloga else 'postojeća/podešena uloga'}"
        ),
        color=_LP,
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="ticket-postavi", description="[ADMIN] Postavi panel za otvaranje ticketa")
@app_commands.describe(kanal="Kanal za panel (opcionalno, podrazumijeva trenutni kanal)")
@app_commands.default_permissions(administrator=True)
async def ticket_postavi(
    interaction: discord.Interaction,
    kanal: discord.TextChannel = None,
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Ova komanda se koristi samo na serveru.", ephemeral=True
        )
        return

    target = kanal or interaction.channel
    if not isinstance(target, discord.TextChannel):
        await interaction.response.send_message(
            "Izaberi tekstualni kanal za Ticket panel.", ephemeral=True
        )
        return

    data = load_data()
    cfg = get_support(data, interaction.guild.id)
    cfg["ticket_panel_channel_id"] = target.id
    save_data(data)

    embed = discord.Embed(
        title="🎫 Otvori Tiket",
        description=(
            "Treba ti pomoć? Otvori tiket!\n"
            "📩 Privatni kanal vide samo ti i staff.\n"
            "📝 Opiši problem i sačekaj odgovor tima."
        ),
        color=_LP,
    )
    embed.set_footer(text=f"{BOT_NAME} • Ticket Sistem")
    try:
        await target.send(embed=embed, view=TicketPanelView())
    except discord.Forbidden:
        await interaction.response.send_message(
            "Ne mogu poslati panel u taj kanal. Provjeri dozvole bota.",
            ephemeral=True,
        )
        return

    await interaction.response.send_message(
        f"✅ Ticket panel je postavljen u {target.mention}.",
        ephemeral=True,
    )

# ══════════════════════════════════════════════
#   .veza @Korisnik — Prijedlog za vezu
# ══════════════════════════════════════════════
@bot.command(name="veza")
async def veza(ctx: commands.Context, target: discord.Member = None):
    if not await check_kanal(ctx, "ljubav"): return
    if target is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi korisnika: `.veza @Korisnik`", color=_LP)); return
    if target.id == ctx.author.id:
        await ctx.send(embed=discord.Embed(description="> ❌ Ne možeš biti u vezi sa sobom.", color=_LP)); return
    if target.bot:
        await ctx.send(embed=discord.Embed(description="> ❌ Botovi ne mogu biti u vezi.", color=_LP)); return

    data     = load_data()
    p_sender = get_profile(data, ctx.author.id)
    p_target = get_profile(data, target.id)

    if p_sender["partner_id"] is not None:
        await ctx.send(embed=discord.Embed(description="> ❌ Već si u vezi ili braku!", color=_LP)); return
    if p_target["partner_id"] is not None:
        await ctx.send(embed=discord.Embed(description=f"> ❌ **{target.display_name}** je već u vezi ili braku.", color=_LP)); return

    e = discord.Embed(title="💌 Prijedlog za vezu", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** šalje prijedlog za vezu **{target.mention}**!\n"
        f">\n"
        f"> Reaguj na poruku:\n"
        f"> ✅ Prihvati\n"
        f"> ❌ Odbij\n"
        f">\n"
        f"> Imaš **60 sekundi** da odlučiš."
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION} • Ljubavni sistem")
    msg = await ctx.send(embed=e)
    await msg.add_reaction("✅")
    await msg.add_reaction("❌")

    def check(reaction, user):
        return user.id == target.id and str(reaction.emoji) in ["✅","❌"] and reaction.message.id == msg.id

    try:
        reaction, _ = await bot.wait_for("reaction_add", timeout=60.0, check=check)
    except asyncio.TimeoutError:
        await msg.edit(embed=discord.Embed(description=f"> ⏰ **{target.display_name}** nije odgovorio/la. Prijedlog je istekao.", color=_LP)); return

    if str(reaction.emoji) == "✅":
        today = datetime.now(timezone.utc).strftime("%d.%m.%Y")
        for pr, pid in [(p_sender, target.id), (p_target, ctx.author.id)]:
            pr["partner_id"] = pid
            pr["status"]     = "veza"
            pr["veza_date"]  = today
        save_data(data)
        ok = discord.Embed(title="💑 Nova veza!", color=_LP)
        ok.description = (
            f"> 🎉 **{ctx.author.mention}** i **{target.mention}** su sada u vezi!\n"
            f">\n"
            f"> Koristite `.spavanje`, `.srce`, `.prsten` i ostale\n"
            f"> komande da povećate ljubav i XP!"
        )
        ok.set_footer(text=f"Veza uspostavljena: {today}")
        await msg.edit(embed=ok)
    else:
        await msg.edit(embed=discord.Embed(description=f"> 💔 **{target.display_name}** je odbio/la prijedlog za vezu.", color=_LP))

# ══════════════════════════════════════════════
#   .brak @Partner — Prijedlog za brak
# ══════════════════════════════════════════════
@bot.command(name="brak")
async def brak(ctx: commands.Context, partner: discord.Member = None):
    if not await check_kanal(ctx, "ljubav"): return
    if partner is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi partnera: `.brak @Partner`\n> 💡 Tip: koristi `.prsten @Partner` za brak s prstenom!", color=_LP)); return

    data      = load_data()
    p_sender  = get_profile(data, ctx.author.id)
    p_partner = get_profile(data, partner.id)

    if p_sender["partner_id"] != partner.id:
        await ctx.send(embed=discord.Embed(description="> ❌ Možeš zatražiti brak samo od svog/e partnera/ice!", color=_LP)); return
    if p_sender["status"] == "brak":
        await ctx.send(embed=discord.Embed(description="> ❌ Već ste u braku!", color=_LP)); return
    if p_sender["love"] < 500:
        nedostaje = 500 - p_sender["love"]
        e = discord.Embed(title="💔 Nedovoljno ljubavi", color=_LP)
        e.description = (
            f"> Potrebno je minimum **500 bodova ljubavi** za brak.\n"
            f"> Trenutno imaš **{p_sender['love']}** bodova.\n"
            f"> Nedostaje još **{nedostaje}** bodova!"
        )
        await ctx.send(embed=e); return

    e = discord.Embed(title="💍 Prijedlog za brak", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** kleči pred **{partner.mention}**!\n"
        f">\n"
        f"> *\"Hoćeš li biti moj/a?\"*\n"
        f">\n"
        f"> ✅ Da, prihvatam!\n"
        f"> ❌ Odbij\n"
        f">\n"
        f"> **60 sekundi** za odluku."
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION} • Ljubavni sistem")
    msg = await ctx.send(embed=e)
    await msg.add_reaction("✅")
    await msg.add_reaction("❌")

    def check(reaction, user):
        return user.id == partner.id and str(reaction.emoji) in ["✅","❌"] and reaction.message.id == msg.id

    try:
        reaction, _ = await bot.wait_for("reaction_add", timeout=60.0, check=check)
    except asyncio.TimeoutError:
        await msg.edit(embed=discord.Embed(description=f"> ⏰ **{partner.display_name}** nije odgovorio/la. Prijedlog je istekao.", color=_LP)); return

    if str(reaction.emoji) == "✅":
        today = datetime.now(timezone.utc).strftime("%d.%m.%Y")
        p_sender["status"]     = "brak"
        p_sender["brak_date"]  = today
        p_partner["status"]    = "brak"
        p_partner["brak_date"] = today
        save_data(data)
        ok = discord.Embed(title="💒 Brak je sklopljen!", color=_LP)
        ok.description = (
            f"> 🎊 **{ctx.author.mention}** i **{partner.mention}** su sada u braku!\n"
            f">\n"
            f"> Pokrenite svadbu komandom `.svadba`!"
        )
        ok.set_footer(text=f"Brak sklopljen: {today}")
        await msg.edit(embed=ok)
    else:
        await msg.edit(embed=discord.Embed(description=f"> 💔 **{partner.display_name}** je odbio/la prijedlog za brak.", color=_LP))

# ══════════════════════════════════════════════
#   .prsten — Prstenovi
# ══════════════════════════════════════════════
@bot.command(name="prsten")
async def prsten(ctx: commands.Context, partner: discord.Member = None):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)
    love = p.get("love", 0)

    if partner is None:
        best  = get_best_prsten(love)
        lines = []
        for ring in PRSTENOVI:
            unlocked = love >= ring["love"]
            tag      = " ← TVOJ" if ring["id"] == best["id"] else ""
            lock     = "✅" if unlocked else "🔒"
            lines.append(f"> `{ring['id']}` {ring['emoji']} **{ring['naziv']}** — {ring['love']:,} bodova {lock}{tag}")

        e = discord.Embed(title="💍 Prodavnica prstena", color=_LP)
        e.description = (
            "> Prstenovi se otključavaju bodovima ljubavi.\n"
            "> Koristi `.prsten @Partner` za brak s prstenom!\n"
            ">\n"
            + "\n".join(lines)
        )
        e.add_field(name="Tvoj trenutni prsten", value=f"> {best['emoji']} **{best['naziv']}**\n> *{best['opis']}*", inline=False)
        e.add_field(name="Bodovi ljubavi",        value=f"> **{love}**", inline=True)
        e.set_footer(text=f"{BOT_NAME} {VERSION} • Bodovi rastu s .spavanje i .srce")
        await ctx.send(embed=e)
        return

    if partner.id == ctx.author.id:
        await ctx.send(embed=discord.Embed(description="> ❌ Ne možeš zaprositi sebe.", color=_LP)); return
    if partner.bot:
        await ctx.send(embed=discord.Embed(description="> ❌ Botovi ne mogu biti u braku.", color=_LP)); return
    if p["partner_id"] != partner.id:
        await ctx.send(embed=discord.Embed(description="> ❌ Možeš zaprositi samo svog/svoju partnera/icu!", color=_LP)); return
    if p["status"] == "brak":
        await ctx.send(embed=discord.Embed(description="> ❌ Već ste u braku!", color=_LP)); return
    if love < 500:
        e = discord.Embed(title="💔 Nedovoljno ljubavi", color=_LP)
        e.description = f"> Potrebno je minimum **500 bodova ljubavi** za brak.\n> Trenutno imaš **{love}** — nedostaje još **{500-love}**!"
        await ctx.send(embed=e); return

    best = get_best_prsten(love)
    e = discord.Embed(title=f"{best['emoji']} Prijedlog za brak s prstenom", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** klekne pred **{partner.mention}** i izvlači:\n"
        f">\n"
        f"> {best['emoji']} **{best['naziv']}**\n"
        f"> *{best['opis']}*\n"
        f">\n"
        f"> *\"Hoćeš li biti moj/a?\"*\n"
        f">\n"
        f"> ✅ Da, prihvatam!\n"
        f"> ❌ Odbij\n"
        f">\n"
        f"> **60 sekundi** za odluku."
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION} • Ljubavni sistem")
    msg = await ctx.send(embed=e)
    await msg.add_reaction("✅")
    await msg.add_reaction("❌")

    def check(reaction, user):
        return user.id == partner.id and str(reaction.emoji) in ["✅","❌"] and reaction.message.id == msg.id

    try:
        reaction, _ = await bot.wait_for("reaction_add", timeout=60.0, check=check)
    except asyncio.TimeoutError:
        await msg.edit(embed=discord.Embed(description=f"> ⏰ **{partner.display_name}** nije odgovorio/la.", color=_LP)); return

    if str(reaction.emoji) == "✅":
        today     = datetime.now(timezone.utc).strftime("%d.%m.%Y")
        p_partner = get_profile(data, partner.id)
        for pr in [p, p_partner]:
            pr["status"]    = "brak"
            pr["brak_date"] = today
            pr["prsten"]    = best["naziv"]
        save_data(data)
        ok = discord.Embed(title="💒 Brak je sklopljen!", color=_LP)
        ok.description = (
            f"> 🎊 **{ctx.author.mention}** {best['emoji']} **{partner.mention}**\n"
            f">\n"
            f"> Prsten: **{best['emoji']} {best['naziv']}**\n"
            f">\n"
            f"> Pokrenite svadbu komandom `.svadba`!"
        )
        ok.set_footer(text=f"Brak sklopljen: {today}")
        await msg.edit(embed=ok)
    else:
        await msg.edit(embed=discord.Embed(description=f"> 💔 **{partner.display_name}** je odbio/la prijedlog.", color=_LP))

# ══════════════════════════════════════════════
#   .svadba — Ceremonija
# ══════════════════════════════════════════════
SVADBA_PORUKE = [
    "Neka vaša ljubav traje vječno! 💕",
    "Sve sreće u zajedničkom životu! 🌟",
    "Neka svaki dan bude ljepši od prethodnog! ☀️",
    "Ljubav je vaša supermoć! ⚡",
    "Neka vaš dom uvijek bude pun smijeha! 😊",
]
SVADBA_FAZE = [
    "🎵 Muzika počinje da svira...",
    "👗 Mlada ulazi u crkvu...",
    "🤵 Mladoženja čeka na oltaru...",
    "💍 Razmjenjuju prstenje...",
    "🎊 Cestitamo, sada su muž i žena!",
]

@bot.command(name="svadba")
async def svadba(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] != "brak" or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u braku da bi pokrenuo/la svadbu!", color=_LP)); return

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.mention if partner else f"<@{p['partner_id']}>"
    prsten_info  = p.get("prsten")
    prsten_txt   = f"\n> 💍 Prsten: **{prsten_info}**" if prsten_info else ""

    e = discord.Embed(title="💒 Svadba ceremonija", color=_LP)
    e.description = f"> **{ctx.author.mention}** i **{partner_name}**{prsten_txt}\n>\n> {SVADBA_FAZE[0]}"
    msg = await ctx.send(embed=e)

    for faza in SVADBA_FAZE[1:]:
        await asyncio.sleep(2)
        e.description = f"> **{ctx.author.mention}** i **{partner_name}**{prsten_txt}\n>\n> {faza}"
        await msg.edit(embed=e)

    bonus        = random.randint(50, 150)
    p["love"]    = p.get("love", 0) + bonus
    p["xp"]      = p.get("xp", 0) + 50
    p_partner    = get_profile(data, p["partner_id"])
    p_partner["love"] = p_partner.get("love", 0) + bonus
    p_partner["xp"]   = p_partner.get("xp", 0) + 50
    save_data(data)

    await asyncio.sleep(1)
    ok = discord.Embed(title="🎊 Svadba je završena!", color=_LP)
    ok.description = (
        f"> **{ctx.author.mention}** i **{partner_name}**{prsten_txt}\n"
        f">\n"
        f"> *{random.choice(SVADBA_PORUKE)}*\n"
        f">\n"
        f"> 💗 **+{bonus}** bodova ljubavi kao vjenčani poklon!\n"
        f"> ⭐ **+50 XP** za oboje!"
    )
    ok.set_footer(text=f"Brak od: {p.get('brak_date','?')} • {BOT_NAME} {VERSION}")
    await msg.edit(embed=ok)

# ══════════════════════════════════════════════
#   .obnova — Obnovi bračne zavjete
# ══════════════════════════════════════════════
@bot.command(name="obnova")
async def obnova(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] != "brak" or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u braku da bi obnovio/la zavjete!", color=_LP)); return

    proslo = now_ts() - p.get("last_obnova", 0)
    if proslo < 7 * 24 * 3600:
        pre = 7 * 24 * 3600 - proslo
        d   = pre // 86400
        h   = (pre % 86400) // 3600
        await ctx.send(embed=discord.Embed(
            description=f"> ⏳ Možeš obnoviti zavjete za **{d}d {h}h**.",
            color=_LP
        )); return

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.mention if partner else f"<@{p['partner_id']}>"
    bonus        = random.randint(100, 200)
    p["love"]    = p.get("love", 0) + bonus
    p["xp"]      = p.get("xp", 0) + 30
    p["last_obnova"] = now_ts()
    p_partner    = get_profile(data, p["partner_id"])
    p_partner["love"]       = p_partner.get("love", 0) + bonus
    p_partner["xp"]         = p_partner.get("xp", 0) + 30
    p_partner["last_obnova"] = now_ts()
    save_data(data)

    ZAVJETE_PORUKE = [
        "I danas bih te izabrao/la iznova.",
        "Naša ljubav je jača svaki dan.",
        "Volim te više nego ičim na ovom svijetu.",
        "Ti si moj dom.",
    ]
    e = discord.Embed(title="💍 Obnova bračnih zavjeta", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** obnavlja zavjete s **{partner_name}**!\n"
        f">\n"
        f"> *\"{random.choice(ZAVJETE_PORUKE)}\"*\n"
        f">\n"
        f"> 💗 **+{bonus}** bodova ljubavi za oboje!\n"
        f"> ⭐ **+30 XP** za oboje!"
    )
    e.set_footer(text=f"Cooldown: 7 dana • {BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .zakletva — Napiši bračnu zakletvu
# ══════════════════════════════════════════════
@bot.command(name="zakletva")
async def zakletva(ctx: commands.Context, *, tekst: str = None):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u vezi ili braku da bi napisao/la zakletvu!", color=_LP)); return

    if tekst is None:
        if "zakletva" not in data:
            data["zakletva"] = {}
        ck  = couple_key(ctx.author.id, p["partner_id"])
        zak = data["zakletva"].get(ck)
        if zak:
            partner      = ctx.guild.get_member(p["partner_id"])
            partner_name = partner.display_name if partner else f"ID:{p['partner_id']}"
            e = discord.Embed(title="📜 Bračna zakletva", color=_LP)
            e.description = f"> 📖 *\"{zak['tekst']}\"*\n>\n> — {ctx.author.display_name} za {partner_name}"
            e.set_footer(text=f"Napisano: {zak.get('datum','?')} • {BOT_NAME} {VERSION}")
            await ctx.send(embed=e)
        else:
            await ctx.send(embed=discord.Embed(
                description="> 📜 Još niste napisali zakletvu!\n> Koristi: `.zakletva Ovdje piši svoju zakletvu...`",
                color=_LP
            ))
        return

    if "zakletva" not in data:
        data["zakletva"] = {}
    ck = couple_key(ctx.author.id, p["partner_id"])
    data["zakletva"][ck] = {
        "tekst": tekst[:500],
        "autor": ctx.author.id,
        "datum": datetime.now(timezone.utc).strftime("%d.%m.%Y"),
    }
    save_data(data)

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.mention if partner else f"<@{p['partner_id']}>"
    e = discord.Embed(title="📜 Zakletva zapisana!", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** → {partner_name}\n"
        f">\n"
        f"> 📖 *\"{tekst[:500]}\"*"
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .spavanje — +30-80 bodova, cooldown 8h
# ══════════════════════════════════════════════
@bot.command(name="spavanje")
async def spavanje(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Nemaš partnera! Koristi `.veza @Korisnik`.", color=_LP)); return

    proslo = now_ts() - p["last_sleep"]
    if proslo < 8 * 3600:
        pre = 8 * 3600 - proslo
        await ctx.send(embed=discord.Embed(
            description=f"> ⏳ Već si spavao/la! Sljedeće spavanje za **{pre//3600}h {(pre%3600)//60}m**.",
            color=_LP
        )); return

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.display_name if partner else f"ID:{p['partner_id']}"
    bonus        = random.randint(30, 80)
    p["love"]       = p.get("love", 0) + bonus
    p["xp"]         = p.get("xp", 0) + 5
    p["last_sleep"] = now_ts()
    p_partner       = get_profile(data, p["partner_id"])
    p_partner["love"] = p_partner.get("love", 0) + bonus
    p_partner["xp"]   = p_partner.get("xp", 0) + 5
    save_data(data)

    poruke = [
        f"Ti i **{partner_name}** ste zaspali jedno pored drugog... 💤",
        f"Mirno spavanje s **{partner_name}** jača vašu vezu! 🌙",
        f"Noć provedena s **{partner_name}** — ništa bolje nema! ⭐",
    ]
    e = discord.Embed(title="🌙 Laku noć!", color=_LP)
    e.description = (
        f"> {random.choice(poruke)}\n"
        f">\n"
        f"> 💗 **+{bonus}** bodova ljubavi!\n"
        f"> ⭐ **+5 XP**"
    )
    e.add_field(name="Ukupno ljubavi", value=f"> **{p['love']}** bodova", inline=True)
    e.set_footer(text=f"Cooldown: 8h • {BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .srce — Dnevni bonus +100-200, cooldown 24h
# ══════════════════════════════════════════════
@bot.command(name="srce")
async def srce(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Nemaš partnera! Koristi `.veza @Korisnik`.", color=_LP)); return

    proslo = now_ts() - p["last_srce"]
    if proslo < 24 * 3600:
        pre = 24 * 3600 - proslo
        await ctx.send(embed=discord.Embed(
            description=f"> ⏳ Već si poslao/la srce danas! Ponovo za **{pre//3600}h {(pre%3600)//60}m**.",
            color=_LP
        )); return

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.mention if partner else f"<@{p['partner_id']}>"
    bonus        = random.randint(100, 200)
    p["love"]      = p.get("love", 0) + bonus
    p["xp"]        = p.get("xp", 0) + 10
    p["last_srce"] = now_ts()
    p_partner      = get_profile(data, p["partner_id"])
    p_partner["love"] = p_partner.get("love", 0) + bonus
    p_partner["xp"]   = p_partner.get("xp", 0) + 10
    save_data(data)

    poruke = [
        "šalje ogromno srce",
        "šalje buket ruža",
        "pušta tvoju omiljenu pjesmu",
        "priprema tvoju omiljenu hranu",
        "ostavlja tajnu poruku ljubavi",
    ]
    e = discord.Embed(title="❤️ Dnevno srce!", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** {random.choice(poruke)} za **{partner_name}**!\n"
        f">\n"
        f"> 💗 **+{bonus}** bodova ljubavi za oboje!\n"
        f"> ⭐ **+10 XP** za oboje!"
    )
    e.add_field(name="Tvoja ukupna ljubav", value=f"> **{p['love']}** bodova", inline=True)
    e.set_footer(text=f"Cooldown: 24h • {BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .zagrljaj @Partner — +3 XP, cooldown 2h
# ══════════════════════════════════════════════
@bot.command(name="zagrljaj")
async def zagrljaj(ctx: commands.Context, target: discord.Member = None):
    if not await check_kanal(ctx, "ljubav"): return
    if target is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi korisnika: `.zagrljaj @Korisnik`", color=_LP)); return
    if target.id == ctx.author.id:
        await ctx.send(embed=discord.Embed(description="> ❌ Ne možeš zagrliti sebe!", color=_LP)); return

    data = load_data()
    p    = get_profile(data, ctx.author.id)
    proslo = now_ts() - p.get("last_zagrljaj", 0)
    if proslo < 2 * 3600:
        pre = 2 * 3600 - proslo
        await ctx.send(embed=discord.Embed(
            description=f"> ⏳ Sljedeći zagrljaj za **{pre//3600}h {(pre%3600)//60}m**.",
            color=_LP
        )); return

    p["xp"]           = p.get("xp", 0) + 3
    p["last_zagrljaj"] = now_ts()
    # Ako su partner, dodaj i njemu
    if p.get("partner_id") == target.id:
        pp = get_profile(data, target.id)
        pp["xp"] = pp.get("xp", 0) + 3
    save_data(data)

    ZAGRLJAJ_PORUKE = [
        f"**{ctx.author.display_name}** čvrsto grli **{target.display_name}**! 🤗",
        f"**{ctx.author.display_name}** zagrljuje **{target.display_name}** toplim zagrljajem! 💞",
        f"**{ctx.author.display_name}** ogrljuje **{target.display_name}** i ne pušta! 🥰",
    ]
    e = discord.Embed(title="🤗 Zagrljaj!", color=_LP)
    e.description = (
        f"> {random.choice(ZAGRLJAJ_PORUKE)}\n"
        f">\n"
        f"> ⭐ **+3 XP**"
    )
    e.set_footer(text=f"Cooldown: 2h • {BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .poljubac @Partner — +5 XP, cooldown 1h
# ══════════════════════════════════════════════
@bot.command(name="poljubac")
async def poljubac(ctx: commands.Context, target: discord.Member = None):
    if not await check_kanal(ctx, "ljubav"): return
    if target is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi korisnika: `.poljubac @Korisnik`", color=_LP)); return
    if target.id == ctx.author.id:
        await ctx.send(embed=discord.Embed(description="> ❌ Ne možeš poljubiti sebe!", color=_LP)); return

    data = load_data()
    p    = get_profile(data, ctx.author.id)
    proslo = now_ts() - p.get("last_poljubac", 0)
    if proslo < 3600:
        pre = 3600 - proslo
        await ctx.send(embed=discord.Embed(
            description=f"> ⏳ Sljedeći poljubac za **{pre//60}m {pre%60}s**.",
            color=_LP
        )); return

    p["xp"]           = p.get("xp", 0) + 5
    p["last_poljubac"] = now_ts()
    if p.get("partner_id") == target.id:
        pp = get_profile(data, target.id)
        pp["xp"] = pp.get("xp", 0) + 5
    save_data(data)

    POLJUBAC_PORUKE = [
        f"**{ctx.author.display_name}** nježno ljubi **{target.display_name}**! 💋",
        f"**{ctx.author.display_name}** ukralo je poljubac od **{target.display_name}**! 😘",
        f"**{ctx.author.display_name}** daje strasan poljubac **{target.display_name}**! 💕",
    ]
    e = discord.Embed(title="💋 Poljubac!", color=_LP)
    e.description = (
        f"> {random.choice(POLJUBAC_PORUKE)}\n"
        f">\n"
        f"> ⭐ **+5 XP**"
    )
    e.set_footer(text=f"Cooldown: 1h • {BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .ples @Partner — Ples zajedno
# ══════════════════════════════════════════════
@bot.command(name="ples")
async def ples(ctx: commands.Context, target: discord.Member = None):
    if not await check_kanal(ctx, "ljubav"): return
    if target is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi korisnika: `.ples @Korisnik`", color=_LP)); return
    if target.id == ctx.author.id:
        await ctx.send(embed=discord.Embed(description="> ❌ Ne možeš plesati sam/a!", color=_LP)); return

    PLESOVI = [
        f"**{ctx.author.display_name}** i **{target.display_name}** plešu waltz! 💃🕺",
        f"**{ctx.author.display_name}** i **{target.display_name}** plešu tango! 🌹",
        f"**{ctx.author.display_name}** i **{target.display_name}** plešu breakdance! 🎶",
        f"**{ctx.author.display_name}** i **{target.display_name}** vrtoglavim se po parketu! ✨",
    ]
    e = discord.Embed(title="💃 Ples!", color=_LP)
    e.description = f"> {random.choice(PLESOVI)}"
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .pijte — Popijmo zajedno
# ══════════════════════════════════════════════
@bot.command(name="pijte")
async def pijte(ctx: commands.Context):
    PIJENJA = [
        f"**{ctx.author.display_name}** nazdravlja svima! 🥂",
        f"**{ctx.author.display_name}** naručuje krug za cijeli server! 🍺",
        f"**{ctx.author.display_name}** ispija šampanjac! 🍾",
    ]
    e = discord.Embed(title="🍾 Živjeli!", color=_LP)
    e.description = f"> {random.choice(PIJENJA)}"
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .film — Gledaj film
# ══════════════════════════════════════════════
@bot.command(name="film")
async def film(ctx: commands.Context):
    FILMOVI = [
        "Titanic 🚢", "The Notebook 📔", "La La Land 🎵",
        "Dirty Dancing 💃", "Ghost 👻", "Casablanca 🌹",
        "Pride & Prejudice 📚", "Romeo & Juliet ⚔️",
    ]
    REAKCIJE = [
        "plakao/la na kraju",
        "zaspao/la u pola filma 😴",
        "gledao/la dva puta zaredom",
        "naručio/la popcorn i uživao/la",
    ]
    film_naziv = random.choice(FILMOVI)
    e = discord.Embed(title="🎬 Film veče!", color=_LP)
    e.description = (
        f"> **{ctx.author.display_name}** gleda **{film_naziv}**\n"
        f"> i {random.choice(REAKCIJE)}!"
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .istina — Istina ili laž
# ══════════════════════════════════════════════
@bot.command(name="istina")
async def istina(ctx: commands.Context):
    PITANJA = [
        "Jesi li ikad lagao/la svom partneru?",
        "Ko ti se prvi svidio na serveru?",
        "Imaš li tajnu koju nikome nisi rekao/la?",
        "Kad si zadnji put plakao/la?",
        "Bi li pozajmio/la novac prijatelju?",
        "Ko je tvoja tajna simpatija?",
        "Šta bi uradio/la za 1000€?",
        "Koji je tvoj najveći strah?",
    ]
    e = discord.Embed(title="🎯 Istina ili laž!", color=_LP)
    e.description = f"> **{ctx.author.display_name}**, odgovori iskreno:\n>\n> ❓ **{random.choice(PITANJA)}**"
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .izazov — Daj izazov
# ══════════════════════════════════════════════
@bot.command(name="izazov")
async def izazov(ctx: commands.Context):
    IZAZOVI = [
        "Pošalji GIF kako plešeš u sljedećih 5 minuta!",
        "Promijeni username u 'Izazov Champion' na 1 sat!",
        "Napiši pjesmu o sebi u 4 stiha!",
        "Reci 10 komplimenta prvoj osobi koja odgovori!",
        "Promijeni profilnu sliku na nešto smiješno na 30 minuta!",
        "Napiši pismo svojoj prošlosti!",
        "Pjevaj svoju omiljenu pjesmu (tekst u chat)!",
    ]
    e = discord.Embed(title="⚡ Izazov!", color=_LP)
    e.description = f"> **{ctx.author.display_name}** prihvata izazov:\n>\n> 🎯 **{random.choice(IZAZOVI)}**"
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .ljubavni-test @Korisnik
# ══════════════════════════════════════════════
@bot.command(name="ljubavni-test")
async def ljubavni_test(ctx: commands.Context, target: discord.Member = None):
    if target is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi korisnika: `.ljubavni-test @Korisnik`", color=_LP)); return
    if target.id == ctx.author.id:
        await ctx.send(embed=discord.Embed(description="> ❌ Ne možeš testirati sebe!", color=_LP)); return

    postotak = random.randint(1, 100)
    if postotak >= 90:
        opis = "Ovo je prava ljubav! 💞"
        emoji = "💕"
    elif postotak >= 70:
        opis = "Jaka privlačnost! 😍"
        emoji = "❤️"
    elif postotak >= 50:
        opis = "Ima potencijala! 😊"
        emoji = "💛"
    elif postotak >= 30:
        opis = "Možda samo prijatelji? 🤔"
        emoji = "💙"
    else:
        opis = "Nema hemije... 😅"
        emoji = "🩶"

    bar_filled = int(postotak / 100 * 15)
    bar = f"{'💗' * bar_filled}{'🤍' * (15 - bar_filled)}"

    e = discord.Embed(title=f"💘 Ljubavni test!", color=_LP)
    e.description = (
        f"> **{ctx.author.display_name}** {emoji} **{target.display_name}**\n"
        f">\n"
        f"> {bar}\n"
        f"> **{postotak}% kompatibilnosti**\n"
        f">\n"
        f"> {opis}"
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION} • Samo za zabavu!")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .compatibility @Korisnik
# ══════════════════════════════════════════════
@bot.command(name="compatibility")
async def compatibility(ctx: commands.Context, target: discord.Member = None):
    if target is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi korisnika: `.compatibility @Korisnik`", color=_LP)); return

    # Deterministički rezultat baziran na ID-evima
    seed = (ctx.author.id + target.id) % 100
    postotak = (seed * 7 + 13) % 100 + 1

    ASPEKTI = [
        ("🧠 Intelektualna", random.randint(40, 100)),
        ("💕 Romantična",    random.randint(40, 100)),
        ("😂 Humoristička",  random.randint(40, 100)),
        ("💪 Fizička",       random.randint(40, 100)),
        ("🌟 Duhovna",       random.randint(40, 100)),
    ]

    linije = []
    for naziv, val in ASPEKTI:
        bar = "█" * (val // 10) + "░" * (10 - val // 10)
        linije.append(f"> {naziv}: `{bar}` {val}%")

    e = discord.Embed(title="🔮 Compatibility analiza", color=_LP)
    e.description = (
        f"> **{ctx.author.display_name}** & **{target.display_name}**\n"
        f">\n"
        f"> **Ukupna kompatibilnost: {postotak}%**\n"
        f">\n"
        + "\n".join(linije)
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION} • Samo za zabavu!")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .poklon @Partner — Pošalji poklon
# ══════════════════════════════════════════════
@bot.command(name="poklon")
async def poklon(ctx: commands.Context, target: discord.Member = None):
    if not await check_kanal(ctx, "ljubav"): return
    if target is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi korisnika: `.poklon @Korisnik`", color=_LP)); return
    if target.id == ctx.author.id:
        await ctx.send(embed=discord.Embed(description="> ❌ Ne možeš pokloniti sebi!", color=_LP)); return

    POKLONI_LIST = [
        ("🌹", "buket ruža"),
        ("🍫", "kutiju čokolade"),
        ("🧸", "plišanu igračku"),
        ("💐", "šareni buket cvijeća"),
        ("🍰", "tortu"),
        ("🎁", "misteriozan poklon"),
        ("📿", "ogrlicu"),
        ("🌸", "parfem"),
    ]
    emoji, naziv = random.choice(POKLONI_LIST)
    data = load_data()
    p    = get_profile(data, ctx.author.id)
    if p.get("partner_id") == target.id:
        p_t = get_profile(data, target.id)
        p["xp"]   = p.get("xp", 0) + 8
        p_t["xp"] = p_t.get("xp", 0) + 8
        save_data(data)
        xp_txt = "\n> ⭐ **+8 XP** za oboje!"
    else:
        save_data(data)
        xp_txt = ""

    e = discord.Embed(title="🎁 Poklon poslan!", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** poklanja {emoji} **{naziv}**\n"
        f"> osobi **{target.mention}**!{xp_txt}"
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .cvijece @Partner — Pošalji ružu
# ══════════════════════════════════════════════
@bot.command(name="cvijece")
async def cvijece(ctx: commands.Context, target: discord.Member = None):
    if not await check_kanal(ctx, "ljubav"): return
    if target is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi korisnika: `.cvijece @Korisnik`", color=_LP)); return

    CVIJECE = ["🌹", "🌷", "🌸", "💐", "🌺", "🌻", "🌼"]
    emoji = random.choice(CVIJECE)
    e = discord.Embed(title=f"{emoji} Cvijeće!", color=_LP)
    e.description = f"> **{ctx.author.mention}** šalje {emoji} **{target.mention}**!\n> *Neka svaki dan bude pun ljepote!* 🌸"
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .cokolada @Partner
# ══════════════════════════════════════════════
@bot.command(name="cokolada")
async def cokolada(ctx: commands.Context, target: discord.Member = None):
    if not await check_kanal(ctx, "ljubav"): return
    if target is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi korisnika: `.cokolada @Korisnik`", color=_LP)); return

    VRSTE = ["mliječna", "crna", "bijela", "s lješnjacima", "s karamelom"]
    e = discord.Embed(title="🍫 Čokolada!", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** poklanja 🍫 **{random.choice(VRSTE)} čokoladu**\n"
        f"> osobi **{target.mention}**!\n"
        f"> *Slatko kao tvoj osmijeh!* 😊"
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .ljubomora — Prikazuje ljubomoru
# ══════════════════════════════════════════════
@bot.command(name="ljubomora")
async def ljubomora(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Nemaš partnera! Nema koga da budeš ljubomoran/a.", color=_LP)); return

    p["ljubomora"] = p.get("ljubomora", 0) + 1
    save_data(data)
    nivo = p["ljubomora"]

    if nivo <= 3:
        opis = "Mala ljubomora... to je slatko! 😊"
        emoji = "😕"
    elif nivo <= 7:
        opis = "Počinješ da briješ... 😤"
        emoji = "😤"
    elif nivo <= 15:
        opis = "Ozbiljno si ljubomoran/a! 😡"
        emoji = "😡"
    else:
        opis = "MAKSIMALNA LJUBOMORA! Razgovaraj s partnerom! 🔥"
        emoji = "🔥"

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.mention if partner else f"<@{p['partner_id']}>"

    e = discord.Embed(title=f"{emoji} Ljubomora!", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** je ljubomoran/a na **{partner_name}**!\n"
        f">\n"
        f"> {opis}\n"
        f"> Nivo ljubomore: **{nivo}** 📊"
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .djeca — Virtualna porodica
# ══════════════════════════════════════════════
@bot.command(name="djeca")
async def djeca(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u vezi ili braku da bi imao/la djecu!", color=_LP)); return

    djeca_lista = p.get("djeca", [])
    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.display_name if partner else f"ID:{p['partner_id']}"

    if not djeca_lista:
        e = discord.Embed(title="👨‍👩‍👧‍👦 Vaša porodica", color=_LP)
        e.description = (
            f"> **{ctx.author.display_name}** & **{partner_name}**\n"
            f">\n"
            f"> Još nemate djece!\n"
            f"> Koristi `.beba` da dobiješ dijete! 🍼"
        )
    else:
        lista_txt = "\n".join(f"> {i+1}. {d['emoji']} **{d['ime']}** ({d['spol']}, {d['datum']})" for i, d in enumerate(djeca_lista))
        e = discord.Embed(title="👨‍👩‍👧‍👦 Vaša porodica", color=_LP)
        e.description = (
            f"> **{ctx.author.display_name}** & **{partner_name}**\n"
            f">\n"
            f"> Vaša djeca ({len(djeca_lista)}):\n"
            + lista_txt
        )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .beba — Dobij dijete
# ══════════════════════════════════════════════
@bot.command(name="beba")
async def beba(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] != "brak" or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u **braku** da bi dobio/la dijete!", color=_LP)); return

    if len(p.get("djeca", [])) >= 5:
        await ctx.send(embed=discord.Embed(description="> ❌ Već imate 5 djece — to je maksimum!", color=_LP)); return

    p_partner = get_profile(data, p["partner_id"])
    spol  = random.choice(["Dječak", "Djevojčica"])
    emoji = "👦" if spol == "Dječak" else "👧"
    ime   = random.choice(DJECIJA_IMENA_M if spol == "Dječak" else DJECIJA_IMENA_Z)
    datum = datetime.now(timezone.utc).strftime("%d.%m.%Y")

    dijete = {"ime": ime, "spol": spol, "emoji": emoji, "datum": datum}
    if "djeca" not in p:
        p["djeca"] = []
    p["djeca"].append(dijete)
    if "djeca" not in p_partner:
        p_partner["djeca"] = []
    p_partner["djeca"].append(dijete)

    p["xp"]         = p.get("xp", 0) + 20
    p_partner["xp"] = p_partner.get("xp", 0) + 20
    save_data(data)

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.mention if partner else f"<@{p['partner_id']}>"

    e = discord.Embed(title=f"{emoji} Dobrodošli roditelji!", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** i **{partner_name}**\n"
        f"> dobili su dijete!\n"
        f">\n"
        f"> {emoji} **{ime}** ({spol})\n"
        f"> Datum: **{datum}**\n"
        f">\n"
        f"> ⭐ **+20 XP** za oboje!"
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .izlet — Idite na dejt
# ══════════════════════════════════════════════
@bot.command(name="izlet")
async def izlet(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u vezi za izlet!", color=_LP)); return

    proslo = now_ts() - p.get("last_izlet", 0)
    if proslo < 12 * 3600:
        pre = 12 * 3600 - proslo
        await ctx.send(embed=discord.Embed(
            description=f"> ⏳ Sljedeći izlet za **{pre//3600}h {(pre%3600)//60}m**.",
            color=_LP
        )); return

    IZLETI = [
        ("🎡 Lunapark", "Vrtite se na vrtuljku i jedete šećernu vatu!"),
        ("🍕 Pizzeria", "Uživate u pizzi i razgovoru!"),
        ("🏖️ Plaža",   "Šetate po pijesku i gledate zalazak sunca!"),
        ("🎬 Kino",     "Gledate romantični film zajedno!"),
        ("🎭 Pozorište","Uživate u predstavi!"),
        ("🌳 Park",     "Šetate kroz park i hranjite patke!"),
        ("☕ Kafić",    "Pijete kafu i razgovarate satima!"),
        ("🏔️ Planina",  "Perete se na planinu i divite se prirodi!"),
    ]
    naziv, opis_str = random.choice(IZLETI)
    bonus = random.randint(30, 60)

    p["love"]      = p.get("love", 0) + bonus
    p["xp"]        = p.get("xp", 0) + 15
    p["last_izlet"] = now_ts()
    p_partner      = get_profile(data, p["partner_id"])
    p_partner["love"]      = p_partner.get("love", 0) + bonus
    p_partner["xp"]        = p_partner.get("xp", 0) + 15
    p_partner["last_izlet"] = now_ts()
    save_data(data)

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.mention if partner else f"<@{p['partner_id']}>"

    e = discord.Embed(title=f"🗺️ Izlet — {naziv}", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** i **{partner_name}** idu na izlet!\n"
        f">\n"
        f"> {opis_str}\n"
        f">\n"
        f"> 💗 **+{bonus}** bodova ljubavi!\n"
        f"> ⭐ **+15 XP** za oboje!"
    )
    e.set_footer(text=f"Cooldown: 12h • {BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .vecera — Romantična večera
# ══════════════════════════════════════════════
@bot.command(name="vecera")
async def vecera(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u vezi za večeru!", color=_LP)); return

    proslo = now_ts() - p.get("last_vecera", 0)
    if proslo < 8 * 3600:
        pre = 8 * 3600 - proslo
        await ctx.send(embed=discord.Embed(
            description=f"> ⏳ Sljedeća večera za **{pre//3600}h {(pre%3600)//60}m**.",
            color=_LP
        )); return

    VECERE = [
        ("🥩 Restoran", "Jedete filet mignon uz svjećice!"),
        ("🍝 Talijanska", "Pasta carbonara i vino!"),
        ("🍣 Sushi", "Japanski omakase doživljaj!"),
        ("🥗 Romantic picnic", "Piknik pod zvijezdama!"),
        ("🍲 Domaća kuhinja", "Babina recept — ništa bolje!"),
    ]
    naziv, opis_str = random.choice(VECERE)
    bonus = random.randint(40, 80)

    p["love"]      = p.get("love", 0) + bonus
    p["xp"]        = p.get("xp", 0) + 12
    p["last_vecera"] = now_ts()
    p_partner      = get_profile(data, p["partner_id"])
    p_partner["love"]       = p_partner.get("love", 0) + bonus
    p_partner["xp"]         = p_partner.get("xp", 0) + 12
    p_partner["last_vecera"] = now_ts()
    save_data(data)

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.mention if partner else f"<@{p['partner_id']}>"

    e = discord.Embed(title=f"🍽️ Romantična večera — {naziv}", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** i **{partner_name}**\n"
        f">\n"
        f"> {opis_str}\n"
        f">\n"
        f"> 💗 **+{bonus}** bodova ljubavi!\n"
        f"> ⭐ **+12 XP** za oboje!"
    )
    e.set_footer(text=f"Cooldown: 8h • {BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .putovanje — Otputujte zajedno
# ══════════════════════════════════════════════
@bot.command(name="putovanje")
async def putovanje(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u vezi za putovanje!", color=_LP)); return

    proslo = now_ts() - p.get("last_putovanje", 0)
    if proslo < 24 * 3600:
        pre = 24 * 3600 - proslo
        await ctx.send(embed=discord.Embed(
            description=f"> ⏳ Sljedeće putovanje za **{pre//3600}h {(pre%3600)//60}m**.",
            color=_LP
        )); return

    DESTINACIJE = [
        ("🗼 Pariz", "Šetnja Champs-Elysées i večera s pogledom na Eiffelov toranj!"),
        ("🏖️ Maldivi", "Kristalno čisto more i bungalovi nad vodom!"),
        ("🏯 Tokio", "Sakura, sushi i neonska noć!"),
        ("🎭 Rim", "Kolizej, tjestenina i ljubav!"),
        ("🏔️ Alpи", "Skijaška avantura i topla čokolada!"),
        ("🌅 Santorini", "Bijele kuće i plavo more!"),
        ("🎰 Las Vegas", "Sjaj, zabava i spontana avantura!"),
        ("🌿 Bali", "Džungla, hramovi i mир!"),
    ]
    naziv, opis_str = random.choice(DESTINACIJE)
    bonus = random.randint(80, 150)

    p["love"]         = p.get("love", 0) + bonus
    p["xp"]           = p.get("xp", 0) + 25
    p["last_putovanje"] = now_ts()
    uspomena = {"naziv": naziv, "datum": datetime.now(timezone.utc).strftime("%d.%m.%Y")}
    if "uspomene" not in p:
        p["uspomene"] = []
    p["uspomene"].append(uspomena)

    p_partner = get_profile(data, p["partner_id"])
    p_partner["love"]         = p_partner.get("love", 0) + bonus
    p_partner["xp"]           = p_partner.get("xp", 0) + 25
    p_partner["last_putovanje"] = now_ts()
    if "uspomene" not in p_partner:
        p_partner["uspomene"] = []
    p_partner["uspomene"].append(uspomena)
    save_data(data)

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.mention if partner else f"<@{p['partner_id']}>"

    e = discord.Embed(title=f"✈️ Putovanje — {naziv}", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** i **{partner_name}** putuju!\n"
        f">\n"
        f"> {opis_str}\n"
        f">\n"
        f"> 💗 **+{bonus}** bodova ljubavi!\n"
        f"> ⭐ **+25 XP** za oboje!\n"
        f"> 📸 Uspomena dodana u album!"
    )
    e.set_footer(text=f"Cooldown: 24h • {BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .album — Zajedničke uspomene
# ══════════════════════════════════════════════
@bot.command(name="album")
async def album(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u vezi da vidiš album!", color=_LP)); return

    uspomene = p.get("uspomene", [])
    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.display_name if partner else f"ID:{p['partner_id']}"

    e = discord.Embed(title="📸 Album uspomena", color=_LP)
    if not uspomene:
        e.description = (
            f"> **{ctx.author.display_name}** & **{partner_name}**\n"
            f">\n"
            f"> Album je prazan! Koristite `.putovanje` da\n"
            f"> napravite prve uspomene! ✈️"
        )
    else:
        linije = [f"> 📍 **{u['naziv']}** — {u['datum']}" for u in uspomene[-10:]]
        e.description = (
            f"> **{ctx.author.display_name}** & **{partner_name}**\n"
            f"> Ukupno uspomena: **{len(uspomene)}**\n"
            f">\n"
            + "\n".join(linije)
        )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .datum — Koliko ste zajedno
# ══════════════════════════════════════════════
@bot.command(name="datum")
async def datum(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Nisi u vezi ni braku!", color=_LP)); return

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.display_name if partner else f"ID:{p['partner_id']}"

    veza_date = p.get("veza_date") or p.get("brak_date")
    if not veza_date:
        await ctx.send(embed=discord.Embed(description="> ❌ Datum veze nije zabilježen.", color=_LP)); return

    try:
        start = datetime.strptime(veza_date, "%d.%m.%Y").replace(tzinfo=timezone.utc)
        now   = datetime.now(timezone.utc)
        diff  = now - start
        dani  = diff.days
        mj    = dani // 30
        god   = dani // 365
    except Exception:
        await ctx.send(embed=discord.Embed(description="> ❌ Greška pri čitanju datuma.", color=_LP)); return

    e = discord.Embed(title="📅 Datum veze", color=_LP)
    e.description = (
        f"> **{ctx.author.display_name}** & **{partner_name}**\n"
        f">\n"
        f"> Zajedno od: **{veza_date}**\n"
        f">\n"
        f"> ⏱️ **{dani} dana**\n"
        f"> 📅 **{mj} mjeseci**\n"
        f"> 🗓️ **{god} godina**"
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .godisnjica — Godišnjica
# ══════════════════════════════════════════════
@bot.command(name="godisnjica")
async def godisnjica(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Nisi u vezi ni braku!", color=_LP)); return

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.display_name if partner else f"ID:{p['partner_id']}"

    veza_date = p.get("veza_date") or p.get("brak_date")
    if not veza_date:
        await ctx.send(embed=discord.Embed(description="> ❌ Datum veze nije zabilježen.", color=_LP)); return

    try:
        start = datetime.strptime(veza_date, "%d.%m.%Y").replace(tzinfo=timezone.utc)
        now   = datetime.now(timezone.utc)
        # Sljedeća godišnjica
        sljedeca = start.replace(year=now.year)
        if sljedeca <= now:
            sljedeca = sljedeca.replace(year=now.year + 1)
        preostalo = sljedeca - now
        d = preostalo.days
        h = preostalo.seconds // 3600
    except Exception:
        await ctx.send(embed=discord.Embed(description="> ❌ Greška pri čitanju datuma.", color=_LP)); return

    e = discord.Embed(title="🎂 Godišnjica", color=_LP)
    e.description = (
        f"> **{ctx.author.display_name}** & **{partner_name}**\n"
        f">\n"
        f"> Veza od: **{veza_date}**\n"
        f"> Sljedeća godišnjica: **{sljedeca.strftime('%d.%m.%Y')}**\n"
        f">\n"
        f"> ⏰ Preostalo: **{d} dana i {h} sati**"
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .razina — Level vaše veze
# ══════════════════════════════════════════════
@bot.command(name="razina")
async def razina(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Nisi u vezi ni braku!", color=_LP)); return

    xp       = p.get("xp", 0)
    current, next_lvl = get_level(xp)
    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.display_name if partner else f"ID:{p['partner_id']}"

    linije = []
    for lvl in PARA_LEVELI:
        unlocked = xp >= lvl[1]
        current_tag = " ← VAŠA RAZINA" if lvl[0] == current[0] else ""
        lock = "✅" if unlocked else "🔒"
        linije.append(f"> `{lvl[0]:2}.` {lock} {lvl[2]} — {lvl[1]} XP{current_tag}")

    e = discord.Embed(title="📈 Level sistem za parove", color=_LP)
    e.description = (
        f"> **{ctx.author.display_name}** & **{partner_name}**\n"
        f">\n"
        + "\n".join(linije)
    )
    e.add_field(name="Vaš XP",      value=f"> **{xp} XP**", inline=True)
    e.add_field(name="Vaša razina", value=f"> {current[2]}", inline=True)
    if next_lvl:
        e.add_field(name="Sljedeća razina", value=f"> {next_lvl[1] - xp} XP nedostaje", inline=True)
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .statistika — Sve statistike para
# ══════════════════════════════════════════════
@bot.command(name="statistika")
async def statistika(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Nisi u vezi ni braku!", color=_LP)); return

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.display_name if partner else f"ID:{p['partner_id']}"
    xp           = p.get("xp", 0)
    love         = p.get("love", 0)
    current, _   = get_level(xp)
    best         = get_best_prsten(love)
    djeca_br     = len(p.get("djeca", []))
    uspomene_br  = len(p.get("uspomene", []))

    stan_data = get_stan(data, ctx.author.id, p["partner_id"])
    sobe_br   = sum(1 for v in stan_data.get("sobe", {}).values() if v)

    status_txt = "U braku 💍" if p["status"] == "brak" else "U vezi ❤️"
    e = discord.Embed(title=f"📊 Statistika para", color=_LP)
    e.description = f"> **{ctx.author.display_name}** & **{partner_name}**"
    e.add_field(name="Status",    value=f"> {status_txt}",        inline=True)
    e.add_field(name="Razina",    value=f"> {current[2]}",        inline=True)
    e.add_field(name="XP",        value=xp_bar(xp),               inline=False)
    e.add_field(name="Ljubav",    value=love_bar(love),            inline=False)
    e.add_field(name="Prsten",    value=f"> {best['emoji']} {best['naziv']}", inline=True)
    e.add_field(name="Djeca",     value=f"> **{djeca_br}**",       inline=True)
    e.add_field(name="Uspomene",  value=f"> **{uspomene_br}** putovanja", inline=True)
    e.add_field(name="Sobe",      value=f"> **{sobe_br}/6** soba", inline=True)

    if p.get("veza_date") or p.get("brak_date"):
        vd = p.get("veza_date") or p.get("brak_date")
        e.add_field(name="Zajedno od", value=f"> **{vd}**", inline=True)

    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .profil — Ljubavni profil
# ══════════════════════════════════════════════
STATUS_EMOJI = {None: "💔 Slobodan/na", "veza": "❤️ U vezi", "brak": "💍 U braku"}

@bot.command(name="profil")
async def profil(ctx: commands.Context, korisnik: discord.Member = None):
    if not await check_kanal(ctx, "ljubav"): return
    target = korisnik or ctx.author
    data   = load_data()
    p      = get_profile(data, target.id)
    love   = p.get("love", 0)
    xp     = p.get("xp", 0)
    best   = get_best_prsten(love)
    current, next_lvl = get_level(xp)

    e = discord.Embed(title=f"👤 Ljubavni profil — {target.display_name}", color=_LP)
    e.set_thumbnail(url=target.display_avatar.url)

    status_txt = STATUS_EMOJI.get(p["status"], "Nepoznato")
    e.description = f"> **Status:** {status_txt}\n> **Prsten:** {best['emoji']} {best['naziv']}\n> **Razina:** {current[2]}"

    if p["partner_id"] is not None:
        partner      = ctx.guild.get_member(p["partner_id"])
        partner_name = partner.mention if partner else f"<@{p['partner_id']}>"
        e.description += f"\n> **Partner:** {partner_name}"
        if p["status"] == "veza"  and p.get("veza_date"):
            e.description += f"\n> **Zajedno od:** {p['veza_date']}"
        elif p["status"] == "brak" and p.get("brak_date"):
            e.description += f"\n> **Vjenčani od:** {p['brak_date']}"
        if p.get("prsten"):
            e.description += f"\n> **Bračni prsten:** {p.get('prsten')}"

    e.add_field(name="💗 Bodovi ljubavi", value=love_bar(love), inline=False)
    e.add_field(name="⭐ XP",             value=xp_bar(xp),     inline=False)

    proslo_sleep = now_ts() - p.get("last_sleep", 0)
    proslo_srce  = now_ts() - p.get("last_srce",  0)
    proslo_izl   = now_ts() - p.get("last_izlet",  0)
    proslo_put   = now_ts() - p.get("last_putovanje", 0)
    e.add_field(name="🌙 Spavanje",   value=f"> {cd_txt(proslo_sleep, 8*3600)}",  inline=True)
    e.add_field(name="❤️ Srce",       value=f"> {cd_txt(proslo_srce,  24*3600)}", inline=True)
    e.add_field(name="🗺️ Izlet",      value=f"> {cd_txt(proslo_izl,   12*3600)}", inline=True)
    e.add_field(name="✈️ Putovanje",  value=f"> {cd_txt(proslo_put,   24*3600)}", inline=True)

    djeca_br = len(p.get("djeca", []))
    if djeca_br > 0:
        e.add_field(name="👶 Djeca", value=f"> **{djeca_br}**", inline=True)

    e.set_footer(text=f"{BOT_NAME} {VERSION} • Ljubavni sistem")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .razvod — Raskid/razvod
# ══════════════════════════════════════════════
RAZVOD_PORUKE = [
    "Ponekad putevi jednostavno krenu u različitim smjerovima... 💙",
    "Svaki kraj je i novi početak. 🌅",
    "Bolje je biti sretan/sretna sam/sama nego nesretan/nesretna s nekim. 💪",
]

@bot.command(name="razvod")
async def razvod(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Nisi u vezi ni braku!", color=_LP)); return

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.mention if partner else f"<@{p['partner_id']}>"
    tip          = "razvod" if p["status"] == "brak" else "raskid"

    e = discord.Embed(title=f"💔 Potvrda {tip}a", color=_LP)
    e.description = (
        f"> Da li si siguran/na da želiš **{tip}** s {partner_name}?\n"
        f">\n"
        f"> ⚠️ Svi bodovi ljubavi i prsten bit će izgubljeni!\n"
        f">\n"
        f"> ✅ Da, želim {tip}\n"
        f"> ❌ Odustani"
    )
    msg = await ctx.send(embed=e)
    await msg.add_reaction("✅")
    await msg.add_reaction("❌")

    def check(reaction, user):
        return user.id == ctx.author.id and str(reaction.emoji) in ["✅","❌"] and reaction.message.id == msg.id

    try:
        reaction, _ = await bot.wait_for("reaction_add", timeout=30.0, check=check)
    except asyncio.TimeoutError:
        await msg.edit(embed=discord.Embed(description="> ⏰ Potvrda istekla. Ništa nije promijenjeno.", color=_LP)); return

    if str(reaction.emoji) == "✅":
        pid       = p["partner_id"]
        p_partner = get_profile(data, pid)
        for pr in [p, p_partner]:
            pr.update({
                "partner_id": None, "status": None, "love": 0, "xp": 0,
                "last_sleep": 0, "last_srce": 0, "last_zagrljaj": 0,
                "last_poljubac": 0, "last_izlet": 0, "last_vecera": 0,
                "last_putovanje": 0, "last_obnova": 0,
                "veza_date": None, "brak_date": None, "prsten": None,
                "djeca": [], "ljubomora": 0, "uspomene": [],
            })
        data["stanovi"].pop(couple_key(ctx.author.id, pid), None)
        save_data(data)
        ok = discord.Embed(title=f"💔 {tip.capitalize()} je završen", color=_LP)
        ok.description = f"> *{random.choice(RAZVOD_PORUKE)}*\n>\n> Svi podaci su obrisani."
        await msg.edit(embed=ok)
    else:
        await msg.edit(embed=discord.Embed(description="> ✅ Odustao/la si. Ništa nije promijenjeno.", color=_LP))

# ══════════════════════════════════════════════
#   .stan — Pregled stana / kuće
# ══════════════════════════════════════════════
@bot.command(name="stan")
async def stan_cmd(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Nemaš partnera!", color=_LP)); return

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.display_name if partner else f"ID:{p['partner_id']}"
    s            = get_stan(data, ctx.author.id, p["partner_id"])

    naslov = "🏠 Vaša kuća" if s.get("kuca_kupljena") else "🏠 Stan"
    e = discord.Embed(title=naslov, color=_LP)
    e.description = f"> **{ctx.author.display_name}** & **{partner_name}**"

    # Sobe
    sobe_status = []
    SOBE_INFO = {
        "kuhinja":  ("🍳", "Kuhinja"),
        "spavaca":  ("🛏️", "Spavaća soba"),
        "kupatilo": ("🛁", "Kupatilo"),
        "vrt":      ("🌿", "Vrt"),
        "bazen":    ("🏊", "Bazen"),
        "garaza":   ("🏗️", "Garaža"),
    }
    sobe = s.get("sobe", {})
    for k, (emoji, naziv) in SOBE_INFO.items():
        status = "✅" if sobe.get(k) else "🔒"
        sobe_status.append(f"> {emoji} {naziv}: {status}")

    e.add_field(name="Sobe", value="\n".join(sobe_status), inline=False)
    sobe_br = sum(1 for v in sobe.values() if v)
    e.add_field(name="Kupljene sobe", value=f"> **{sobe_br}/6**", inline=True)

    if not s.get("kuca_kupljena"):
        e.add_field(name="💡 Savjet", value="> Kupi kuću sa `.kuca`\n> Opreмi sobe sa `.kupi soba_naziv`", inline=False)

    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .kuca — Kupi kuću
# ══════════════════════════════════════════════
@bot.command(name="kuca")
async def kuca(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u vezi da kupiš kuću!", color=_LP)); return

    s = get_stan(data, ctx.author.id, p["partner_id"])
    if s.get("kuca_kupljena"):
        await ctx.send(embed=discord.Embed(description="> ✅ Već imate kuću! Koristite `.stan` za pregled.", color=_LP)); return

    cijena = MARKET_ITEMS["kuca"]["cijena"]
    e_kupac = get_ekonomija(data, ctx.author.id)
    ukupno  = e_kupac["novac"] + e_kupac["banka"]

    if ukupno < cijena:
        e = discord.Embed(title="🏠 Kupovina kuće", color=_LP)
        e.description = (
            f"> 🏠 Cijena kuće: **{cijena:,} 💰**\n"
            f"> Tvoj novac: **{ukupno:,} 💰**\n"
            f"> Nedostaje: **{cijena - ukupno:,} 💰**\n"
            f">\n"
            f"> Zaradi novac sa `.rad` i `.plata`!"
        )
        await ctx.send(embed=e); return

    # Skini novac
    if e_kupac["novac"] >= cijena:
        e_kupac["novac"] -= cijena
    else:
        ostatak = cijena - e_kupac["novac"]
        e_kupac["novac"] = 0
        e_kupac["banka"] -= ostatak

    s["kuca_kupljena"] = True
    save_data(data)

    partner      = ctx.guild.get_member(p["partner_id"])
    partner_name = partner.mention if partner else f"<@{p['partner_id']}>"
    e = discord.Embed(title="🏠 Kuća kupljena!", color=_LP)
    e.description = (
        f"> **{ctx.author.mention}** i **{partner_name}** kupili su kuću!\n"
        f">\n"
        f"> 🏠 Platili ste: **{cijena:,} 💰**\n"
        f"> Sada opremite sobe sa `.soba` komandama!"
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .soba / .kuhinja / .spavaca / itd.
# ══════════════════════════════════════════════
async def kupi_sobu(ctx: commands.Context, soba_id: str):
    if not await check_kanal(ctx, "ljubav"): return
    data = load_data()
    p    = get_profile(data, ctx.author.id)

    if p["status"] is None or p["partner_id"] is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u vezi da kupiš sobu!", color=_LP)); return

    s = get_stan(data, ctx.author.id, p["partner_id"])
    if not s.get("kuca_kupljena"):
        await ctx.send(embed=discord.Embed(description="> ❌ Prvo kupi kuću sa `.kuca`!", color=_LP)); return

    item = MARKET_ITEMS.get(soba_id)
    if not item:
        await ctx.send(embed=discord.Embed(description="> ❌ Nepoznata soba.", color=_LP)); return

    sobe = s.get("sobe", {})
    if sobe.get(soba_id):
        await ctx.send(embed=discord.Embed(
            description=f"> ✅ Već imate **{item['emoji']} {item['naziv']}**!",
            color=_LP
        )); return

    cijena  = item["cijena"]
    e_kupac = get_ekonomija(data, ctx.author.id)
    ukupno  = e_kupac["novac"] + e_kupac["banka"]

    if ukupno < cijena:
        e = discord.Embed(title=f"{item['emoji']} Kupovina sobe", color=_LP)
        e.description = (
            f"> Cijena: **{cijena:,} 💰**\n"
            f"> Tvoj novac: **{ukupno:,} 💰**\n"
            f"> Nedostaje: **{cijena - ukupno:,} 💰**"
        )
        await ctx.send(embed=e); return

    if e_kupac["novac"] >= cijena:
        e_kupac["novac"] -= cijena
    else:
        ostatak = cijena - e_kupac["novac"]
        e_kupac["novac"] = 0
        e_kupac["banka"] -= ostatak

    sobe[soba_id] = True
    s["sobe"] = sobe
    save_data(data)

    e = discord.Embed(title=f"{item['emoji']} Soba kupljena!", color=_LP)
    e.description = (
        f"> **{item['emoji']} {item['naziv']}** je dodana u vašu kuću!\n"
        f"> Platili ste: **{cijena:,} 💰**\n"
        f">\n"
        f"> *{item['opis']}*"
    )
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

@bot.command(name="soba")
async def soba(ctx: commands.Context, naziv: str = None):
    if not await check_kanal(ctx, "ljubav"): return
    if naziv is None:
        data = load_data()
        p    = get_profile(data, ctx.author.id)
        if p["status"] is None or p["partner_id"] is None:
            await ctx.send(embed=discord.Embed(description="> ❌ Moraš biti u vezi!", color=_LP)); return
        s = get_stan(data, ctx.author.id, p["partner_id"])
        sobe = s.get("sobe", {})
        SOBE_INFO = {
            "kuhinja":  ("🍳", "Kuhinja",       500),
            "spavaca":  ("🛏️", "Spavaća soba",  400),
            "kupatilo": ("🛁", "Kupatilo",       300),
            "vrt":      ("🌿", "Vrt",            600),
            "bazen":    ("🏊", "Bazen",          2000),
            "garaza":   ("🏗️", "Garaža",         800),
        }
        linije = []
        for k, (emoji, naziv_s, cijena) in SOBE_INFO.items():
            status = "✅ Kupljeno" if sobe.get(k) else f"🔒 {cijena:,} 💰"
            linije.append(f"> {emoji} **{naziv_s}** — {status}")
        e = discord.Embed(title="🏠 Sobe u kući", color=_LP)
        e.description = "\n".join(linije)
        e.set_footer(text="Kupi sobu sa .kuhinja, .spavaca, .kupatilo, .vrt, .bazen ili .garaza")
        await ctx.send(embed=e)
        return
    await kupi_sobu(ctx, naziv.lower())

@bot.command(name="kuhinja")
async def kuhinja(ctx): await kupi_sobu(ctx, "kuhinja")

@bot.command(name="spavaca")
async def spavaca(ctx): await kupi_sobu(ctx, "spavaca")

@bot.command(name="kupatilo")
async def kupatilo(ctx): await kupi_sobu(ctx, "kupatilo")

@bot.command(name="vrt")
async def vrt(ctx): await kupi_sobu(ctx, "vrt")

@bot.command(name="bazen")
async def bazen(ctx): await kupi_sobu(ctx, "bazen")

@bot.command(name="garaza")
async def garaza(ctx): await kupi_sobu(ctx, "garaza")

# ══════════════════════════════════════════════
#   .namjestaj — Kupi namještaj
# ══════════════════════════════════════════════
@bot.command(name="namjestaj")
async def namjestaj(ctx: commands.Context):
    if not await check_kanal(ctx, "ljubav"): return
    NAMJESTAJ_LISTA = [
        ("🛋️", "Sofa",        200),
        ("🪑", "Stolica",      50),
        ("🖼️", "Slika",        80),
        ("🪴", "Biljka",       30),
        ("📺", "Televizor",    400),
        ("🎮", "PlayStation",  600),
        ("🎸", "Gitara",       350),
        ("📚", "Polica knjiga", 150),
    ]
    data    = load_data()
    e_kupac = get_ekonomija(data, ctx.author.id)
    linije  = [f"> {emoji} **{naziv}** — {cijena:,} 💰" for emoji, naziv, cijena in NAMJESTAJ_LISTA]
    e = discord.Embed(title="🪑 Namještaj", color=_LP)
    e.description = "\n".join(linije) + f"\n>\n> Tvoj novac: **{e_kupac['novac']:,} 💰**"
    e.set_footer(text=f"Koristi .market za kupovinu • {BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   EKONOMIJA
# ══════════════════════════════════════════════

@bot.command(name="rad")
async def rad(ctx: commands.Context):
    data = load_data()
    e    = get_ekonomija(data, ctx.author.id)

    proslo = now_ts() - e.get("last_rad", 0)
    posao  = e.get("posao", "Nezaposlen")

    posao_info = None
    for p_info in POSLOVI:
        if p_info["naziv"] == posao:
            posao_info = p_info
            break

    if posao == "Nezaposlen" or not posao_info:
        # Auto-assign a job
        posao_info = POSLOVI[0]
        e["posao"] = posao_info["naziv"]
        save_data(data)

    cooldown = posao_info.get("rad_min", 60) * 60

    if proslo < cooldown:
        pre = cooldown - proslo
        await ctx.send(embed=discord.Embed(
            description=f"> ⏳ Već si radio/la! Sljedeće radno mjesto za **{pre//3600}h {(pre%3600)//60}m {pre%60}s**.",
            color=_LP
        )); return

    zarada = random.randint(posao_info["plata_min"], posao_info["plata_max"])
    e["novac"]   = e.get("novac", 0) + zarada
    e["last_rad"] = now_ts()
    save_data(data)

    RAD_PORUKE = [
        f"Odlično si obavio/la posao!",
        f"Šef je zadovoljan!",
        f"Produktivan radni dan!",
        f"Marljivo si radio/la!",
    ]
    emb = discord.Embed(title="💼 Rad", color=_LP)
    emb.description = (
        f"> 💼 Posao: **{e['posao']}**\n"
        f"> {random.choice(RAD_PORUKE)}\n"
        f">\n"
        f"> 💰 Zaradio/la si: **{zarada:,} 💰**\n"
        f"> 💳 Ukupno: **{e['novac']:,} 💰**"
    )
    emb.set_footer(text=f"Cooldown: {posao_info['rad_min']}min • {BOT_NAME} {VERSION}")
    await ctx.send(embed=emb)

@bot.command(name="plata")
async def plata(ctx: commands.Context):
    data = load_data()
    e    = get_ekonomija(data, ctx.author.id)

    proslo = now_ts() - e.get("last_plata", 0)
    if proslo < 24 * 3600:
        pre = 24 * 3600 - proslo
        await ctx.send(embed=discord.Embed(
            description=f"> ⏳ Sljedeća plata za **{pre//3600}h {(pre%3600)//60}m**.",
            color=_LP
        )); return

    posao = e.get("posao", "Nezaposlen")
    posao_info = next((p for p in POSLOVI if p["naziv"] == posao), POSLOVI[0])
    plata_iznos = posao_info["plata_max"] * 5

    e["novac"]     = e.get("novac", 0) + plata_iznos
    e["last_plata"] = now_ts()
    save_data(data)

    emb = discord.Embed(title="💵 Dnevna plata!", color=_LP)
    emb.description = (
        f"> 💼 Posao: **{posao}**\n"
        f"> 💵 Primio/la si dnevnu platu: **{plata_iznos:,} 💰**\n"
        f"> 💳 Ukupno: **{e['novac']:,} 💰**"
    )
    emb.set_footer(text=f"Cooldown: 24h • {BOT_NAME} {VERSION}")
    await ctx.send(embed=emb)

@bot.command(name="novac")
async def novac(ctx: commands.Context, korisnik: discord.Member = None):
    target = korisnik or ctx.author
    data   = load_data()
    e      = get_ekonomija(data, target.id)

    emb = discord.Embed(title=f"💰 Novčanik — {target.display_name}", color=_LP)
    emb.description = (
        f"> 💳 Gotovina: **{e['novac']:,} 💰**\n"
        f"> 🏦 Banka: **{e['banka']:,} 💰**\n"
        f"> 💎 Ukupno: **{e['novac'] + e['banka']:,} 💰**\n"
        f">\n"
        f"> 💼 Posao: **{e.get('posao','Nezaposlen')}**"
    )
    emb.set_thumbnail(url=target.display_avatar.url)
    emb.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=emb)

@bot.command(name="banka")
async def banka_cmd(ctx: commands.Context):
    data = load_data()
    e    = get_ekonomija(data, ctx.author.id)

    emb = discord.Embed(title="🏦 Banka", color=_LP)
    emb.description = (
        f"> 🏦 Stanje na računu: **{e['banka']:,} 💰**\n"
        f"> 💳 Gotovina: **{e['novac']:,} 💰**\n"
        f">\n"
        f"> Koristite `.uplati <iznos>` ili `.podigni <iznos>`"
    )
    emb.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=emb)

@bot.command(name="uplati")
async def uplati(ctx: commands.Context, iznos: int = None):
    if iznos is None or iznos <= 0:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi iznos: `.uplati 500`", color=_LP)); return
    data = load_data()
    e    = get_ekonomija(data, ctx.author.id)

    if e["novac"] < iznos:
        await ctx.send(embed=discord.Embed(
            description=f"> ❌ Nemaš dovoljno gotovine! Imaš **{e['novac']:,} 💰**.",
            color=_LP
        )); return

    e["novac"] -= iznos
    e["banka"] = e.get("banka", 0) + iznos
    save_data(data)

    emb = discord.Embed(title="🏦 Uplata", color=_LP)
    emb.description = (
        f"> 💰 Uplaćeno: **{iznos:,} 💰** u banku\n"
        f"> 💳 Gotovina: **{e['novac']:,} 💰**\n"
        f"> 🏦 Banka: **{e['banka']:,} 💰**"
    )
    emb.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=emb)

@bot.command(name="podigni")
async def podigni(ctx: commands.Context, iznos: int = None):
    if iznos is None or iznos <= 0:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi iznos: `.podigni 500`", color=_LP)); return
    data = load_data()
    e    = get_ekonomija(data, ctx.author.id)

    if e.get("banka", 0) < iznos:
        await ctx.send(embed=discord.Embed(
            description=f"> ❌ Nemaš dovoljno u banci! Imaš **{e.get('banka',0):,} 💰**.",
            color=_LP
        )); return

    e["banka"]  = e.get("banka", 0) - iznos
    e["novac"] += iznos
    save_data(data)

    emb = discord.Embed(title="🏦 Podizanje", color=_LP)
    emb.description = (
        f"> 💰 Podignuto: **{iznos:,} 💰** iz banke\n"
        f"> 💳 Gotovina: **{e['novac']:,} 💰**\n"
        f"> 🏦 Banka: **{e['banka']:,} 💰**"
    )
    emb.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=emb)

@bot.command(name="transfer")
async def transfer(ctx: commands.Context, target: discord.Member = None, iznos: int = None):
    if target is None or iznos is None or iznos <= 0:
        await ctx.send(embed=discord.Embed(description="> ❌ Koristi: `.transfer @Korisnik 500`", color=_LP)); return
    if target.id == ctx.author.id:
        await ctx.send(embed=discord.Embed(description="> ❌ Ne možeš transferovati samom sebi!", color=_LP)); return

    data    = load_data()
    e_from  = get_ekonomija(data, ctx.author.id)
    e_to    = get_ekonomija(data, target.id)

    if e_from["novac"] < iznos:
        await ctx.send(embed=discord.Embed(
            description=f"> ❌ Nemaš dovoljno gotovine! Imaš **{e_from['novac']:,} 💰**.",
            color=_LP
        )); return

    e_from["novac"] -= iznos
    e_to["novac"]   += iznos
    save_data(data)

    emb = discord.Embed(title="💸 Transfer", color=_LP)
    emb.description = (
        f"> **{ctx.author.mention}** → **{target.mention}**\n"
        f">\n"
        f"> 💰 Poslano: **{iznos:,} 💰**\n"
        f"> Tvoja gotovina: **{e_from['novac']:,} 💰**"
    )
    emb.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=emb)

@bot.command(name="market")
async def market(ctx: commands.Context):
    data = load_data()
    e    = get_ekonomija(data, ctx.author.id)

    kategorije = {}
    for item_id, item in MARKET_ITEMS.items():
        kat = item.get("kategorija", "ostalo")
        if kat not in kategorije:
            kategorije[kat] = []
        kategorije[kat].append((item_id, item))

    KAT_NAZIVI = {
        "poklon":     "🎁 Pokloni",
        "luksuz":     "💎 Luksuz",
        "nekretnina": "🏠 Nekretnine",
        "soba":       "🛋️ Sobe",
        "ostalo":     "📦 Ostalo",
    }

    emb = discord.Embed(title="🛒 Tržište", color=_LP)
    for kat, stavke in kategorije.items():
        linije = [f"> `{iid}` {item['emoji']} **{item['naziv']}** — {item['cijena']:,} 💰" for iid, item in stavke]
        emb.add_field(name=KAT_NAZIVI.get(kat, kat), value="\n".join(linije), inline=False)
    emb.add_field(name="💳 Tvoj novac", value=f"> **{e['novac']:,} 💰** gotovina\n> **{e['banka']:,} 💰** banka", inline=False)
    emb.set_footer(text=f"Kupuj sa .kupi <naziv> • Prodaj sa .prodaj <naziv> • {BOT_NAME} {VERSION}")
    await ctx.send(embed=emb)

@bot.command(name="kupi")
async def kupi(ctx: commands.Context, item_id: str = None):
    if item_id is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Navedi predmet: `.kupi ruza`\n> Pogledaj tržište sa `.market`", color=_LP)); return

    item_id = item_id.lower()
    item = MARKET_ITEMS.get(item_id)
    if not item:
        await ctx.send(embed=discord.Embed(description=f"> ❌ Predmet **{item_id}** nije pronađen. Pogledaj `.market`!", color=_LP)); return

    data   = load_data()
    e_data = get_ekonomija(data, ctx.author.id)

    if item.get("kategorija") == "soba":
        await kupi_sobu(ctx, item_id)
        return

    if item.get("kategorija") == "nekretnina" and item_id == "kuca":
        await ctx.invoke(kuca)
        return

    if e_data["novac"] < item["cijena"]:
        emb = discord.Embed(title="❌ Nemaš dovoljno novca", color=_LP)
        emb.description = (
            f"> {item['emoji']} **{item['naziv']}** — {item['cijena']:,} 💰\n"
            f"> Tvoj novac: **{e_data['novac']:,} 💰**\n"
            f"> Nedostaje: **{item['cijena'] - e_data['novac']:,} 💰**"
        )
        await ctx.send(embed=emb); return

    e_data["novac"] -= item["cijena"]
    inv = e_data.get("inventar", {})
    inv[item_id] = inv.get(item_id, 0) + 1
    e_data["inventar"] = inv
    save_data(data)

    emb = discord.Embed(title=f"{item['emoji']} Kupljeno!", color=_LP)
    emb.description = (
        f"> Kupio/la si **{item['emoji']} {item['naziv']}**!\n"
        f"> Platili ste: **{item['cijena']:,} 💰**\n"
        f"> Gotovina: **{e_data['novac']:,} 💰**\n"
        f">\n"
        f"> *{item['opis']}*"
    )
    emb.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=emb)

@bot.command(name="pokloni")
async def pokloni_cmd(ctx: commands.Context, target: discord.Member = None, item_id: str = None):
    if target is None or item_id is None:
        await ctx.send(embed=discord.Embed(description="> ❌ Koristi: `.pokloni @Korisnik ruza`\n> Pogledaj inventar sa `.novac`", color=_LP)); return

    item_id = item_id.lower()
    item = MARKET_ITEMS.get(item_id)
    if not item:
        await ctx.send(embed=discord.Embed(description=f"> ❌ Predmet **{item_id}** nije pronađen.", color=_LP)); return

    data   = load_data()
    e_from = get_ekonomija(data, ctx.author.id)
    inv    = e_from.get("inventar", {})

    if inv.get(item_id, 0) < 1:
        await ctx.send(embed=discord.Embed(description=f"> ❌ Nemaš **{item['naziv']}** u inventaru!\n> Kupi ga sa `.kupi {item_id}`.", color=_LP)); return

    inv[item_id] -= 1
    if inv[item_id] == 0:
        del inv[item_id]
    e_from["inventar"] = inv

    e_to  = get_ekonomija(data, target.id)
    inv_t = e_to.get("inventar", {})
    inv_t[item_id] = inv_t.get(item_id, 0) + 1
    e_to["inventar"] = inv_t
    save_data(data)

    emb = discord.Embed(title=f"{item['emoji']} Poklon poslan!", color=_LP)
    emb.description = (
        f"> **{ctx.author.mention}** poklanja {item['emoji']} **{item['naziv']}**\n"
        f"> osobi **{target.mention}**!"
    )
    emb.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=emb)

# ══════════════════════════════════════════════
#   Brze poklon komande
# ══════════════════════════════════════════════
async def brzi_poklon(ctx: commands.Context, target: discord.Member, item_id: str):
    if not await check_kanal(ctx, "ljubav"): return
    if target is None:
        await ctx.send(embed=discord.Embed(description=f"> ❌ Navedi korisnika: `.{item_id} @Korisnik`", color=_LP)); return
    item = MARKET_ITEMS.get(item_id, {})
    emoji = item.get("emoji", "🎁")
    naziv = item.get("naziv", item_id)
    e = discord.Embed(title=f"{emoji} Poklon!", color=_LP)
    e.description = f"> **{ctx.author.mention}** šalje {emoji} **{naziv}** osobi **{target.mention}**!\n> *S ljubavlju!* 💕"
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

@bot.command(name="ruza")
async def ruza(ctx: commands.Context, target: discord.Member = None):
    await brzi_poklon(ctx, target, "ruza")

@bot.command(name="ogrlica")
async def ogrlica_cmd(ctx: commands.Context, target: discord.Member = None):
    await brzi_poklon(ctx, target, "ogrlica")

@bot.command(name="sat")
async def sat_cmd(ctx: commands.Context, target: discord.Member = None):
    await brzi_poklon(ctx, target, "sat")

@bot.command(name="parfem")
async def parfem_cmd(ctx: commands.Context, target: discord.Member = None):
    await brzi_poklon(ctx, target, "parfem")

@bot.command(name="auto")
async def auto_cmd(ctx: commands.Context, target: discord.Member = None):
    await brzi_poklon(ctx, target, "auto")

@bot.command(name="jahte")
async def jahte_cmd(ctx: commands.Context, target: discord.Member = None):
    await brzi_poklon(ctx, target, "jahta")

# ══════════════════════════════════════════════
#   RIBOLOV SISTEM
# ══════════════════════════════════════════════
@bot.command(name="pecanje")
async def pecanje(ctx: commands.Context):
    if not await check_kanal(ctx, "pecanje"): return
    data = load_data()
    r    = get_ribolov(data, ctx.author.id)

    proslo = now_ts() - r["last_pecanje"]
    if proslo < 30 * 60:
        pre = 30 * 60 - proslo
        await ctx.send(embed=discord.Embed(
            description=f"> ⏳ Već si pecao/la! Sljedeće pecanje za **{pre//60}m {pre%60}s**.",
            color=_LP
        )); return

    e = discord.Embed(title="🎣 Ribolov", color=_LP)
    e.description = f"> {random.choice(PECANJE_PORUKE)}"
    msg = await ctx.send(embed=e)
    await asyncio.sleep(2)

    if random.random() < 0.10:
        r["last_pecanje"] = now_ts()
        save_data(data)
        e.description = f"> 😅 {random.choice(PECANJE_PROMASI)}"
        await msg.edit(embed=e); return

    riba = pecaj_ribu()
    r["last_pecanje"] = now_ts()
    r["ukupno_riba"]  = r.get("ukupno_riba", 0) + 1
    inventar          = r.get("inventar", {})
    inventar[riba["id"]] = inventar.get(riba["id"], 0) + 1
    r["inventar"]     = inventar

    stara_rar = r.get("najrjedja")
    nova_rar  = riba["raritet"]
    if stara_rar is None or RARITET_POREDAK.index(nova_rar) > RARITET_POREDAK.index(stara_rar):
        r["najrjedja"] = nova_rar

    save_data(data)
    nivo, _ = ribar_nivo(r["ukupno_riba"])
    rar_emoji = RARITET_EMOJI.get(riba["raritet"], "")

    e = discord.Embed(title="🎣 Uhvatio/la si ribu!", color=_LP)
    e.description = (
        f"> {riba['emoji']} **{riba['naziv']}** uhvaćeno!\n"
        f">\n"
        f"> Raritet: {rar_emoji} **{riba['raritet']}**\n"
        f"> Vrijednost: **{riba['coins']} coina**\n"
        f">\n"
        f"> Ukupno riba: **{r['ukupno_riba']}** | Nivo ribara: **{nivo}**"
    )
    if riba["coins"] == 0:
        e.description += "\n> *(Đubre nema vrijednost)*"
    e.set_footer(text=f"Cooldown: 30min • {BOT_NAME} {VERSION}")
    await msg.edit(embed=e)

@bot.command(name="ribnjak")
async def ribnjak(ctx: commands.Context, korisnik: discord.Member = None):
    if not await check_kanal(ctx, "pecanje"): return
    target = korisnik or ctx.author
    data   = load_data()
    r      = get_ribolov(data, target.id)
    inv    = r.get("inventar", {})

    if not inv:
        await ctx.send(embed=discord.Embed(
            description=f"> 🎣 **{target.display_name}** još nema riba u inventaru!",
            color=_LP
        )); return

    def riba_sortkey(rid):
        info = riba_po_id(rid)
        return RARITET_POREDAK.index(info["raritet"]) if info else -1

    linije = []
    ukupna_vr = 0
    for rid in sorted(inv.keys(), key=riba_sortkey, reverse=True):
        kolicina = inv[rid]
        info     = riba_po_id(rid)
        if info:
            rar_e  = RARITET_EMOJI.get(info["raritet"], "")
            vr     = info["coins"] * kolicina
            ukupna_vr += vr
            linije.append(f"> {info['emoji']} **{info['naziv']}** x{kolicina} — {rar_e} — **{vr} coina**")

    nivo, _ = ribar_nivo(r.get("ukupno_riba", 0))
    e = discord.Embed(title=f"🐠 Ribnjak — {target.display_name}", color=_LP)
    e.description = "\n".join(linije)
    e.add_field(name="💰 Ukupna vrijednost", value=f"> **{ukupna_vr} coina**",         inline=True)
    e.add_field(name="🐟 Ukupno riba",       value=f"> **{r.get('ukupno_riba', 0)}**", inline=True)
    e.add_field(name="🎣 Nivo ribara",        value=f"> **{nivo}**",                    inline=True)
    e.set_footer(text=f"Koristi .prodaj da prodaš sve ribe • {BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

@bot.command(name="prodaj")
async def prodaj(ctx: commands.Context):
    if not await check_kanal(ctx, "pecanje"): return
    data = load_data()
    r    = get_ribolov(data, ctx.author.id)
    inv  = r.get("inventar", {})

    if not inv:
        await ctx.send(embed=discord.Embed(description="> ❌ Nemaš riba za prodati!", color=_LP)); return

    ukupno  = 0
    detalji = []
    for rid, kolicina in inv.items():
        info = riba_po_id(rid)
        if info and info["coins"] > 0:
            zarada = info["coins"] * kolicina
            ukupno += zarada
            detalji.append(f"> {info['emoji']} {info['naziv']} x{kolicina} = **{zarada} coina**")

    r["coins"]    = r.get("coins", 0) + ukupno
    r["inventar"] = {}
    save_data(data)

    e = discord.Embed(title="💰 Riba prodana!", color=_LP)
    if detalji:
        e.description = "\n".join(detalji) + f"\n>\n> 💰 Ukupno zarade: **{ukupno} coina**\n> 🪙 Tvoji coini: **{r['coins']} coina**"
    else:
        e.description = "> Imao/la si samo đubre — zarade 0 coina.\n> Inventar je očišćen."
    e.set_footer(text=f"{BOT_NAME} {VERSION} • Ribolov sistem")
    await ctx.send(embed=e)

@bot.command(name="ribar")
async def ribar_profil(ctx: commands.Context, korisnik: discord.Member = None):
    if not await check_kanal(ctx, "pecanje"): return
    target = korisnik or ctx.author
    data   = load_data()
    r      = get_ribolov(data, target.id)

    ukupno_riba = r.get("ukupno_riba", 0)
    coins       = r.get("coins", 0)
    najrjedja   = r.get("najrjedja", "Ništa još")
    nivo, sl    = ribar_nivo(ukupno_riba)

    proslo = now_ts() - r.get("last_pecanje", 0)
    if proslo >= 30 * 60:
        cd = "✅ Dostupno"
    else:
        pre = 30 * 60 - proslo
        cd  = f"⏳ {pre//60}m {pre%60}s"

    nivo_max = 10
    pct      = min(nivo / nivo_max, 1.0)
    filled   = int(pct * 10)
    nivo_bar = "🟦" * filled + "⬜" * (10 - filled) + f" Nivo {nivo}/{nivo_max}"

    e = discord.Embed(title=f"🎣 Ribar profil — {target.display_name}", color=_LP)
    e.set_thumbnail(url=target.display_avatar.url)
    e.description = (
        f"> **Nivo:** {nivo_bar}\n"
        f"> **Ukupno ulovljeno:** {ukupno_riba} riba\n"
        f"> **Coini:** {coins:,}\n"
        f"> **Najrjeđa ulovljena:** {RARITET_EMOJI.get(najrjedja, '')} {najrjedja}\n"
        f"> **Sljedeće pecanje:** {cd}"
    )
    if sl:
        e.description += f"\n> **Do sljedećeg nivoa:** {sl - ukupno_riba} riba"
    e.set_footer(text=f"{BOT_NAME} {VERSION} • Ribolov sistem")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   LEADERBOARDI
# ══════════════════════════════════════════════
@bot.command(name="topljubav")
async def topljubav(ctx: commands.Context):
    data  = load_data()
    rels  = data.get("relationships", {})
    lista = []
    seen  = set()

    for uid_str, p in rels.items():
        uid = int(uid_str)
        pid = p.get("partner_id")
        if pid and p.get("status"):
            ck = couple_key(uid, pid)
            if ck not in seen:
                seen.add(ck)
                m1 = ctx.guild.get_member(uid)
                m2 = ctx.guild.get_member(pid)
                if m1 and m2:
                    lista.append((m1.display_name, m2.display_name, p.get("love", 0)))

    lista.sort(key=lambda x: x[2], reverse=True)
    top = lista[:10]

    if not top:
        await ctx.send(embed=discord.Embed(description="> ❤️ Još nema parova na serveru!", color=_LP)); return

    medalje = ["🥇","🥈","🥉","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣","🔟"]
    linije  = [f"> {medalje[i]} **{n1}** ❤️ **{n2}** — {love:,} bodova" for i, (n1, n2, love) in enumerate(top)]

    e = discord.Embed(title="❤️ Top Ljubavnih Parova", color=_LP)
    e.description = "\n".join(linije)
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

@bot.command(name="topxp")
async def topxp(ctx: commands.Context):
    data  = load_data()
    rels  = data.get("relationships", {})
    lista = []
    seen  = set()

    for uid_str, p in rels.items():
        uid = int(uid_str)
        pid = p.get("partner_id")
        if pid and p.get("status"):
            ck = couple_key(uid, pid)
            if ck not in seen:
                seen.add(ck)
                m1 = ctx.guild.get_member(uid)
                m2 = ctx.guild.get_member(pid)
                if m1 and m2:
                    xp = p.get("xp", 0)
                    current, _ = get_level(xp)
                    lista.append((m1.display_name, m2.display_name, xp, current[2]))

    lista.sort(key=lambda x: x[2], reverse=True)
    top = lista[:10]

    if not top:
        await ctx.send(embed=discord.Embed(description="> ⭐ Još nema parova s XP-om!", color=_LP)); return

    medalje = ["🥇","🥈","🥉","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣","🔟"]
    linije  = [f"> {medalje[i]} **{n1}** & **{n2}** — {xp:,} XP {lvl}" for i, (n1, n2, xp, lvl) in enumerate(top)]

    e = discord.Embed(title="⭐ Top XP Parova", color=_LP)
    e.description = "\n".join(linije)
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

@bot.command(name="topbogati")
async def topbogati(ctx: commands.Context):
    data  = load_data()
    ekon  = data.get("ekonomija", {})
    lista = []

    for uid_str, e in ekon.items():
        try:
            member = ctx.guild.get_member(int(uid_str))
            if member:
                ukupno = e.get("novac", 0) + e.get("banka", 0)
                lista.append((member.display_name, ukupno, e.get("posao", "?")))
        except Exception:
            pass

    lista.sort(key=lambda x: x[1], reverse=True)
    top = lista[:10]

    if not top:
        await ctx.send(embed=discord.Embed(description="> 💰 Još nema korisnika s novcem!", color=_LP)); return

    medalje = ["🥇","🥈","🥉","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣","🔟"]
    linije  = [f"> {medalje[i]} **{ime}** — {ukupno:,} 💰 | {posao}" for i, (ime, ukupno, posao) in enumerate(top)]

    e = discord.Embed(title="💰 Top Bogatih", color=_LP)
    e.description = "\n".join(linije)
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

@bot.command(name="topparovi")
async def topparovi(ctx: commands.Context):
    data  = load_data()
    rels  = data.get("relationships", {})
    lista = []
    seen  = set()

    for uid_str, p in rels.items():
        uid = int(uid_str)
        pid = p.get("partner_id")
        if pid and p.get("status") == "brak":
            ck = couple_key(uid, pid)
            if ck not in seen:
                seen.add(ck)
                m1 = ctx.guild.get_member(uid)
                m2 = ctx.guild.get_member(pid)
                if m1 and m2:
                    djeca_br = len(p.get("djeca", []))
                    lista.append((m1.display_name, m2.display_name, p.get("brak_date","?"), djeca_br))

    top = lista[:10]
    if not top:
        await ctx.send(embed=discord.Embed(description="> 💍 Još nema bračnih parova!", color=_LP)); return

    medalje = ["🥇","🥈","🥉","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣","🔟"]
    linije  = [f"> {medalje[i]} **{n1}** 💍 **{n2}** — od {datum} | 👶 {djeca}" for i, (n1, n2, datum, djeca) in enumerate(top)]

    e = discord.Embed(title="💍 Bračni parovi", color=_LP)
    e.description = "\n".join(linije)
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

@bot.command(name="topstanovi")
async def topstanovi(ctx: commands.Context):
    data   = load_data()
    stan_d = data.get("stanovi", {})
    lista  = []

    for ck, s in stan_d.items():
        if not s.get("kuca_kupljena"):
            continue
        ids = ck.split("_")
        if len(ids) == 2:
            m1 = ctx.guild.get_member(int(ids[0]))
            m2 = ctx.guild.get_member(int(ids[1]))
            if m1 and m2:
                sobe_br = sum(1 for v in s.get("sobe", {}).values() if v)
                lista.append((m1.display_name, m2.display_name, sobe_br))

    lista.sort(key=lambda x: x[2], reverse=True)
    top = lista[:10]

    if not top:
        await ctx.send(embed=discord.Embed(description="> 🏠 Još nema parova s kućom!", color=_LP)); return

    medalje = ["🥇","🥈","🥉","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣","🔟"]
    linije  = [f"> {medalje[i]} **{n1}** & **{n2}** — {sobe}/6 soba" for i, (n1, n2, sobe) in enumerate(top)]

    e = discord.Embed(title="🏠 Top Stanovi/Kuće", color=_LP)
    e.description = "\n".join(linije)
    e.set_footer(text=f"{BOT_NAME} {VERSION}")
    await ctx.send(embed=e)

@bot.command(name="top-ribar")
async def top_ribar(ctx: commands.Context):
    if not await check_kanal(ctx, "pecanje"): return
    data  = load_data()
    lista = []

    for uid_str, r in data.get("ribolov", {}).items():
        try:
            member = ctx.guild.get_member(int(uid_str))
            if member:
                lista.append((member.display_name, r.get("ukupno_riba", 0), r.get("coins", 0)))
        except Exception:
            pass

    lista.sort(key=lambda x: x[1], reverse=True)
    top = lista[:10]

    if not top:
        await ctx.send(embed=discord.Embed(description="> 🎣 Još nema ribara na serveru!", color=_LP)); return

    medalje = ["🥇","🥈","🥉","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣","🔟"]
    linije  = [f"> {medalje[i]} **{ime}** — {ukupno} riba | {coins:,} coina" for i, (ime, ukupno, coins) in enumerate(top)]

    e = discord.Embed(title="🎣 Top 10 Ribara", color=_LP)
    e.description = "\n".join(linije)
    e.set_footer(text=f"{BOT_NAME} {VERSION} • Ribolov sistem")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#   .pomoc — Sve komande
# ══════════════════════════════════════════════
@bot.command(name="pomoc")
async def pomoc(ctx: commands.Context, stranica: str = "1"):
    stranica = str(stranica).lower()

    if stranica in ("2", "brak", "ekonomija"):
        e = discord.Embed(title="📖 Pomoc — Strana 2/3", color=_LP)
        e.add_field(name="💍 Brak & Porodica", value=(
            "> `.brak @Partner` — Prijedlog za brak\n"
            "> `.prsten @Partner` — Brak s prstenom\n"
            "> `.svadba` — Svadba ceremonija\n"
            "> `.obnova` — Obnovi zavjete (7d)\n"
            "> `.zakletva [tekst]` — Bračna zakletva\n"
            "> `.beba` — Dobij dijete\n"
            "> `.djeca` — Pregled porodice\n"
            "> `.razina` — Level vaše veze\n"
            "> `.statistika` — Sve statistike para\n"
            "> `.album` — Uspomene s putovanja"
        ), inline=False)
        e.add_field(name="💰 Ekonomija", value=(
            "> `.rad` — Radi za novac\n"
            "> `.plata` — Dnevna plata (24h)\n"
            "> `.novac [@Korisnik]` — Pregled novca\n"
            "> `.banka` — Stanje u banci\n"
            "> `.uplati <iznos>` — Uplati u banku\n"
            "> `.podigni <iznos>` — Podigni iz banke\n"
            "> `.transfer @Korisnik <iznos>` — Pošalji novac\n"
            "> `.market` — Tržište predmeta\n"
            "> `.kupi <predmet>` — Kupi predmet\n"
            "> `.pokloni @Korisnik <predmet>` — Pokloni iz inventara"
        ), inline=False)
        e.set_footer(text=f"Strana 2/3 • {BOT_NAME} {VERSION} • .pomoc 3 za više")
        await ctx.send(embed=e)
        return

    if stranica in ("3", "ribolov", "zabava"):
        e = discord.Embed(title="📖 Pomoc — Strana 3/3", color=_LP)
        e.add_field(name="🏠 Stan & Kuća", value=(
            "> `.kuca` — Kupi kuću (10,000 💰)\n"
            "> `.stan` — Pregled kuće\n"
            "> `.soba` — Lista soba\n"
            "> `.kuhinja` `.spavaca` `.kupatilo` — Kupi sobu\n"
            "> `.vrt` `.bazen` `.garaza` — Kupi sobu\n"
            "> `.namjestaj` — Lista namještaja"
        ), inline=False)
        e.add_field(name="🎁 Brzi pokloni", value=(
            "> `.poklon @Korisnik` — Slučajni poklon\n"
            "> `.cvijece @Korisnik` — Pošalji cvijeće\n"
            "> `.cokolada @Korisnik` — Čokolada\n"
            "> `.ruza @Korisnik` `.ogrlica @Korisnik`\n"
            "> `.sat @Korisnik` `.parfem @Korisnik`\n"
            "> `.auto @Korisnik` `.jahte @Korisnik`"
        ), inline=False)
        e.add_field(name="🎣 Ribolov", value=(
            "> `.pecanje` — Idi na ribolov (30min)\n"
            "> `.ribnjak [@Korisnik]` — Inventar riba\n"
            "> `.prodaj` — Prodaj sve ribe za coine\n"
            "> `.ribar [@Korisnik]` — Ribolov profil\n"
            "> `.top-ribar` — Top 10 ribara"
        ), inline=False)
        e.add_field(name="🎮 Zabava", value=(
            "> `.zagrljaj @Korisnik` — Zagrljaj (+3 XP)\n"
            "> `.poljubac @Korisnik` — Poljubac (+5 XP)\n"
            "> `.ples @Korisnik` — Ples\n"
            "> `.pijte` — Nazdravite!\n"
            "> `.film` — Gledaj film\n"
            "> `.istina` — Pitanje istine\n"
            "> `.izazov` — Izazov\n"
            "> `.ljubavni-test @Korisnik` — Ljubavni test\n"
            "> `.compatibility @Korisnik` — Kompatibilnost"
        ), inline=False)
        e.add_field(name="🏆 Leaderboardi", value=(
            "> `.topljubav` `.topxp` `.topbogati`\n"
            "> `.topparovi` `.topstanovi` `.top-ribar`"
        ), inline=False)
        e.set_footer(text=f"Strana 3/3 • {BOT_NAME} {VERSION}")
        await ctx.send(embed=e)
        return

    # Strana 1 (default)
    e = discord.Embed(title="📖 Pomoc — Strana 1/3", color=_LP)
    e.description = f"> **Prefix:** `{BOT_PREFIX}` | **Verzija:** {VERSION}"
    e.add_field(name="❤️ Ljubavni sistem", value=(
        "> `.veza @Korisnik` — Prijedlog za vezu\n"
        "> `.profil [@Korisnik]` — Ljubavni profil\n"
        "> `.razvod` — Raskid/razvod\n"
        "> `.datum` — Koliko ste zajedno\n"
        "> `.godisnjica` — Vijeme do godišnjice\n"
        "> `.ljubomora` — Nivo ljubomore"
    ), inline=False)
    e.add_field(name="💗 Bodovi ljubavi & XP", value=(
        "> `.spavanje` — +30-80 bodova (8h)\n"
        "> `.srce` — +100-200 bodova (24h)\n"
        "> `.zagrljaj @` — +3 XP (2h)\n"
        "> `.poljubac @` — +5 XP (1h)\n"
        "> `.izlet` — +30-60 bodova (12h)\n"
        "> `.vecera` — +40-80 bodova (8h)\n"
        "> `.putovanje` — +80-150 bodova (24h)"
    ), inline=False)
    e.add_field(name="⚙️ Admin komande", value=(
        "> `/setkanal ljubav #kanal` — Postavi kanal\n"
        "> `/setkanal pecanje #kanal` — Kanal za ribolov\n"
        "> `/ukloni-kanal ljubav` — Ukloni ograničenje\n"
        "> `/welcome-podesi` — Podesi welcome kanale\n"
        "> `/welcome-status` — Pregled welcome podešavanja\n"
        "> `/welcome-test` — Pošalji test poruku\n"
        "> `/welcome-iskljuci` — Isključi welcome sistem\n"
        "> `/info-podesi` — Podesi Info/GWS kanal\n"
        "> `/info-postavi` — Pošalji Info panel\n"
        "> `/info-status` — Pregled Info podešavanja"
    ), inline=False)
    e.set_footer(text=f"Strana 1/3 • {BOT_NAME} {VERSION} • .pomoc 2 | .pomoc 3 za više komandi")
    await ctx.send(embed=e)

# ══════════════════════════════════════════════
#              POKRETANJE — Auto-reconnect
# ══════════════════════════════════════════════
import time

if __name__ == "__main__":
    if not TOKEN:
        print("[ERROR] DISCORD_TOKEN nije postavljen!")
        sys.exit(1)

    while True:
        try:
            print(f"[{BOT_NAME}] Pokretanje bota...")
            bot.run(TOKEN, reconnect=True, log_handler=None)
        except discord.LoginFailure:
            print("[ERROR] Neispravni token! Provjeri DISCORD_TOKEN.")
            sys.exit(1)
        except (discord.GatewayNotFound, discord.ConnectionClosed,
                discord.HTTPException, OSError) as e:
            print(f"[WARN] Veza prekinuta ({type(e).__name__}: {e}). Ponovni pokušaj za 10s...")
            time.sleep(10)
        except KeyboardInterrupt:
            print(f"[{BOT_NAME}] Gašenje bota...")
            break
        except Exception as e:
            print(f"[ERROR] Neočekivana greška: {e}. Ponovni pokušaj za 15s...")
            time.sleep(15)
        finally:
            # Reset bot state za ponovni pokušaj
            if not bot.is_closed():
                pass  # bot.run se već pobrinuo
        print(f"[{BOT_NAME}] Reconnect petlja — nastavlja se...")
