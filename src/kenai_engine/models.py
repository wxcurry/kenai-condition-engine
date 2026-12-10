"""Pydantic models for normalized inputs and app-facing reports."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

SCHEMA_VERSION = "1.0.0"
ENGINE_NAME = "kenai-condition-engine"
ENGINE_VERSION = "0.1.0"
REPORT_GENERATED_AT_FORMAT = "%m-%d-%Y"

ConditionStatus = Literal["poor", "fair", "good", "excellent", "restricted", "closed", "unknown"]
RegulationStatus = Literal["open", "restricted", "closed", "unknown"]
SourceStatus = Literal["ok", "degraded", "failed"]
WarningSeverity = Literal["info", "watch", "warning", "critical"]
ReportStatus = Literal["ok", "degraded", "failed"]
ConfidenceBand = Literal["low", "medium", "high"]
SourceFreshnessStatus = Literal["current", "stale", "missing"]
BarometricTrend = Literal["rising", "steady", "falling"]
FloodAlertSeverity = Literal["info", "watch", "warning"]
FishCountTrend = Literal["rising", "steady", "falling", "unknown"]
TideStage = Literal["incoming", "high", "outgoing", "low", "unknown"]
FreshnessStatus = Literal["fresh", "stale", "missing"]
PredictionConfidence = Literal["high", "medium", "low"]
PredictionScoreBand = Literal[
    "poor", "fair", "good", "very_good", "unknown", "closed", "restricted"
]


class StageChange(BaseModel):
    hours: int
    inches: float | None = None
    start: datetime | None = None
    end: datetime | None = None


class GaugeContext(BaseModel):
    station_id: str
    relationship: str
    stage_changes: list[StageChange]


class RunComparison(BaseModel):
    run: str
    station_id: str
    run_id: str
    observed_on: date | None = None
    daily_count: int | None = None
    comparison_years: list[int] = Field(default_factory=list)
    historical_median: float | None = None


class AccessPin(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    purpose: Literal["facility_navigation"] = "facility_navigation"


class SpotWeatherNotice(BaseModel):
    title: str
    area: str | None = None
    effective: str | None = None
    expires: str | None = None
    status: Literal["active", "needs_review"]
    reason: str = ""


class SpotWeatherCheck(BaseModel):
    checked_at: datetime
    point: str
    verified: bool
    reason: str = ""
    notices: list[SpotWeatherNotice] = Field(default_factory=list)


class LocationCondition(BaseModel):
    nws_check: SpotWeatherCheck | None = None
    """Condition summary for a named Kenai River location."""

    id: str = "kenai_river"
    name: str
    segment: str = "all"
    lat: float | None = None
    lon: float | None = None
    fishing_context: str = ""
    access_pin: AccessPin | None = None
    condition_score: int = Field(default=0, ge=0, le=100)
    status: ConditionStatus = "unknown"
    score: int = Field(ge=0, le=100)
    confidence: float = Field(default=0.35, ge=0, le=1)
    water: dict[str, object | None] = Field(default_factory=dict)
    gauge_context: GaugeContext | None = None
    weather: dict[str, object | None] = Field(default_factory=dict)
    alerts: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    bank_fishing_score: int | None = Field(default=None, ge=0, le=100)
    boat_fishing_score: int | None = Field(default=None, ge=0, le=100)
    sockeye_score: int | None = Field(default=None, ge=0, le=100)
    chinook_score: int | None = Field(default=None, ge=0, le=100)
    coho_score: int | None = Field(default=None, ge=0, le=100)
    rainbow_trout_score: int | None = Field(default=None, ge=0, le=100)
    dolly_varden_score: int | None = Field(default=None, ge=0, le=100)
    score_delta_reason: str = ""
    contributing_factors: list[str] = Field(default_factory=list)
    limiting_factors: list[str] = Field(default_factory=list)
    confidence_explanation: str = ""
    legal_explanation: str = ""
    recommended_user_action: str = ""
    component_scores: dict[str, int] = Field(default_factory=dict)
    source_provenance: list[dict[str, object | None]] = Field(default_factory=list)


class SpeciesScore(BaseModel):
    """Species-specific score when supported by current data."""

    species: str
    score: int | None = Field(default=None, ge=0, le=100)
    status: ConditionStatus
    confidence: float = Field(default=0.0, ge=0, le=1)
    explanation: str
    source: str | None = None


class SourceWarning(BaseModel):
    """User-visible warning derived from source health or manual-review requirements."""

    source: str
    severity: WarningSeverity
    user_title: str
    user_message: str
    affects_score: bool = False
    affects_legal_status: bool = False


class Regulation(BaseModel):
    """Current regulatory state as understood by the engine."""

    title: str
    notice_kind: Literal["emergency_order", "press_release"] | None = None
    status: RegulationStatus
    effective_date: date | None = None
    expires_date: date | None = None
    source_url: str | None = None
    summary: str
    manual_review_required: bool = False
    reviewed_water_ids: list[str] = Field(default_factory=list)
    content_type: Literal["html", "pdf", "unknown"] = "html"


class BaselineRegulation(BaseModel):
    """Manual-review baseline regulation context separate from emergency orders."""

    id: str
    species: str
    segments: list[str] = Field(default_factory=list)
    season_start: str | None = None
    season_end: str | None = None
    gear_notes: str = ""
    bag_possession_summary: str = ""
    source_url: str
    notes: str = ""
    last_reviewed: date
    review_status: Literal["manual-review", "verified"] = "manual-review"


class FishCount(BaseModel):
    """Fish count observation for a species and location."""

    species: str
    location: str
    count: int = Field(ge=0)
    daily_count: int | None = Field(default=None, ge=0)
    cumulative_count: int | None = Field(default=None, ge=0)
    count_location_id: str | None = None
    species_id: str | None = None
    method: str | None = None
    year: int | None = None
    parser_degraded: bool = False
    manual_review_required: bool = False
    observation_date: date
    source_url: str | None = None


class UsgsObservation(BaseModel):
    """Normalized USGS instantaneous-value observation."""

    site_id: str
    monitoring_location_id: str = ""
    site_name: str
    parameter_code: str
    parameter_name: str
    value: float
    unit: str
    observed_at: datetime
    qualifiers: list[str] = Field(default_factory=list)


class Alert(BaseModel):
    """Weather, river, or operational alert."""

    title: str
    severity: Literal["info", "watch", "warning"]
    summary: str
    source: str
    advisory_explanation: str = ""
    fishing_impact: str = ""
    area: str | None = None
    effective: str | None = None
    expires: str | None = None
    notice_url: str | None = None
    weather_hazard: bool = False


class PriorityNotice(BaseModel):
    label: str
    title: str
    details: str
    area: str | None = None
    species: str | None = None
    starts: str | None = None
    ends: str | None = None
    official_url: str


class WeatherObservation(BaseModel):
    """Normalized weather signal for scoring."""

    location: str
    observed_at: datetime
    recent_rain_inches_24h: float | None = Field(default=None, ge=0)
    wind_mph: float | None = Field(default=None, ge=0)
    temperature_f: float | None = None
    wind_direction: str | None = None
    short_forecast: str | None = None
    precipitation_probability: int | None = Field(default=None, ge=0, le=100)
    detailed_forecast: str | None = None
    source: str


class TidePrediction(BaseModel):
    """NOAA tide prediction."""

    station_id: str = "9455742"
    predicted_at: datetime
    height_ft: float
    tide_type: Literal["H", "L"]
    source_url: str | None = None


class UsgsFlowStatistic(BaseModel):
    """USGS day-of-year flow percentiles."""

    site_id: str
    month: int = Field(ge=1, le=12)
    day: int = Field(ge=1, le=31)
    parameter_code: str = "00060"
    unit: str = ""
    p25: float | None = None
    p50: float | None = None
    p75: float | None = None
    p90: float | None = None
    p95: float | None = None


class SourceHealth(BaseModel):
    """Health and freshness indicator for a source adapter."""

    source: str
    status: SourceStatus
    severity: WarningSeverity = "info"
    user_title: str = ""
    user_message: str = ""
    last_checked_at: datetime
    last_success_at: datetime | None = None
    freshness_minutes: int | None = None
    freshness_status: SourceFreshnessStatus = "missing"
    last_error: str | None = None
    affects_score: bool = False
    affects_legal_status: bool = False
    message: str


class SourceProvenance(BaseModel):
    """Source metadata attached to prototype prediction outputs."""

    source_id: str
    agency: str
    dataset: str
    retrieved_at: datetime | None = None
    observed_at: datetime | None = None
    expires_at: datetime | None = None
    freshness: FreshnessStatus
    confidence: float = Field(ge=0, le=1)
    url: str | None = None
    notes: str = ""


class FeatureContribution(BaseModel):
    """Explainable feature contribution for prototype predictions."""

    feature: str
    value: float = Field(ge=0, le=1)
    weight: float = Field(ge=0, le=1)
    direction: Literal["positive", "negative", "neutral"]
    contribution: float
    explanation: str
    source_ids: list[str] = Field(default_factory=list)


class SourceRelevance(BaseModel):
    """Spatial relationship between an access point and a source."""

    source: str
    source_id: str
    role: Literal["primary", "secondary", "upstream", "downstream", "regional", "marine"]
    applies_to: list[str] = Field(default_factory=list)
    confidence_weight: float = Field(ge=0, le=1)
    distance_miles: float | None = Field(default=None, ge=0)
    river_mile_delta: float | None = None
    notes: str = ""


class AccessPoint(BaseModel):
    """Prototype spatial catalog access point."""

    id: str
    name: str
    segment: str
    lat: float
    lon: float
    river_mile: float | None = None
    access_modes: list[str] = Field(default_factory=list)
    target_species: list[str] = Field(default_factory=list)
    tide_relevance: Literal["none", "low", "medium", "high"] = "none"
    legal_area_ids: list[str] = Field(default_factory=list)
    source_relevance: list[SourceRelevance]


class SpatialCatalog(BaseModel):
    """Versioned spatial catalog used by prototype predictions."""

    schema_version: Literal["1.0.0"]
    access_points: list[AccessPoint] = Field(min_length=1)


class PredictionSourceState(BaseModel):
    """Summarized source-health state for prototype predictions."""

    freshness: FreshnessStatus
    confidence: PredictionConfidence
    cautions: list[str] = Field(default_factory=list)
    stale_sources: list[str] = Field(default_factory=list)
    missing_sources: list[str] = Field(default_factory=list)


class SpotWindowPrediction(BaseModel):
    """Prototype v2-style spot/time-window prediction."""

    schema_version: Literal["prediction-prototype-0.1"] = "prediction-prototype-0.1"
    generated_at: datetime
    spot_id: str
    spot_name: str
    target_species: str
    window_start: datetime
    window_end: datetime
    score_band: PredictionScoreBand
    condition_score: int | None = Field(default=None, ge=0, le=100)
    confidence: PredictionConfidence
    freshness: FreshnessStatus
    legal_status: RegulationStatus
    safety_status: Literal["normal", "caution", "hazard"] = "caution"
    feature_contributions: list[FeatureContribution] = Field(default_factory=list)
    legal_cautions: list[str] = Field(default_factory=list)
    safety_cautions: list[str] = Field(default_factory=list)
    provenance: list[SourceProvenance] = Field(default_factory=list)


class ScoreInput(BaseModel):
    """Normalized inputs used by the deterministic scoring module."""

    base_score: int = Field(default=72, ge=0, le=100)
    gauge_readings: dict[str, UsgsObservation] = Field(default_factory=dict)
    active_closure: bool = False
    active_restriction: bool = False
    legal_uncertainty: bool = False
    confidence: float = Field(default=0.35, ge=0, le=1)
    location: str | None = None
    species: str | None = None
    water_temperature_f: float | None = None
    flow_percentile: float | None = Field(default=None, ge=0, le=100)
    gage_height_trend_ft_24h: float | None = None
    recent_rain_inches_24h: float | None = Field(default=None, ge=0)
    wind_mph: float | None = Field(default=None, ge=0)
    air_temperature_f: float | None = None
    precipitation_probability: int | None = Field(default=None, ge=0, le=100)
    barometric_pressure_inhg: float | None = None
    barometric_trend: BarometricTrend | None = None
    tide_stage: TideStage | None = None
    fish_count_3day_avg: int | None = Field(default=None, ge=0)
    fish_count_trend: FishCountTrend = "unknown"
    fish_count_3day_avg_by_species: dict[str, int] = Field(default_factory=dict)
    fish_count_trend_by_species: dict[str, FishCountTrend] = Field(default_factory=dict)
    fish_count_location_adjustments: dict[str, int] = Field(default_factory=dict)
    flood_alert_active: bool = False
    flood_alert_severity: FloodAlertSeverity = "info"
    source_freshness_hours: dict[str, float] = Field(default_factory=dict)
    missing_sources: list[str] = Field(default_factory=list)


class ScoreReceipt(BaseModel):
    version: Literal[1] = 1
    inputs: ScoreInput
    environmental_points: dict[str, int] = Field(default_factory=dict)
    environmental_score: int | None = None
    location_points: dict[str, int] = Field(default_factory=dict)
    species_points: dict[str, int] = Field(default_factory=dict)
    location_score: int | None = None
    species_score: int | None = None
    weighted_total: float | None = None
    rounded_total: int | None = None
    override: Literal["closure", "restriction", "manual_review"] | None = None
    final_score: int


class ScoreResult(BaseModel):
    """Computed score and status."""

    overall_score: int = Field(ge=0, le=100)
    score_receipt: ScoreReceipt | None = None
    overall_status: ConditionStatus
    confidence: float = Field(ge=0, le=1)
    reasons: list[str] = Field(default_factory=list)
    legal_status: RegulationStatus = "open"
    source_freshness_status: Literal["fresh", "stale", "missing"] = "missing"
    location_scores: dict[str, int] = Field(default_factory=dict)
    species_scores: dict[str, int] = Field(default_factory=dict)
    score_delta_reason: str = ""
    contributing_factors: list[str] = Field(default_factory=list)
    limiting_factors: list[str] = Field(default_factory=list)
    confidence_explanation: str = ""
    legal_explanation: str = ""
    recommended_user_action: str = ""


class RegionalOrderCheck(BaseModel):
    king_book_verified: bool = False
    attempted_at: datetime
    checked_at: datetime | None = None
    notices: list[Regulation] = Field(default_factory=list)


class WaterRules(BaseModel):
    king_target: Literal["no", "not_verified"] = "not_verified"
    king_keep: Literal["no", "not_verified"] = "not_verified"
    king_decision_note: str = "No current water-specific decision verified."
    king_decision_sources: list[str] = Field(default_factory=list)
    king_salmon_guidance: str | None = None
    king_salmon_sources: list[str] = Field(default_factory=list)
    orders_last_checked_at: datetime | None = None
    orders_last_attempt_at: datetime | None = None
    orders_check_status: Literal["current", "stale", "failed", "not_checked"] = "not_checked"
    unmatched_notice_count: int = 0
    order_review_note: str | None = None
    order_review_sources: list[str] = Field(default_factory=list)
    verification: Literal["not_verified"] = "not_verified"
    water_id: str
    water: str
    baseline_excerpt: str | None
    rulebook_url: str
    matched_orders: list[Regulation] = Field(default_factory=list)


class SpotRules(BaseModel):
    access_pin: AccessPin | None = None
    location_id: str
    name: str
    waters: list[WaterRules]


class SpotRulesReport(BaseModel):
    reviewed_regional_notices: list[Regulation] = Field(default_factory=list)
    alaska_date: date
    verification: Literal["not_verified"] = "not_verified"
    orders_check: str
    orders_url: str
    unresolved_orders: list[Regulation]
    spots: list[SpotRules]


class MoonPhase(BaseModel):
    phase: str | None = None
    alaska_date: date
    primary_phase_at: datetime | None = None
    source_url: str = "https://aa.usno.navy.mil/data/MoonPhases"
    affects_score: Literal[False] = False


class PierTides(BaseModel):
    station_id: Literal["9455742"] = "9455742"
    station_name: str = "Kenai City Pier"
    next_high: TidePrediction | None = None
    next_low: TidePrediction | None = None
    datum: Literal["MLLW"] = "MLLW"
    official_url: str = "https://tidesandcurrents.noaa.gov/noaatidepredictions.html?id=9455742"
    affects_score: Literal[False] = False


class Coverage(BaseModel):
    id: str
    water: str
    reach: str
    species: str
    run: str | None = None
    gauge_id: str | None = None
    count_station_id: str
    count_run_id: str
    count_source_url: str
    orders_url: str = "https://www.adfg.alaska.gov/sf/EONR/"
    status: Literal["monitored", "context_only"]


class Passage(BaseModel):
    run: str = "Kenai River late-run sockeye"
    station_id: Literal["40"] = "40"
    run_id: Literal["420"] = "420"
    observed_on: date | None = None
    trend: Literal["rising", "steady", "fading", "unavailable"] = "unavailable"
    historical_midpoint_start: date | None = None
    historical_midpoint_end: date | None = None
    historical_years: list[int] = Field(default_factory=list)
    affects_score: Literal[False] = False


class KasilofContext(BaseModel):
    gauge_id: Literal["15242000"] = "15242000"
    count_station_id: Literal["41"] = "41"
    run_id: Literal["420"] = "420"
    gage_height_ft: float | None = None
    stage_observed_at: datetime | None = None
    sockeye_daily_count: int | None = None
    sockeye_observed_on: date | None = None
    affects_score: Literal[False] = False


class Report(BaseModel):
    """App-facing latest report."""

    model_config = ConfigDict(use_enum_values=True)

    schema_version: Literal["1.0.0"]
    engine_version: str = ENGINE_VERSION
    generated_by: str = ENGINE_NAME
    report_date: date
    generated_at: datetime
    expires_at: datetime
    report_status: ReportStatus
    river: str
    priority_notices: list[PriorityNotice] = Field(default_factory=list)
    spot_rules: SpotRulesReport | None = None
    overall_score: int = Field(ge=0, le=100)
    score_receipt: ScoreReceipt | None = None
    overall_status: ConditionStatus
    confidence: float = Field(ge=0, le=1)
    confidence_band: ConfidenceBand
    summary: str
    locations: list[LocationCondition]
    species_scores: list[SpeciesScore] = Field(default_factory=list)
    baseline_regulations: list[BaselineRegulation] = Field(default_factory=list)
    emergency_orders: list[Regulation] = Field(default_factory=list)
    regulations: list[Regulation]
    fish_counts: list[FishCount]
    run_comparisons: list[RunComparison] = Field(default_factory=list)
    moon_phase: MoonPhase | None = None
    lower_kenai_tides: PierTides | None = None
    fishery_coverage: list[Coverage] = Field(default_factory=list)
    run_passage: Passage | None = None
    kasilof_context: KasilofContext | None = None
    alerts: list[Alert]
    warnings: list[SourceWarning] = Field(default_factory=list)
    source_health: list[SourceHealth]

    @field_validator("generated_at", mode="before")
    @classmethod
    def parse_generated_at_date_only(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        try:
            return datetime.strptime(value, REPORT_GENERATED_AT_FORMAT).replace(tzinfo=UTC)
        except ValueError:
            return value

    @field_serializer("generated_at", when_used="json")
    def serialize_generated_at_date_only(self, value: datetime) -> str:
        return value.strftime(REPORT_GENERATED_AT_FORMAT)
