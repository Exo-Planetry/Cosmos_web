from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, Boolean, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
import uuid
from app.db.database import Base

def now(): return datetime.now(timezone.utc)

class User(Base):
    __tablename__='users'
    id: Mapped[str]=mapped_column(String(64), primary_key=True)
    email: Mapped[str]=mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str]=mapped_column(String(512))
    display_name: Mapped[str]=mapped_column(String(120), default='Researcher')
    role: Mapped[str]=mapped_column(String(30), default='researcher')
    is_verified: Mapped[bool]=mapped_column(Boolean, default=False)
    verification_token: Mapped[Optional[str]]=mapped_column(String(128), nullable=True)
    reset_token: Mapped[Optional[str]]=mapped_column(String(128), nullable=True)
    totp_secret: Mapped[Optional[str]]=mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class Planet(Base):
    __tablename__='planets'
    __table_args__ = (
        Index('ix_planets_host_star', 'host_star'),
        Index('ix_planets_eqt_flux', 'equilibrium_temp_k', 'stellar_flux'),
        Index('ix_planets_radius_period', 'radius_earth', 'orbital_period_days'),
    )
    id: Mapped[int]=mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str]=mapped_column(String(180), unique=True, index=True)
    host_star: Mapped[Optional[str]]=mapped_column(String(180), nullable=True)
    radius_earth: Mapped[Optional[float]]=mapped_column(Float)
    mass_earth: Mapped[Optional[float]]=mapped_column(Float)
    orbital_period_days: Mapped[Optional[float]]=mapped_column(Float)
    equilibrium_temp_k: Mapped[Optional[float]]=mapped_column(Float)
    stellar_flux: Mapped[Optional[float]]=mapped_column(Float)
    source: Mapped[str]=mapped_column(String(120), default='NASA')
    payload_json: Mapped[str]=mapped_column(Text, default='{}')
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class Observation(Base):
    __tablename__='observations'
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    planet_id: Mapped[Optional[int]]=mapped_column(ForeignKey('planets.id', ondelete='SET NULL'), nullable=True, index=True)
    target_name: Mapped[str]=mapped_column(String(180), index=True)
    source: Mapped[str]=mapped_column(String(120))
    observation_type: Mapped[str]=mapped_column(String(80))
    status: Mapped[str]=mapped_column(String(80), default='Observed')
    metadata_json: Mapped[str]=mapped_column(Text, default='{}')
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class AnalysisRun(Base):
    __tablename__='analysis_runs'
    __table_args__ = (Index('ix_analysis_runs_user_created', 'user_id', 'created_at'),)
    id: Mapped[str]=mapped_column(String(64), primary_key=True)
    user_id: Mapped[Optional[str]]=mapped_column(ForeignKey('users.id', ondelete='SET NULL'), nullable=True, index=True)
    target_name: Mapped[str]=mapped_column(String(180), index=True)
    score: Mapped[float]=mapped_column(Float, default=0)
    label: Mapped[str]=mapped_column(String(180), default='Assessment')
    result_json: Mapped[str]=mapped_column(Text, default='{}')
    public_token: Mapped[str]=mapped_column(String(64), unique=True, index=True, default=lambda: uuid.uuid4().hex)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now, index=True)

class ModelRun(Base):
    __tablename__='model_runs'
    id: Mapped[str]=mapped_column(String(64), primary_key=True)
    analysis_id: Mapped[str]=mapped_column(ForeignKey('analysis_runs.id', ondelete='CASCADE'), index=True)
    model_name: Mapped[str]=mapped_column(String(120))
    model_version: Mapped[str]=mapped_column(String(80))
    metrics_json: Mapped[str]=mapped_column(Text, default='{}')
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class SavedTarget(Base):
    __tablename__='saved_targets'
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    planet_id: Mapped[Optional[int]]=mapped_column(ForeignKey('planets.id', ondelete='SET NULL'), nullable=True)
    target_name: Mapped[str]=mapped_column(String(180), index=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)
    __table_args__=(UniqueConstraint('user_id','target_name',name='uq_saved_target'),)

class ActivityLog(Base):
    __tablename__='activity_logs'
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    action: Mapped[str]=mapped_column(String(120))
    detail: Mapped[str]=mapped_column(Text, default='')
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class Alert(Base):
    __tablename__='alerts'
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    target_name: Mapped[str]=mapped_column(String(180), index=True)
    alert_type: Mapped[str]=mapped_column(String(80), default='update')
    enabled: Mapped[bool]=mapped_column(Boolean, default=True)
    last_seen_json: Mapped[str]=mapped_column(Text, default='{}')
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class Comment(Base):
    __tablename__='comments'
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    target_name: Mapped[str]=mapped_column(String(180), index=True)
    body: Mapped[str]=mapped_column(Text)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class Workspace(Base):
    __tablename__='workspaces'
    id: Mapped[str]=mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str]=mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    name: Mapped[str]=mapped_column(String(160))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)

class ActiveLearningItem(Base):
    __tablename__='active_learning_queue'
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    target_name: Mapped[str]=mapped_column(String(180), index=True)
    uncertainty: Mapped[float]=mapped_column(Float, default=0)
    priority: Mapped[float]=mapped_column(Float, default=0)
    status: Mapped[str]=mapped_column(String(40), default='queued')
    payload_json: Mapped[str]=mapped_column(Text, default='{}')
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)


class ExternalCache(Base):
    __tablename__='external_cache'
    cache_key: Mapped[str]=mapped_column(String(255), primary_key=True)
    source: Mapped[str]=mapped_column(String(80), index=True)
    payload_json: Mapped[str]=mapped_column(Text, default='{}')
    fetched_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), index=True)


class TessCandidate(Base):
    __tablename__='tess_candidates'
    __table_args__ = (Index('ix_tess_disp_esi', 'disposition', 'esi_score'),)
    id: Mapped[int]=mapped_column(Integer, primary_key=True, autoincrement=True)
    toi: Mapped[str]=mapped_column(String(64), unique=True, index=True)
    tid: Mapped[Optional[str]]=mapped_column(String(64), nullable=True, index=True)
    pl_name: Mapped[Optional[str]]=mapped_column(String(180), nullable=True)
    disposition: Mapped[Optional[str]]=mapped_column(String(32), nullable=True, index=True)
    orbital_period_days: Mapped[Optional[float]]=mapped_column(Float, nullable=True)
    radius_earth: Mapped[Optional[float]]=mapped_column(Float, nullable=True)
    equilibrium_temp_k: Mapped[Optional[float]]=mapped_column(Float, nullable=True)
    stellar_flux: Mapped[Optional[float]]=mapped_column(Float, nullable=True)
    transit_depth_ppm: Mapped[Optional[float]]=mapped_column(Float, nullable=True)
    stellar_teff_k: Mapped[Optional[float]]=mapped_column(Float, nullable=True)
    esi_score: Mapped[Optional[float]]=mapped_column(Float, nullable=True, index=True)
    hz_class: Mapped[Optional[str]]=mapped_column(String(64), nullable=True)
    payload_json: Mapped[str]=mapped_column(Text, default='{}')
    fetched_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now)


class DataSource(Base):
    __tablename__ = 'data_sources'
    source_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    provider: Mapped[str] = mapped_column(String(180))
    module: Mapped[str] = mapped_column(String(60), index=True)
    source_type: Mapped[str] = mapped_column(String(40))
    endpoint: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    local_snapshot: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    refresh_hours: Mapped[int] = mapped_column(Integer, default=24)
    storage_strategy: Mapped[str] = mapped_column(String(80), default='database')
    license: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    attribution: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_status: Mapped[str] = mapped_column(String(40), default='unknown')
    last_checksum: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    dataset_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_refreshed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default='{}')


class IngestionRun(Base):
    __tablename__ = 'ingestion_runs'
    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    pipeline_name: Mapped[str] = mapped_column(String(120), index=True)
    source_id: Mapped[Optional[str]] = mapped_column(String(80), index=True, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(40), index=True)
    records_extracted: Mapped[int] = mapped_column(Integer, default=0)
    records_validated: Mapped[int] = mapped_column(Integer, default=0)
    records_rejected: Mapped[int] = mapped_column(Integer, default=0)
    records_inserted: Mapped[int] = mapped_column(Integer, default=0)
    records_updated: Mapped[int] = mapped_column(Integer, default=0)
    records_unchanged: Mapped[int] = mapped_column(Integer, default=0)
    bytes_downloaded: Mapped[int] = mapped_column(Integer, default=0)
    cache_hits: Mapped[int] = mapped_column(Integer, default=0)
    cache_misses: Mapped[int] = mapped_column(Integer, default=0)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    dataset_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class DataQualityResult(Base):
    __tablename__ = 'data_quality_results'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[Optional[str]] = mapped_column(ForeignKey('ingestion_runs.run_id', ondelete='SET NULL'), nullable=True, index=True)
    dataset_name: Mapped[str] = mapped_column(String(120), index=True)
    passed: Mapped[bool] = mapped_column(Boolean, default=True)
    rows_total: Mapped[int] = mapped_column(Integer, default=0)
    rows_valid: Mapped[int] = mapped_column(Integer, default=0)
    rows_quarantined: Mapped[int] = mapped_column(Integer, default=0)
    rows_flagged: Mapped[int] = mapped_column(Integer, default=0)
    details_json: Mapped[str] = mapped_column(Text, default='{}')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Star(Base):
    __tablename__ = 'stars'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hostname: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    sy_name: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    sy_snum: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sy_pnum: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    spectral_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    st_teff_k: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    st_rad_solar: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    st_mass_solar: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    st_met_dex: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    st_logg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    st_lum_solar: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sy_dist_pc: Mapped[Optional[float]] = mapped_column(Float, nullable=True, index=True)
    ra_deg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    dec_deg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(120), default='NASA stellarhosts')
    payload_json: Mapped[str] = mapped_column(Text, default='{}')
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ObjectAlias(Base):
    __tablename__ = 'object_aliases'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    canonical_name: Mapped[str] = mapped_column(String(180), index=True)
    canonical_key: Mapped[str] = mapped_column(String(180), index=True)
    entity_type: Mapped[str] = mapped_column(String(32), index=True)  # planet | star | candidate
    id_system: Mapped[str] = mapped_column(String(40), index=True)
    external_id: Mapped[str] = mapped_column(String(180), index=True)
    source: Mapped[str] = mapped_column(String(80))
    __table_args__ = (
        UniqueConstraint('entity_type', 'id_system', 'external_id', name='uq_object_alias'),
        Index('ix_object_aliases_canon_sys', 'canonical_name', 'id_system'),
    )


class AtmosphericSpectrum(Base):
    __tablename__ = 'atmospheric_spectra'
    __table_args__ = (Index('ix_spectra_planet_type', 'planet_name', 'spec_type'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    spectrum_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    planet_name: Mapped[str] = mapped_column(String(180), index=True)
    spec_type: Mapped[str] = mapped_column(String(64), index=True)  # Transmission | Eclipse | Direct Imaging
    authors: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    num_datapoints: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    instrument: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    facility: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    min_wavelength_um: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_wavelength_um: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    min_tranmid_bjd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_tranmid_bjd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(120), default='NASA Atmospheric Spectroscopy')
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class MolecularEvidence(Base):
    __tablename__ = 'molecular_evidence'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    planet_name: Mapped[str] = mapped_column(String(180), index=True)
    molecule: Mapped[str] = mapped_column(String(32), index=True)
    evidence_status: Mapped[str] = mapped_column(String(64), default='unknown', index=True)
    abundance: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    abundance_unit: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    uncertainty: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    instrument: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    publication_doi: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    interpretation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    abiotic_alternatives: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint('planet_name', 'molecule', 'instrument', name='uq_molecular_evidence'),)


class SolarSystemBody(Base):
    __tablename__ = 'solar_system_bodies'
    body_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    body_type: Mapped[str] = mapped_column(String(32), index=True)  # star | planet | dwarf_planet | moon
    parent_body_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    jpl_horizons_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    mass_earth: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    radius_earth: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mean_radius_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    density_g_cm3: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    surface_gravity_m_s2: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    escape_velocity_km_s: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    semi_major_axis_au: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    orbital_period_days: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    eccentricity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sidereal_rotation_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    solar_day_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mean_temperature_k: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    known_moons_snapshot: Mapped[int] = mapped_column(Integer, default=0)
    atmosphere_json: Mapped[str] = mapped_column(Text, default='{}')
    composition: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reference_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    snapshot_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(String(180), default='NASA JPL / NSSDC')


class ImageAsset(Base):
    __tablename__ = 'image_assets'
    asset_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    object_name: Mapped[str] = mapped_column(String(180), index=True)
    object_type: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    provider: Mapped[str] = mapped_column(String(120))
    source_page_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    original_image_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    thumbnail_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    local_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    credit: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    license: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    image_type: Mapped[str] = mapped_column(String(64), index=True)
    is_artist_concept: Mapped[bool] = mapped_column(Boolean, default=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    checksum: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class DetectionMethod(Base):
    __tablename__ = 'detection_methods'
    method_key: Mapped[str] = mapped_column(String(40), primary_key=True)
    method_name: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[Text] = mapped_column(Text)
    required_inputs_json: Mapped[str] = mapped_column(Text, default='[]')
    is_supported: Mapped[bool] = mapped_column(Boolean, default=True)


class Molecule(Base):
    __tablename__ = 'molecules'
    chemical_formula: Mapped[str] = mapped_column(String(24), primary_key=True)
    molecule_name: Mapped[str] = mapped_column(String(120), unique=True)
    molecular_mass_u: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    scientific_relevance: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    abiotic_context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    diagnostic_bands_um: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class DatasetVersion(Base):
    __tablename__ = 'dataset_versions'
    __table_args__ = (UniqueConstraint('source_id', 'version', name='uq_dataset_source_version'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[str] = mapped_column(ForeignKey('data_sources.source_id', ondelete='CASCADE'), index=True)
    dataset_name: Mapped[str] = mapped_column(String(180))
    version: Mapped[str] = mapped_column(String(64))
    storage_uri: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    file_format: Mapped[str] = mapped_column(String(32), default='csv')
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    row_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    schema_version: Mapped[str] = mapped_column(String(32), default='1.0.0')
    validation_status: Mapped[str] = mapped_column(String(32), default='valid')
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class MLDataset(Base):
    __tablename__ = 'ml_datasets'
    __table_args__ = (UniqueConstraint('dataset_name', 'dataset_version', name='uq_ml_dataset_version'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_name: Mapped[str] = mapped_column(String(120), index=True)
    dataset_version: Mapped[str] = mapped_column(String(64))
    scientific_task: Mapped[str] = mapped_column(String(120))
    storage_uri: Mapped[str] = mapped_column(String(512))
    feature_schema_json: Mapped[str] = mapped_column(Text, default='[]')
    target_definition: Mapped[str] = mapped_column(Text, default='')
    split_strategy_json: Mapped[str] = mapped_column(Text, default='{}')
    training_count: Mapped[int] = mapped_column(Integer, default=0)
    validation_count: Mapped[int] = mapped_column(Integer, default=0)
    test_count: Mapped[int] = mapped_column(Integer, default=0)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ModelVersion(Base):
    __tablename__ = 'model_versions'
    __table_args__ = (UniqueConstraint('model_name', 'version', name='uq_model_name_version'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(120), index=True)
    version: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(80), default='baseline')
    architecture: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    dataset_version_label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    artifact_uri: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    artifact_checksum: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    evaluation_metrics_json: Mapped[str] = mapped_column(Text, default='{}')
    scientific_limitations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    approval_status: Mapped[str] = mapped_column(String(32), default='research', index=True)
    trained_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
