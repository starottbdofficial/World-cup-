import re
from datetime import datetime, timezone
import requests

# Source M3U URLs: (label, url, star_only)
SOURCES = [
    (
        "Source 1 (kodi-test-3 Star)",
        "https://raw.githubusercontent.com/aieditsram-svg/kodi-test-3-/refs/heads/main/channels_all.m3u",
        True,
    ),
    (
        "Source 2 (SM-IPTV new_isp Star)",
        "https://raw.githubusercontent.com/sm-monirulislam/SM-IPTV/refs/heads/main/new_isp.m3u",
        True,
    ),
    (
        "Source 3 (SM-IPTV ottpl_sm All)",
        "https://raw.githubusercontent.com/sm-monirulislam/SM-IPTV/refs/heads/main/ottpl_sm.m3u",
        False,
    ),
]

OUTPUT_M3U = "playlist.m3u"

# Keywords used to match channel names and assign updated categories
CATEGORY_KEYWORDS = {
    "SPORTS": [
        "sport", "sports", "t sports", "star sports", "sony ten", "ten", "cricket", "football",
        "eurosport", "willow", "ptv sports", "sky sports", "fancode", "sports18", "tsports",
        "astro cricket", "bein sports", "bein", "espn", "fox sports"
    ],
    "ISLAMIC": [
        "islam", "islamic", "quran", "makkah", "madinah", "peace tv", "iqra", "madani",
        "sunnah", "deen", "kaba", "prophet", "taqbeer", "takbeer", "ahlulbayt", "qtv"
    ],
    "CARTOON": [
        "cartoon", "nick", "nickelodeon", "pogo", "disney", "hungama", "animax", "kids",
        "sonic", "duronto", "boomerang", "baby", "cocomelon", "discovery kids", "sony yay"
    ],
    "MUSIC": [
        "music", "sangeet", "zoom", "mtv", "vh1", "musiq", "gane", "song", "b4u music",
        "9xm", "9x jalwa", "zing", "mastiii", "dhoom"
    ],
    "MOVIES": [
        "movie", "movies", "cinema", "film", "zee cinema", "star gold", "sony max",
        "colors cineplex", "hbo", "star movies", "wb", "zee bangla cinema", "jalsha movies",
        "and pictures", "&pictures", "goldmines", "amc", "b4u movies", "utv movies"
    ],
    "BANGLADESH": [
        "somoy", "jamuna", "ekattor", "independent", "channel i", "atn bangla",
        "atn news", "ntv", "rtv", "deepto", "bangla vision", "banglavision", "boishakhi",
        "dbc", "news24", "maasranga", "desh tv", "channel 24", "bijoy tv", "nagorik",
        "saatv", "sa tv", "titas", "btv", "mohona", "asian tv", "mytv", "nexus tv",
        "ananda tv", "ekushey", "gtv", "gazi tv", "channel 9", "channel s", "global tv"
    ],
    "INDIAN BANGLA": [
        "star jalsha", "jalsha", "zee bangla", "colors bangla", "sun bangla",
        "enterr10 bangla", "rupshi bangla", "akash aath", "aakash aath", "sangeet bangla",
        "dhoom music bangla", "rongeen tv"
    ],
    "INDIAN": [
        "star plus", "star bharat", "star utsav", "star maa", "star vijay", "star pravah",
        "star suvarna", "colors", "zee tv", "sony tv", "sony sab", "sab tv", "dd",
        "aaj tak", "ndtv", "india today", "zee news", "republic", "news18", "and tv", "&tv",
        "dangal", "shemaroo", "star"
    ],
}


def categorize_channel(channel_name, original_group=""):
    """Determines the appropriate category for a channel based on its name and original group."""
    text_to_check = f"{channel_name} {original_group}".lower()

    # Priority check for explicit word-boundary matches
    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if re.search(r"\b" + re.escape(keyword) + r"\b", text_to_check):
                return category

    # Secondary check without word boundaries
    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if keyword in text_to_check:
                return category

    return "OTHERS"


def fetch_text(url):
    """Fetches raw text content from a URL."""
    try:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; IBSTV-Playlist-Updater/1.0)"}
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        response.encoding = response.encoding or "utf-8"
        return response.text
    except Exception as exc:
        print(f"Error fetching {url}: {exc}")
        return None


def _split_extinf_name(extinf_line):
    """Splits an #EXTINF line into (header_part, channel_name) ignoring commas inside quotes."""
    in_quote = None
    for idx, ch in enumerate(extinf_line):
        if ch in ('"', "'"):
            if in_quote is None:
                in_quote = ch
            elif in_quote == ch:
                in_quote = None
        elif ch == "," and in_quote is None:
            return extinf_line[:idx], extinf_line[idx + 1:].strip()
    return extinf_line, "Unknown Channel"


def _extract_attr(header_part, attr_name):
    """Extracts an attribute value from an #EXTINF header."""
    pattern = rf'{re.escape(attr_name)}\s*=\s*(?:"([^"]*)"|\'([^\']*)\')'
    match = re.search(pattern, header_part, re.IGNORECASE)
    if not match:
        return ""
    return (match.group(1) if match.group(1) is not None else match.group(2)).strip()


def parse_m3u(m3u_text):
    """Parses M3U text into a list of channel dictionaries, preserving VLC/Kodi properties."""
    channels = []
    if not m3u_text:
        return channels

    current_extinf = None
    extra_lines = []

    for raw_line in m3u_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.upper().startswith("#EXTINF:"):
            current_extinf = line
            extra_lines = []
        elif line.startswith("#"):
            if current_extinf is not None and (
                line.upper().startswith("#EXTVLCOPT:")
                or line.upper().startswith("#KODIPROP:")
                or line.upper().startswith("#EXTHTTP:")
            ):
                extra_lines.append(line)
        else:
            if current_extinf is not None:
                header_part, name = _split_extinf_name(current_extinf)
                tvg_id = _extract_attr(header_part, "tvg-id")
                tvg_name = _extract_attr(header_part, "tvg-name")
                logo = _extract_attr(header_part, "tvg-logo")
                group = _extract_attr(header_part, "group-title")

                channels.append({
                    "name": name or tvg_name or "Unknown Channel",
                    "tvg_name": tvg_name,
                    "tvg_id": tvg_id,
                    "logo": logo,
                    "group": group,
                    "extra_lines": extra_lines,
                    "url": line,
                })
                current_extinf = None
                extra_lines = []

    return channels


def is_star_channel(channel):
    """Returns True if the channel name or tvg-name contains 'Star' (case-insensitive)."""
    name = channel.get("name", "")
    tvg_name = channel.get("tvg_name", "")
    return bool(
        re.search(r"\bstar", name, re.IGNORECASE)
        or re.search(r"\bstar", tvg_name, re.IGNORECASE)
    )


def generate_m3u(channels):
    """Generates formatted M3U playlist text from parsed channel dicts."""
    current_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    m3u_header = (
        "#EXTM3U\n"
        f"# Playlist update dates and times: {current_time} UTC\n"
        "# Playlist owner: STAR OTT BD\n"
        "# Playlist Creator: MD shakib Hasan\n"
        "# Website: https://www.ibstvbd.com\n"
        "# What's app: +8801610598422\n"
        "# Telegram: https://t.me/ibstvbdn\n"
        "# Our official partner : IBS TV. STAR SHARE. OPPLEX.\n"
    )

    lines = [m3u_header]
    seen_urls = set()

    for ch in channels:
        url = ch.get("url", "").strip()
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)

        name = ch.get("name", "Unknown Channel")
        logo = ch.get("logo", "")
        tvg_id = ch.get("tvg_id", "")
        original_group = ch.get("group", "")
        group = categorize_channel(name, original_group)

        attrs = []
        if tvg_id:
            attrs.append(f'tvg-id="{tvg_id}"')
        attrs.append(f'tvg-logo="{logo}"')
        attrs.append(f'group-title="{group}"')

        extinf = f'#EXTINF:-1 {" ".join(attrs)}, {name}\n'
        extra = "".join(f"{opt}\n" for opt in ch.get("extra_lines", []))
        lines.append(f"{extinf}{extra}{url}\n\n")

    return "".join(lines)


def main():
    combined_channels = []
    any_success = False

    for label, url, star_only in SOURCES:
        print(f"Fetching {label}...")
        m3u_text = fetch_text(url)
        if not m3u_text:
            print(f"Warning: Could not fetch {label}.")
            continue

        any_success = True
        parsed = parse_m3u(m3u_text)
        if star_only:
            filtered = [ch for ch in parsed if is_star_channel(ch)]
            print(f"Found {len(filtered)} Star channels out of {len(parsed)} total in {label}.")
            combined_channels.extend(filtered)
        else:
            print(f"Found {len(parsed)} channels in {label}.")
            combined_channels.extend(parsed)

    if any_success and combined_channels:
        print("Categorizing channels and generating M3U playlist...")
        m3u_text = generate_m3u(combined_channels)
        with open(OUTPUT_M3U, "w", encoding="utf-8") as f:
            f.write(m3u_text)
        print(f"Successfully updated {OUTPUT_M3U}!")
    else:
        print("Failed to update playlist: no channels retrieved.")


if __name__ == "__main__":
    main()
