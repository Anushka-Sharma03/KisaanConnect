import html
import re
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.request import Request, urlopen
from urllib.error import URLError
from urllib.parse import urlencode, urlparse


# Editorial source list for English and Hindi Google News results.
VERIFIED_PUBLISHERS = {
    "en": {
        "thehindu.com": "The Hindu",
        "business-standard.com": "Business Standard",
        "indianexpress.com": "The Indian Express",
        "hindustantimes.com": "Hindustan Times",
        "pib.gov.in": "Press Information Bureau",
        "imd.gov.in": "India Meteorological Department",
    },
    "hi": {
        "ndtv.in": "NDTV India",
        "bhaskar.com": "Dainik Bhaskar",
        "aajtak.in": "Aaj Tak",
        "jagran.com": "Dainik Jagran",
        "pib.gov.in": "Press Information Bureau",
        "imd.gov.in": "India Meteorological Department",
    },
}


def verified_publisher(entry, language):
    source = next((child for child in entry if local_name(child.tag) == "source"), None)
    if source is None:
        return None
    host = (urlparse(source.attrib.get("url", "")).hostname or "").lower()
    for domain, name in VERIFIED_PUBLISHERS.get(language, {}).items():
        if host == domain or host.endswith("." + domain):
            return name
    return None


# Syllabus: list of dictionaries
NEWS_FEEDS = [
    {
        "source": "Google News",
        "category": "Agriculture",
        "language": "en",
        "official": False,
        "publisher_from_feed": True,
        "url": "https://news.google.com/rss/search?" + urlencode({
            "q": "(India OR Gujarat) (farmers OR farming OR agriculture OR crops) (MSP OR subsidy OR weather OR scheme OR prices OR insurance) when:7d",
            "hl": "en-IN", "gl": "IN", "ceid": "IN:en",
        }),
    },
    {
        "source": "Google News",
        "category": "Gujarat news",
        "language": "gu",
        "official": False,
        "publisher_from_feed": True,
        "url": "https://news.google.com/rss/search?" + urlencode({
            "q": "(ખેડૂત OR ખેતી OR કૃષિ OR પાક OR મંડી) (યોજના OR ભાવ OR હવામાન OR વરસાદ OR સહાય OR સબસિડી) when:7d",
            "hl": "gu", "gl": "IN", "ceid": "IN:gu",
        }),
    },
    {
        "source": "Business Standard",
        "category": "Agriculture",
        "language": "en",
        "official": False,
        "url": "https://www.business-standard.com/rss/industry/agriculture-21704.rss",
        "scoped": True,
    },
    {
        "source": "Google News",
        "category": "Agriculture",
        "language": "hi",
        "official": False,
        "publisher_from_feed": True,
        "url": "https://news.google.com/rss/search?" + urlencode({
            "q": "(किसान OR खेती OR फसल OR मंडी) (योजना OR भाव OR मौसम OR सब्सिडी OR बीमा) when:7d",
            "hl": "hi", "gl": "IN", "ceid": "IN:hi",
        }),
    },
    {
        "source": "The Hindu",
        "category": "Agriculture",
        "language": "en",
        "official": False,
        "url": "https://www.thehindu.com/sci-tech/agriculture/feeder/default.rss",
        "scoped": True,
    },
    {
        "source": "NDTV India",
        "category": "Agriculture",
        "language": "hi",
        "official": False,
        "url": "https://feeds.feedburner.com/ndtvkhabar-india",
    },
    {
        "source": "Dainik Bhaskar",
        "category": "Agriculture",
        "language": "hi",
        "official": False,
        "url": "https://www.bhaskar.com/rss-v1--category-1061.xml",
    },
    {
        "source": "Divya Bhaskar",
        "category": "Gujarat news",
        "language": "gu",
        "official": False,
        "url": "https://www.divyabhaskar.co.in/rss-feed/1037/",
    },
    {
        "source": "PIB Agriculture - English",
        "category": "Government and schemes",
        "language": "en",
        "official": True,
        "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3",
    },
    {
        "source": "PIB Agriculture - Hindi",
        "category": "Government and schemes",
        "language": "hi",
        "official": True,
        "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=2&Regid=3",
    },
    {
        "source": "India Meteorological Department",
        "category": "Weather",
        "language": "all",
        "official": True,
        "url": "https://mausam.imd.gov.in/imd_latest/contents/dist_nowcast_rss.php",
    },
    {
        "source": "TV9 Gujarati",
        "category": "Gujarat news",
        "language": "gu",
        "official": False,
        "url": "https://tv9gujarati.com/gujarat/feed",
    },
]

# Official pages are shown even when a publisher does not provide a usable RSS feed.
# They link to the original publisher; KisaanConnect does not copy or invent stories.
OFFICIAL_SOURCES = [
    {
        "name": "Gujarat Agriculture Department",
        "description": "Government agriculture announcements and services",
        "url": "https://agri.gujarat.gov.in/Index",
    },
    {
        "name": "iKhedut Portal",
        "description": "Gujarat farmer schemes and application information",
        "url": "https://ikhedut.gujarat.gov.in/Public/frm_Public_Contacts.aspx",
    },
    {
        "name": "IMD Gujarat Warnings",
        "description": "Official weather warnings for Gujarat",
        "url": "https://mausam.imd.gov.in/imd_latest/contents/subdivisionwise-warning_mc.php?id=9",
    },
    {
        "name": "IMD Ahmedabad",
        "description": "Weather forecasts and agricultural advisories",
        "url": "https://mausam.imd.gov.in/ahmedabad/",
    },
    {
        "name": "PIB Agriculture",
        "description": "Central government agriculture releases",
        "url": "https://www.pib.gov.in/ViewRss.aspx?lang=1&reg=3",
    },
    {
        "name": "Gujarat Agro Industries Corporation",
        "description": "Agriculture schemes and farmer assistance",
        "url": "https://gaic.gujarat.gov.in/Home/AgricultureFarmersWelfareDepartment",
    },
]

LANGUAGE_NEWS_PORTALS = {
    "en": [
        {
            "name": "The Hindu - Agriculture",
            "description": "Agriculture reporting and analysis",
            "url": "https://www.thehindu.com/sci-tech/agriculture/",
        },
        {
            "name": "Times of India - Agriculture",
            "description": "Agriculture news and updates from India",
            "url": "https://timesofindia.indiatimes.com/business/agriculture",
        },
    ],
    "hi": [
        {
            "name": "NDTV India - Agriculture",
            "description": "Hindi agriculture and farmer news",
            "url": "https://ndtv.in/agriculture",
        },
        {
            "name": "Dainik Bhaskar",
            "description": "Hindi news from Dainik Bhaskar",
            "url": "https://www.bhaskar.com/",
        },
    ],
    "gu": [
        {
            "name": "TV9 Gujarati - Farmers",
            "description": "Gujarati farmer and agriculture coverage",
            "url": "https://tv9gujarati.com/topic/farmers",
        },
        {
            "name": "Divya Bhaskar",
            "description": "Gujarati news from Divya Bhaskar",
            "url": "https://www.divyabhaskar.co.in/",
        },
    ],
}
# A scheme, scholarship or subsidy must have an agriculture connection.
FARM_TOPICS_EN = (
    "agriculture", "agricultural", "agri", "agrarian", "farmer", "farmers",
    "farming", "farm", "farms", "crop", "crops", "mandi", "mandis", "msp",
    "kisan", "pm-kisan", "pmfby", "khedut", "cultivation", "harvest",
    "irrigation", "horticulture", "agronomy", "agro", "livestock",
    "fertilizer", "fertilizers", "fertiliser", "fertilisers", "soil health",
    "farmers producer", "farm loan", "farm loans", "crop insurance",
)
FARM_TOPICS_LOCAL = (
    "कृषि", "किसान", "खेती", "फसल", "मंडी", "फसल बीमा", "सिंचाई",
    "उर्वरक", "बागवानी", "खेत", "कृषक", "किसान क्रेडिट",
    "કૃષિ", "ખેડૂત", "ખેતી", "પાક", "મંડી", "સિંચાઈ", "બિયારણ",
    "ખાતર", "બાગાયત", "પાક વીમા", "કિસાન",
)
WEATHER_TERMS = (
    "weather", "rainfall", "rain", "monsoon", "frost", "heatwave", "hail",
    "मौसम", "बारिश", "मानसून", "ओलावृष्टि", "હવામાન", "વરસાદ", "મોન્સૂન",
)
GUJARAT_TERMS = ("gujarat", "गुजरात", "ગુજરાત", "saurashtra", "સૌરાષ્ટ્ર")
CROP_NAMES = ("wheat", "rice", "cotton", "maize", "onion", "tomato", "groundnut", "cumin")
CROP_CONTEXT = ("price", "prices", "sowing", "yield", "pest", "disease", "production", "harvest")


def contains_english_term(text, terms):
    return any(
        re.search(r"(?<![a-z])" + re.escape(term) + r"(?![a-z])", text)
        for term in terms
    )

# Syllabus: dictionary
_CACHE = {"time": 0, "items": []}
CACHE_SECONDS = 900


def local_name(tag):
    return tag.rsplit("}", 1)[-1].lower()


def clean_text(value):
    value = html.unescape(value or "")
    value = re.sub(r"<[^>]*>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def get_child_text(element, accepted_names):
    for child in element:
        if local_name(child.tag) in accepted_names:
            return "".join(child.itertext()).strip()
    return ""


def get_entry_link(element):
    for child in element:
        if local_name(child.tag) == "link":
            link = child.attrib.get("href") or "".join(child.itertext()).strip()
            if link:
                return link
    return ""


def date_sort_value(date_text):
    if not date_text:
        return 0

    try:
        return parsedate_to_datetime(date_text).timestamp()
    except (TypeError, ValueError, OverflowError):
        return 0


def is_farmer_relevant(title, summary, category):
    text = title.lower()
    english_match = contains_english_term(text, FARM_TOPICS_EN)
    local_match = any(word in text for word in FARM_TOPICS_LOCAL)
    if english_match or local_match:
        return True

    if contains_english_term(text, CROP_NAMES) and contains_english_term(text, CROP_CONTEXT):
        return True

    # Include local weather alerts useful to Gujarat farmers.
    weather = contains_english_term(text, WEATHER_TERMS[:8]) or any(
        word in text for word in WEATHER_TERMS[8:]
    )
    local = any(word in text for word in GUJARAT_TERMS)
    return weather and local


def read_feed(feed):
    request = Request(
        feed["url"],
        headers={"User-Agent": "KisaanConnect/1.0"},
    )

    with urlopen(request, timeout=10) as response:
        feed_data = response.read()

    root = ET.fromstring(feed_data)

    # Syllabus: set, list comprehension, and iteration
    entry_tags = {"item", "entry"}
    entries = [
        element for element in root.iter()
        if local_name(element.tag) in entry_tags
    ]

    news_items = []

    for entry in entries:
        publisher = ""
        if feed.get("publisher_from_feed") and feed["language"] in VERIFIED_PUBLISHERS:
            publisher = verified_publisher(entry, feed["language"])
            if not publisher:
                continue
        elif feed.get("publisher_from_feed"):
            publisher = get_child_text(entry, {"source"})
        title = clean_text(get_child_text(entry, {"title"}))
        summary = clean_text(
            get_child_text(entry, {"description", "summary", "encoded"})
        )
        published = get_child_text(
            entry, {"pubdate", "published", "updated", "date"}
        )
        link = get_entry_link(entry)

        if (
            title
            and link.startswith("https://")
            and is_farmer_relevant(title, summary, feed["category"])
        ):
            news_items.append({
                "title": title,
                "summary": summary[:400],
                "url": link,
                "published": published,
                "source": f"{publisher} · {feed['source']}" if publisher else feed["source"],
                "category": feed["category"],
                "language": feed["language"],
                "official": feed["official"],
                "_sort": date_sort_value(published),
            })

    return news_items


def get_farmer_news(language="en", limit=30, refresh=False):
    current_time = time.time()
    cached = _CACHE.get(language)

    if (
        not refresh
        and cached
        and current_time - cached["time"] < CACHE_SECONDS
    ):
        return cached["items"][:limit]

    all_items = []

    for feed in NEWS_FEEDS:
        if feed["language"] not in {language, "all"}:
            continue

        try:
            all_items.extend(read_feed(feed))
        except (URLError, TimeoutError, OSError, ET.ParseError, ValueError) as error:
            print(f"News feed failed for {feed['source']}: {error}")

    all_items = list(filter(
        lambda item: item["title"] and item["url"],
        all_items,
    ))
    all_items = sorted(
        all_items,
        key=lambda item: item["_sort"],
        reverse=True,
    )

    for item in all_items:
        item.pop("_sort", None)

    _CACHE[language] = {
        "time": current_time,
        "items": all_items,
    }
    return all_items[:limit]
