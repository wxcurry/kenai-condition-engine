"""Spatial catalog helpers for prototype predictions."""

from __future__ import annotations

import json
from pathlib import Path

from kenai_engine.models import AccessPoint, SpatialCatalog
from kenai_engine.public_access import FACILITIES

DEFAULT_SPATIAL_CATALOG_PATH = Path("data/config/spatial_catalog.json")


def load_spatial_catalog(path: Path = DEFAULT_SPATIAL_CATALOG_PATH) -> SpatialCatalog:
    """Load and validate the spatial catalog."""

    payload = json.loads(path.read_text(encoding="utf-8"))
    catalog = SpatialCatalog.model_validate(payload)
    if path == DEFAULT_SPATIAL_CATALOG_PATH:
        catalog.access_points.extend(
            AccessPoint(
                id=key,
                name=f.name,
                segment=f.segment,
                lat=f.lat,
                lon=f.lon,
                access_modes=list(f.modes),
                source_relevance=[],
            )
            for key, f in FACILITIES.items()
        )
    return catalog


def resolve_spot(spot_id: str, catalog: SpatialCatalog | None = None) -> AccessPoint:
    """Return an access point by stable ID."""

    active_catalog = catalog or load_spatial_catalog()
    for spot in active_catalog.access_points:
        if spot.id == spot_id:
            return spot
    raise KeyError(f"Unknown spot_id: {spot_id}")


def list_spot_ids(catalog: SpatialCatalog | None = None) -> list[str]:
    """Return stable access point IDs in catalog order."""

    active_catalog = catalog or load_spatial_catalog()
    return [spot.id for spot in active_catalog.access_points]
