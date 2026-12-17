"""Built-in service categories for one-click parental and lab blocking."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Category:
    id: str
    label: str
    domains: tuple[str, ...]


_ALL = (
    Category("youtube", "YouTube", (
        "youtube.com", "youtu.be", "ytimg.com", "googlevideo.com", "youtube-nocookie.com",
        "youtubei.googleapis.com", "youtube.googleapis.com",
    )),
    Category("social", "Social media", (
        "facebook.com", "fbcdn.net", "fb.com", "instagram.com", "cdninstagram.com", "threads.net",
        "threads.com", "twitter.com", "x.com", "twimg.com", "t.co", "snapchat.com", "sc-cdn.net",
        "reddit.com", "redd.it", "redditmedia.com", "redditstatic.com", "pinterest.com",
        "pinimg.com", "tumblr.com",
    )),
    Category("tiktok", "TikTok", (
        "tiktok.com", "tiktokv.com", "tiktokcdn.com", "tiktokcdn-us.com", "tiktokw.us",
        "ttwstatic.com", "musical.ly", "byteoversea.com", "ibytedtos.com",
    )),
    Category("messaging", "Messaging", (
        "whatsapp.com", "whatsapp.net", "telegram.org", "t.me", "web.telegram.org", "discord.com",
        "discordapp.com", "discord.gg", "discordapp.net", "messenger.com", "signal.org",
    )),
    Category("gaming", "Games", (
        "roblox.com", "rbxcdn.com", "steampowered.com", "steamcommunity.com", "steamstatic.com",
        "epicgames.com", "fortnite.com", "minecraft.net", "mojang.com", "ea.com", "riotgames.com",
        "leagueoflegends.com", "playvalorant.com", "battle.net", "blizzard.com", "xboxlive.com",
        "playstation.net", "poki.com", "crazygames.com", "miniclip.com", "y8.com",
    )),
    Category("streaming", "Movies and streaming", (
        "netflix.com", "nflxvideo.net", "nflximg.net", "nflxso.net", "primevideo.com",
        "disneyplus.com", "dssott.com", "hulu.com", "max.com", "hbomax.com", "twitch.tv",
        "ttvnw.net", "jtvnw.net", "dailymotion.com", "vimeo.com",
    )),
    Category("adult", "Adult sites", (
        "pornhub.com", "phncdn.com", "xvideos.com", "xvideos-cdn.com", "xnxx.com", "xnxx-cdn.com",
        "xhamster.com", "xhcdn.com", "redtube.com", "youporn.com", "spankbang.com", "eporner.com",
        "chaturbate.com", "stripchat.com", "onlyfans.com", "brazzers.com",
    )),
    Category("ai", "AI assistants (exam)", (
        "chatgpt.com", "openai.com", "oaistatic.com", "oaiusercontent.com", "claude.ai",
        "anthropic.com", "gemini.google.com", "copilot.microsoft.com", "perplexity.ai",
        "deepseek.com", "grok.com", "poe.com", "character.ai", "quillbot.com",
    )),
    Category("bypass", "Filter bypass (secure DNS, VPN)", (
        "dns.google", "dns.google.com", "cloudflare-dns.com", "one.one.one.one", "dns.quad9.net",
        "doh.opendns.com", "dns.adguard-dns.com", "dns.adguard.com", "dns.nextdns.io",
        "doh.cleanbrowsing.org", "dns.mullvad.net", "nordvpn.com", "expressvpn.com",
        "protonvpn.com", "surfshark.com", "windscribe.com", "tunnelbear.com", "torproject.org",
        "hidemyass.com", "croxyproxy.com", "kproxy.com",
    )),
)

CATEGORIES: dict[str, Category] = {c.id: c for c in _ALL}


def category_domains(ids: Iterable[str]) -> set[str]:
    """Return every domain belonging to the given category ids (unknown ids are ignored)."""
    return {d for cid in ids if cid in CATEGORIES for d in CATEGORIES[cid].domains}
