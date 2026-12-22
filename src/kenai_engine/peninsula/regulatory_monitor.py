"""Check the reviewed Proposal 183 evidence independently of annual listing expiry."""

from datetime import date
from hashlib import sha256
from typing import Literal

import httpx
from bs4 import BeautifulSoup

from kenai_engine.peninsula_context import ALASKA
from kenai_engine.sources.regional_orders import BOOK_DIGEST, KENAI_BOOK
from kenai_engine.spot_rules import KING_PROPOSAL, KING_UPDATE
from kenai_engine.utils.time import utc_now

MEETING = (
    "https://www.adfg.alaska.gov/index.cfm?adfg=fisheriesboard.meetinginfo"
    "&date=01-19-2027&meeting=webconference"
)
DRAFT = (
    "https://www.adfg.alaska.gov/static/regulations/regprocess/fisheriesboard/"
    "pdfs/2026-2027/2026-regulations.pdf"
)
# A new decision, effective date, attachment or revised summary requires human review.
# Never update these baselines automatically from a successful fetch.
EVIDENCE = {
    KING_UPDATE: "5d889ca55aa094e8a0389a37d55e6e4e357fc3561c0c53ed6626622b765f59ff",
    KING_PROPOSAL: "73b59cbf8bfde6d4ba3e47591bc505869f406b1b425ce870d90964b09055614f",
    MEETING: "4893c602ec187d7a41aa96c9059fbfe96cf2279cba1a2abd679a9dc0e6d424ce",
    DRAFT: "e6bca1fe788a637a097c156cf24a825a5662bf2d7cb936f8b00c986f1b9eb5cf",
    KENAI_BOOK: BOOK_DIGEST,
}


def _fingerprint(url: str, content: bytes) -> str | None:
    if url.endswith(".pdf"):
        return sha256(content).hexdigest() if content.startswith(b"%PDF-") else None
    selector = "#contentMain_lblBody" if url == KING_PROPOSAL else "#maincontentarticle"
    body = BeautifulSoup(content, "lxml").select_one(selector)
    if not body:
        return None
    text = " ".join(body.get_text(" ", strip=True).split())
    links = "|".join(a["href"] for a in body.select("a[href]"))
    return sha256(f"{text}|{links}".encode()).hexdigest()


def check_proposal(client: httpx.Client) -> Literal["pending", "review", "unavailable"]:
    changed = False
    missing = False
    for url, expected in EVIDENCE.items():
        try:
            response = client.get(url, headers={"Accept": "text/html,application/pdf"})
            response.raise_for_status()
            digest = _fingerprint(url, response.content)
        except httpx.HTTPError:
            digest = None
        if not digest:
            missing = True
        elif digest != expected:
            changed = True
    # The scheduled adoption meeting is a review deadline, never an effective date.
    if changed or utc_now().astimezone(ALASKA).date() >= date(2027, 1, 19):
        return "review"
    return "unavailable" if missing else "pending"
