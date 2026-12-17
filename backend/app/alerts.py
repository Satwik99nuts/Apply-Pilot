"""Recognize direct posting links offline. Never open URLs from a message."""

import re
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup


def posting(url):
    if not url or len(url) > 2048 or re.search(r"[\s\\\x00-\x1f]", url):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme != "https":
        return None
    host = parts.netloc.lower()
    path = parts.path.rstrip("/")
    if host in {"www.linkedin.com", "linkedin.com", "in.linkedin.com"}:
        match = re.fullmatch(r"/(?:comm/)?jobs/view/(?:[\w-]+-)?([0-9]{5,20})", path)
        if match:
            return "LinkedIn", f"https://www.linkedin.com/jobs/view/{match[1]}"
    if host in {"indeed.com", "in.indeed.com", "www.indeed.com"} and path in {
        "/viewjob",
        "/rc/clk",
        "/pagead/clk",
    }:
        keys = parse_qs(parts.query).get("jk", [])
        if len(keys) == 1 and re.fullmatch(r"[a-zA-Z0-9]{8,32}", keys[0]):
            return "Indeed", f"https://{host}/viewjob?jk={keys[0]}"
    if host in {"www.naukri.com", "naukri.com"} and re.fullmatch(
        r"/job-listings-[a-zA-Z0-9_-]+-[0-9]{8,20}", path
    ):
        return "Naukri", f"https://www.naukri.com{path}"
    return None


def alert_links(text, rich=False):
    links = {}

    def add(url, label=""):
        item = posting(url)
        if item:
            source, canonical = item
            title = " ".join(label.split())[:200]
            if title.lower().startswith(("https://", "http://")):
                title = ""
            links.setdefault(canonical, dict(source=source, url=canonical, label=title))

    if rich:
        doc = BeautifulSoup(text, "html.parser")
        for tag in doc.find_all("a", href=True):
            add(tag["href"], tag.get_text(" ", strip=True))
            if len(links) >= 25:
                break
        text = doc.get_text(" ", strip=True)
    for match in re.finditer(r"""https://[^\s<>"']+""", text, re.I):
        if len(links) >= 25:
            break
        add(match[0].rstrip(".,);]"))
    return list(links.values())
