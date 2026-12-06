"""Conservative regional screening for water reports, independent of headline scoring."""

import hashlib
import json
import re
from datetime import date, datetime
from urllib.parse import parse_qs, urljoin, urlsplit
from zoneinfo import ZoneInfo

import httpx
from bs4 import BeautifulSoup

from kenai_engine.config import Settings
from kenai_engine.models import Regulation
from kenai_engine.sources.usgs import RawSnapshot
from kenai_engine.utils.http import build_http_client
from kenai_engine.utils.time import utc_now

BASE = "https://www.adfg.alaska.gov/sf/EONR/"
KENAI_BOOK = (
    "https://www.adfg.alaska.gov/static/regulations/fishregulations/PDFs/"
    "southcentral/2026sc_sfregs_kenai_river.pdf"
)
BOOK_DIGEST = "169e201e3e2788c6afce38cd3f90462289c7dcc76eda638f3be05ac6e3ab1ebb"
_EO_PDF = "https://www.adfg.alaska.gov/Static-sf/EONR/PDFs/2026/R2/"
KING_CLOSURES = {
    BASE + "index.cfm?ADFG=region.NR&Year=2026&NRID=3979": (
        date(2026, 5, 1),
        date(2026, 6, 19),
        _EO_PDF + "EO%202-KS-1-8-26%20Kenai%20ER%20Kings%20Closed.pdf",
        "c6aedaed7e2a2738d70252494cc03dc82ef177a9aa4e94371f85d174493f65ef",
    ),
    BASE + "index.cfm?ADFG=region.NR&Year=2026&NRID=3978": (
        date(2026, 6, 20),
        date(2026, 8, 15),
        _EO_PDF + "EO%202-KS-1-7-26%20Kenai%20LR%20Kings%20Closed.pdf",
        "6851d8d38c2f2e3196123ea53ac3ed1be629c29d277d1225255bb962450ca598",
    ),
}

# Fingerprints of the reviewed agency text (release header through notice number).
# Do not reuse a disposition after the agency changes that text.
REVIEWED = {
    "3955": (
        "8bdec177d5aab39fe3eb24f026c339fa95e843ebd2f959598b19c1f31c445f2a",
        "2025 statewide angler survey; no water restriction.",
    ),
    "3872": (
        "f6f20e561e33af38e779b7b576e6c4611738b5ca674923110e516c762bc870cb",
        "Facility project on the Kashwitna River, not the Kenai.",
    ),
    "3869": (
        "e85c5f1c30d88d3818f0ba94ee7bc4cde38305455e521527231a1bcb68b447e0",
        "Public comment on a wildlife action plan.",
    ),
    "3834": (
        "254b34a5c5a6b63ba05753aa0f43a0c37fb9d1e7847bc9318cfd6091d5610e5a",
        "Board-adopted marine shellfish regulations, not river finfish.",
    ),
    "3786": (
        "9fa44146344bbf6f776c58f3f3bfb3c9dda7ea224668ed908e451d9ae13ab2f0",
        "Public comment on a stocking plan.",
    ),
    "4117": (
        "5b9172f0bb46c63684bdc65af530edd6cddf333693802172ac3ddecbf3a031dd",
        "2026 statewide angler survey; no water restriction.",
    ),
    "4058": (
        "63e64c7b496c4fa772f0c9abc3adab81cf947203460e672334796999ac81c5d3",
        "EO 2-RS-1-31-26: Kasilof River reaches open to salmon fishing, June 26 through "
        "December 31, 2026. None of the monitored Kenai or Moose River waters.",
    ),
    "4044": (
        "06b2cb967325a15438508513818449e85787401dcb5738999170c45c9886ed96",
        "ADF&G says Proposal 183's new species-evidence rule for retained kings, and length "
        "evidence where size limits apply, was deferred. The Nov. 13 state notice still "
        "described proposed 5 AAC 75.019; no effective date verified as of Dec. 6, 2026. "
        "This is not permission to target, keep, fillet or remove the head of a king. "
        "Check later enactment and local rules. The cited selected-port order is Southeast only.",
    ),
    "4036": (
        "61cfeba69569277e298c69e03adac1fba195553cdef79bb18f155599329ec21e",
        "East Cook Inlet beach razor-clam closure announcement; not river finfish.",
    ),
    "4035": (
        "7954bfd4304e39c2b18d0aa90609c47ad555ee8d041f2fcac53d9061e9a71b77",
        "Angler recognition program; no water restriction.",
    ),
    "4003": (
        "d56589a5ace96c197ec234c94bdd2763d0aaf0f8bf418b7f848ed76f12976e9a",
        "Board-established razor-clam permit for Cook Inlet and North Gulf Coast.",
    ),
    "3989": (
        "7dc42c193a02796f000849a981de1f9017b7440dab3037906690c33d05080a99",
        "King salmon run forecasts; not an order implementing restrictions.",
    ),
}


def _review(notice: Regulation, client) -> Regulation:
    if notice.source_url in KING_CLOSURES:
        start, end, pdf, digest = KING_CLOSURES[notice.source_url]
        try:
            response = client.get(pdf)
            response.raise_for_status()
        except httpx.HTTPError:
            return notice
        if notice.expires_date == end and hashlib.sha256(response.content).hexdigest() == digest:
            return notice.model_copy(
                update={
                    "notice_kind": "emergency_order",
                    "manual_review_required": False,
                    "effective_date": start,
                    "summary": "King salmon targeting and retention closed "
                    "from the Kenai River mouth to Skilak outlet markers during the order.",
                }
            )
        return notice
    nrid = parse_qs(urlsplit(notice.source_url or "").query).get("NRID", [""])[0]
    if nrid not in REVIEWED:
        return notice
    try:
        response = client.get(notice.source_url)
        response.raise_for_status()
    except httpx.HTTPError:
        return notice
    text = " ".join(BeautifulSoup(response.text, "lxml").stripped_strings)
    body = re.search(
        r"(?:(?:Advisory Announcement\s*\(EO#:[^)]+\)\s*)?\(Released:.*?#\d{2}-" + nrid + r"\b)",
        text,
        re.S,
    )
    digest, summary = REVIEWED[nrid]
    if not body or hashlib.sha256(" ".join(body[0].split()).encode()).hexdigest() != digest:
        return notice
    return notice.model_copy(
        update={
            "notice_kind": "emergency_order" if nrid == "4058" else "press_release",
            "summary": summary,
            "manual_review_required": nrid == "4044",
        }
    )


def parse_listing(html: str, day: date) -> list[Regulation]:
    soup = BeautifulSoup(html, "lxml")
    heading = soup.find("h1")
    if not heading or "northern kenai" not in heading.get_text(" ", strip=True).lower():
        raise ValueError("Northern Kenai listing was not recognized")
    table = next(
        (
            t
            for t in soup.select("table")
            if "Summary" in t.get_text() and "Action" in t.get_text() and t.find("tr")
        ),
        None,
    )
    if table is None:
        raise ValueError("Order table missing")
    records = []
    seen = 0
    for row in table.select("tr"):
        cells = row.find_all("td", recursive=False)
        if not cells or [c.get_text(strip=True) for c in cells] == [
            "Date",
            "Area",
            "Summary",
            "Action",
        ]:
            continue
        if len(cells) != 4 or not (a := cells[2].find("a", href=True)):
            raise ValueError("Unrecognized regional listing row")
        seen += 1
        title = a.get_text(" ", strip=True)
        url = urljoin(BASE, a["href"])
        if not title or urlsplit(url).hostname != "www.adfg.alaska.gov":
            raise ValueError("Unrecognized notice link")
        match = re.search(
            r"Expir(?:es|ed)\s+(\d+/\d+/\d{2})\b", cells[0].get_text(" ", strip=True), re.I
        )
        end = datetime.strptime(match[1], "%m/%d/%y").date() if match else None
        if end and end < day:
            continue
        records.append(
            Regulation(
                title=title,
                source_url=url,
                expires_date=end,
                status="unknown",
                manual_review_required=True,
                summary="Regional notice; its regulatory effect on this water is unverified.",
            )
        )
    if not seen:
        raise ValueError("Cannot confirm coverage from an empty regional listing")
    return records


class RegionalOrdersAdapter:
    source_name = "adfg_regional_order_check"

    def __init__(self, settings: Settings):
        self.settings = settings

    def fetch(self) -> RawSnapshot:
        now = utc_now()
        day = now.astimezone(ZoneInfo("America/Anchorage")).date()
        records = {}
        book_verified = False
        with build_http_client(self.settings) as client:
            if day.year == 2026:
                try:
                    book = client.get(KENAI_BOOK)
                    book.raise_for_status()
                    book_verified = hashlib.sha256(book.content).hexdigest() == BOOK_DIGEST
                except httpx.HTTPError:
                    pass  # Still record the independent regional listing check.
            for year in (day.year - 1, day.year):
                response = client.get(f"{BASE}index.cfm?ADFG=area.list&AreaID=5&Year={year}")
                response.raise_for_status()
                for order in parse_listing(response.text, day):
                    records[order.source_url] = _review(order, client).model_dump(mode="json")
        return RawSnapshot(
            source=self.source_name,
            fetched_at=now.isoformat(),
            payload=json.dumps(
                {"regional_notices": list(records.values()), "king_book_verified": book_verified}
            ),
        )
