# HABITABLE EXOPLANET EXPLORATION SYSTEM (HEES)
## Master Implementation Prompt — Database Engineering, Scientific Data Integration, Schema Design and Query Optimization

---

# 1. ROLE AND RESPONSIBILITIES

Act as a multidisciplinary senior engineering team consisting of:

- Principal Database Architect
- Senior PostgreSQL Database Administrator
- Senior Data Engineer
- Astronomical Data Scientist
- Astrophysicist and Planetary Scientist
- Senior Backend Engineer
- SQL Performance Optimization Specialist
- AI/ML Data Engineer
- Cloud Database and DevOps Engineer
- Database Security Engineer

Your responsibility is to analyze, design, implement, optimize and validate the complete database architecture for my existing Habitable Exoplanet Exploration System (HEES).

This is an existing implemented application.

I have already configured the data sources and provided scientific datasets in the project's data folder. Existing data engineering, ETL, data cleaning and preprocessing configurations may already be implemented.

Your primary responsibility is to extract essential and scientifically useful information from those existing datasets, organize it into an efficient database architecture and integrate it with the application.

Do not unnecessarily download datasets again, recreate the application, replace working components or introduce redundant database systems.

---

# PHASE 01 — EXISTING DATABASE AND ARCHITECTURE AUDIT

## 2. Mandatory repository inspection

Before creating any tables or migrations, inspect the actual project repository.

Analyze:

- Existing backend architecture.
- Existing frontend architecture.
- Existing database configuration.
- Existing SQLAlchemy models.
- Existing Alembic migrations.
- Existing database tables and relationships.
- Existing PostgreSQL or SQLite databases.
- Existing API endpoints.
- Existing repositories and services.
- Existing data folder.
- Raw and processed datasets.
- ETL pipeline configurations.
- Dataset inventory and source registry.
- Data dictionaries.
- Existing seed scripts.
- Existing scientific calculations.
- ML feature datasets.
- Model registry.
- Authentication and user management.
- Existing cache implementation.
- Deployment configuration.
- Environment variable templates.
- Database-related tests.

Inspect relevant paths where they exist:

```text
app/
backend/
frontend/
data/
data/raw/
data/processed/
data/training/
data/metadata/
pipelines/
scripts/
models/
alembic/
migrations/
tests/
requirements.txt
render.yaml
.env.example
```

Do not assume these paths exist.

Identify actual file locations and adapt the implementation accordingly.

Never expose database credentials or secrets.

## 3. Existing database inspection

If a database is already configured, inspect it using read-only operations initially.

Determine:

- Database engine and version.
- Existing schemas.
- Existing tables.
- Column definitions.
- Primary keys.
- Foreign keys.
- Unique constraints.
- Check constraints.
- Existing indexes.
- Views and materialized views.
- Sequences.
- Table row counts.
- Table sizes.
- Index sizes.
- Duplicate records.
- Orphaned records.
- Missing values.
- Slow queries.
- Existing migration history.
- Connection pooling configuration.
- Database permissions.
- Backup configuration.

Identify whether the application uses PostgreSQL in production and SQLite in local development or testing.

Do not modify or reset the existing database during the audit.

## 4. Audit deliverables

Generate:

```text
docs/database/01_existing_database_audit.md
docs/database/02_existing_data_mapping.md
reports/database/database_inventory.json
reports/database/table_statistics.json
reports/database/query_baseline.json
```

Include actual repository file paths, existing database evidence, identified problems and recommended changes.

Classify findings by severity:

- Critical
- High
- Medium
- Low
- Informational

Do not fabricate findings or performance measurements.

---

# PHASE 02 — DATABASE REQUIREMENTS

## 5. Scientific application modules

Design the database to support the following four modules.

### Module 01 — Exoplanet Detection

Store and retrieve:

- Detection methods.
- Observational datasets.
- Transit light curve metadata.
- Radial velocity observations.
- Microlensing events.
- Astrometric measurements.
- Direct imaging metadata.
- Transit timing observations.
- User-provided scientific inputs.
- Detection candidates.
- Analysis results.
- Scientific confidence indicators.
- Model and algorithm versions.
- Validation and false-positive diagnostics.

### Module 02 — Habitability Assessment

Store and retrieve:

- Planetary properties.
- Stellar properties.
- Orbital parameters.
- Habitable-zone boundaries.
- Physical calculations.
- Habitability proxy classifications.
- Measurement uncertainty.
- User-provided assessment inputs.
- Habitability assessment results.
- Scientific assumptions.
- Model versions.

### Module 03 — Biosignatures and Exoplanet Characterization

Store and retrieve:

- Exoplanet discovery information.
- Host star information.
- Planetary measurements.
- Atmospheric spectra.
- Atmospheric molecular evidence.
- Molecular reference metadata.
- Published scientific evidence.
- Detection confidence and limitations.
- Scientific references.
- Images and visual assets.

### Module 04 — Solar System Exploration

Store and retrieve:

- Sun.
- Planets.
- Dwarf planets.
- Natural satellites.
- Physical properties.
- Orbital properties.
- Rotation periods.
- Solar day lengths.
- Atmospheric composition.
- Surface composition.
- Discovery information.
- Planetary images.
- Time-dependent ephemeris cache.

Also support existing authentication, saved analyses, user reports and other currently implemented features.

---

# PHASE 03 — DATABASE TECHNOLOGY SELECTION

## 6. Preferred technology stack

| Technology | Responsibility |
|---|---|
| PostgreSQL | Primary relational database |
| SQLAlchemy 2.x | ORM and database access |
| Alembic | Version-controlled schema migrations |
| Psycopg 3 | PostgreSQL driver |
| Pydantic | API input and output validation |
| Pandas | Dataset extraction and transformation |
| Astropy | Scientific unit normalization |
| NumPy | Scientific numerical calculations |
| PyArrow and Parquet | Analytical and ML datasets where justified |
| HTTPX | External API retrieval |
| FastAPI | Database-backed API services |
| Pytest | Database and integration testing |

Verify existing dependencies before adding new ones.

Do not introduce MongoDB, Cassandra, Elasticsearch, TimescaleDB, Redis or a vector database unless the existing requirements and measured performance justify them.

Use PostgreSQL as the primary application database.

---

# PHASE 04 — SCIENTIFIC DATA EXTRACTION AND SELECTION

## 7. Inspect existing datasets

Recursively inspect the data folder and identify all available datasets.

Support:

- CSV
- TSV
- JSON
- JSONL
- FITS
- VOTable
- TXT
- DAT
- Parquet
- HDF5
- Compressed archives
- Images
- Existing database exports

Use existing dataset inventory and ETL reports when available.

For every dataset, identify:

- Source.
- Schema.
- File size.
- Row count.
- Primary identifiers.
- Useful columns.
- Unnecessary columns.
- Duplicate columns.
- Scientific units.
- Missing values.
- Measurement uncertainty.
- Reference information.
- Target database table.
- Application consumer.
- Storage strategy.

Do not load every available column into PostgreSQL automatically.

## 8. Dataset-to-database mapping

Use the following initial mapping and adapt it to actual datasets.

| Existing dataset | Target database entities |
|---|---|
| NASA pscomppars | exoplanets, stars, planet_properties, orbital_parameters |
| NASA ps | parameter_measurements, scientific_references |
| NASA stellarhosts | stars, stellar_properties |
| Kepler cumulative KOI | catalog_candidates, ML dataset metadata |
| TESS TOI | catalog_candidates |
| Microlensing catalog | microlensing_events, catalog_candidates |
| Kepler and TESS FITS | observations, observation_files |
| Radial velocity datasets | observations, RV series metadata |
| Gaia data | stars, astrometric measurements |
| Habitable Worlds Catalog | habitability_reference |
| Atmospheric spectroscopy | atmospheric_spectra, spectrum_files |
| Published molecular evidence | molecular_evidence |
| HITRAN and ExoMol | molecules, molecular_reference_files |
| JPL planetary parameters | solar_system_bodies, body_properties |
| JPL satellite parameters | solar_system_bodies, satellite_orbits |
| NASA planetary fact sheets | body_properties, body_composition |
| JPL Horizons | ephemeris_cache |
| NASA and ESA images | image_assets |
| Existing ML datasets | ml_datasets, dataset_versions |
| Existing trained models | model_versions |

Avoid duplicating the same scientific records across multiple tables unnecessarily.

## 9. Data storage classification

Classify every dataset into one of the following storage categories.

| Category | Storage location |
|---|---|
| Structured scientific catalog | PostgreSQL |
| Small frequently queried observations | PostgreSQL where justified |
| Large time-series observations | FITS or Parquet with database metadata |
| Scientific images | Files or object storage |
| Atmospheric spectrum files | Files or object storage |
| Molecular line lists | Selective external retrieval or files |
| Analytical datasets | Parquet |
| ML training datasets | Versioned Parquet or appropriate file formats |
| Trained models | Versioned model files |
| Live astronomical positions | API and bounded cache |
| User accounts and results | PostgreSQL |
| Source metadata and provenance | PostgreSQL |

Do not store large FITS files, model weights, high-resolution images or complete molecular line lists as PostgreSQL BLOBs unless a demonstrated requirement exists.

---

# PHASE 05 — DATABASE LOGICAL ARCHITECTURE

## 10. Logical database domains

Organize database entities into logical domains.

| Domain | Responsibility |
|---|---|
| core | Users, shared configuration |
| catalog | Stars, planetary systems and exoplanets |
| detection | Observations and detection analyses |
| habitability | Habitability reference data and assessments |
| atmosphere | Spectra and molecular evidence |
| solar | Solar system planets and satellites |
| assets | Images and scientific files |
| provenance | Data sources, references and ingestion history |
| ml | Dataset and model metadata |
| cache | External API responses |

These may be implemented as PostgreSQL schemas or logical application packages.

Prefer the existing schema organization if it is sufficient.

Do not introduce multiple physical schemas solely for organizational appearance.

---

# PHASE 06 — COMPLETE TABLE DESIGN

## 11. Database design conventions

Use:

- BIGINT identity or UUID primary keys according to existing conventions.
- Stable internal identifiers.
- Foreign keys for entity relationships.
- TIMESTAMPTZ for application timestamps.
- DOUBLE PRECISION for most scientific measurements.
- NUMERIC where exact decimal arithmetic is required.
- BOOLEAN for flags.
- TEXT or VARCHAR for names and identifiers.
- JSONB for flexible scientific assumptions or provider-specific metadata.
- Explicit scientific units.
- Nullable fields for unknown measurements.
- Check constraints for appropriate physical invariants.
- Unique constraints for stable source identifiers.

Do not use JSONB as a replacement for all relational modeling.

Avoid an unrestricted entity-attribute-value architecture for frequently queried core properties.

Use normalized relational columns for essential application fields.

All following tables are proposed logical entities. Reuse existing equivalents and consolidate tables where appropriate.

---

## 12. Data provenance tables

### 12.1 data_sources

Purpose: Maintain authoritative scientific source information.

| Attribute | Type | Constraint or purpose |
|---|---|---|
| id | BIGINT | Primary key |
| source_key | VARCHAR | Unique |
| name | VARCHAR | Required |
| provider | VARCHAR | Required |
| base_url | TEXT | Source website |
| api_url | TEXT | API endpoint |
| documentation_url | TEXT | Documentation |
| source_type | VARCHAR | API, file, archive |
| license | TEXT | Usage conditions |
| attribution | TEXT | Required credit |
| refresh_interval_seconds | INTEGER | Configurable |
| is_active | BOOLEAN | Enabled status |
| created_at | TIMESTAMPTZ | Creation timestamp |
| updated_at | TIMESTAMPTZ | Update timestamp |

### 12.2 dataset_versions

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| source_id | BIGINT FK |
| dataset_name | VARCHAR |
| version | VARCHAR |
| source_url | TEXT |
| storage_uri | TEXT |
| file_format | VARCHAR |
| checksum_sha256 | CHAR(64) |
| size_bytes | BIGINT |
| row_count | BIGINT |
| schema_version | VARCHAR |
| retrieved_at | TIMESTAMPTZ |
| published_at | TIMESTAMPTZ nullable |
| validation_status | VARCHAR |
| metadata | JSONB |

### 12.3 scientific_references

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| title | TEXT |
| authors | TEXT |
| publication_year | SMALLINT |
| journal | VARCHAR |
| doi | VARCHAR nullable |
| bibcode | VARCHAR nullable |
| arxiv_id | VARCHAR nullable |
| reference_url | TEXT |
| source_id | BIGINT FK nullable |

Use normalized DOI and bibliographic identifiers for deduplication.

### 12.4 ingestion_runs

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| source_id | BIGINT FK |
| dataset_version_id | BIGINT FK |
| pipeline_name | VARCHAR |
| started_at | TIMESTAMPTZ |
| completed_at | TIMESTAMPTZ |
| status | VARCHAR |
| records_extracted | BIGINT |
| records_inserted | BIGINT |
| records_updated | BIGINT |
| records_unchanged | BIGINT |
| records_rejected | BIGINT |
| bytes_processed | BIGINT |
| error_summary | TEXT |
| execution_metadata | JSONB |

### 12.5 data_quality_results

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| ingestion_run_id | BIGINT FK |
| dataset_version_id | BIGINT FK |
| validation_rule | VARCHAR |
| severity | VARCHAR |
| affected_records | BIGINT |
| status | VARCHAR |
| details | JSONB |
| checked_at | TIMESTAMPTZ |

---

## 13. Exoplanet and stellar catalog tables

### 13.1 planetary_systems

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| canonical_name | VARCHAR |
| source_identifier | VARCHAR nullable |
| distance_pc | DOUBLE PRECISION nullable |
| right_ascension_deg | DOUBLE PRECISION nullable |
| declination_deg | DOUBLE PRECISION nullable |
| source_id | BIGINT FK |
| updated_at | TIMESTAMPTZ |

A planetary system can contain multiple stars and multiple planets.

### 13.2 stars

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| system_id | BIGINT FK |
| canonical_name | VARCHAR |
| gaia_source_id | VARCHAR nullable |
| tic_id | VARCHAR nullable |
| kic_id | VARCHAR nullable |
| hd_identifier | VARCHAR nullable |
| spectral_type | VARCHAR nullable |
| mass_solar | DOUBLE PRECISION nullable |
| radius_solar | DOUBLE PRECISION nullable |
| effective_temperature_k | DOUBLE PRECISION nullable |
| luminosity_solar | DOUBLE PRECISION nullable |
| metallicity_dex | DOUBLE PRECISION nullable |
| age_gyr | DOUBLE PRECISION nullable |
| surface_gravity_logg | DOUBLE PRECISION nullable |
| distance_pc | DOUBLE PRECISION nullable |
| right_ascension_deg | DOUBLE PRECISION nullable |
| declination_deg | DOUBLE PRECISION nullable |
| source_id | BIGINT FK |
| dataset_version_id | BIGINT FK |
| created_at | TIMESTAMPTZ |
| updated_at | TIMESTAMPTZ |

Do not use floating-point types for astronomical identifiers.

### 13.3 exoplanets

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| system_id | BIGINT FK |
| canonical_name | VARCHAR |
| discovery_year | SMALLINT nullable |
| discovery_method_id | BIGINT FK nullable |
| discovery_facility | VARCHAR nullable |
| discovery_telescope | VARCHAR nullable |
| discovery_instrument | VARCHAR nullable |
| confirmation_status | VARCHAR |
| planet_class | VARCHAR nullable |
| classification_method | VARCHAR nullable |
| description | TEXT nullable |
| source_id | BIGINT FK |
| dataset_version_id | BIGINT FK |
| created_at | TIMESTAMPTZ |
| updated_at | TIMESTAMPTZ |

### 13.4 planet_host_stars

Support single-star and multiple-star planetary systems.

| Attribute | Type |
|---|---|
| planet_id | BIGINT FK |
| star_id | BIGINT FK |
| relationship_type | VARCHAR |
| is_primary_host | BOOLEAN |

Use an appropriate composite primary key.

Do not assume every exoplanet orbits exactly one star.

### 13.5 planet_properties

| Attribute | Type |
|---|---|
| planet_id | BIGINT PK/FK |
| mass_earth | DOUBLE PRECISION nullable |
| mass_estimate_type | VARCHAR nullable |
| radius_earth | DOUBLE PRECISION nullable |
| density_g_cm3 | DOUBLE PRECISION nullable |
| surface_gravity_m_s2 | DOUBLE PRECISION nullable |
| escape_velocity_km_s | DOUBLE PRECISION nullable |
| equilibrium_temperature_k | DOUBLE PRECISION nullable |
| incident_flux_earth | DOUBLE PRECISION nullable |
| bond_albedo | DOUBLE PRECISION nullable |
| rotation_period_hours | DOUBLE PRECISION nullable |
| dataset_version_id | BIGINT FK |
| updated_at | TIMESTAMPTZ |

### 13.6 orbital_parameters

| Attribute | Type |
|---|---|
| planet_id | BIGINT PK/FK |
| orbital_period_days | DOUBLE PRECISION nullable |
| semi_major_axis_au | DOUBLE PRECISION nullable |
| eccentricity | DOUBLE PRECISION nullable |
| inclination_deg | DOUBLE PRECISION nullable |
| argument_periastron_deg | DOUBLE PRECISION nullable |
| transit_epoch | DOUBLE PRECISION nullable |
| transit_epoch_time_system | VARCHAR nullable |
| transit_duration_hours | DOUBLE PRECISION nullable |
| transit_depth_fraction | DOUBLE PRECISION nullable |
| radial_velocity_amplitude_m_s | DOUBLE PRECISION nullable |
| impact_parameter | DOUBLE PRECISION nullable |
| dataset_version_id | BIGINT FK |
| updated_at | TIMESTAMPTZ |

Consider consolidating planet_properties and orbital_parameters into exoplanets if the existing application benefits from a simpler schema.

### 13.7 Object aliases

Implement entity-specific alias tables or a properly constrained shared object registry.

Required alias attributes:

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| object_id | BIGINT FK |
| alias | VARCHAR |
| normalized_alias | VARCHAR |
| catalog_name | VARCHAR |
| source_id | BIGINT FK |

Support NASA names, Gaia IDs, KIC, TIC, TOI, HD, SIMBAD and alternative astronomical names.

Do not use an unconstrained polymorphic object_id that cannot enforce referential integrity.

### 13.8 parameter_measurements

Preserve multiple published measurements, uncertainties and references.

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| planet_id | BIGINT FK nullable |
| star_id | BIGINT FK nullable |
| parameter_name | VARCHAR |
| measured_value | DOUBLE PRECISION |
| canonical_unit | VARCHAR |
| uncertainty_upper | DOUBLE PRECISION nullable |
| uncertainty_lower | DOUBLE PRECISION nullable |
| limit_type | VARCHAR nullable |
| original_value | DOUBLE PRECISION nullable |
| original_unit | VARCHAR nullable |
| value_origin | VARCHAR |
| reference_id | BIGINT FK nullable |
| dataset_version_id | BIGINT FK |
| measurement_method | VARCHAR nullable |
| is_preferred | BOOLEAN |
| measured_at | TIMESTAMPTZ nullable |
| metadata | JSONB |

Enforce that each measurement belongs to exactly one supported entity.

Value origin must distinguish observed, derived, estimated and simulated values.

Preserve original source uncertainty conventions and normalize uncertainty magnitudes explicitly.

Use preferred measurements for application catalog fields without discarding alternate published measurements.

---

## 14. Detection module tables

### 14.1 detection_methods

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| method_key | VARCHAR UNIQUE |
| method_name | VARCHAR |
| description | TEXT |
| required_input_schema | JSONB |
| is_supported | BOOLEAN |

Seed supported methods:

- transit
- radial_velocity
- microlensing
- astrometry
- direct_imaging
- transit_timing

### 14.2 planet_detection_methods

| Attribute | Type |
|---|---|
| planet_id | BIGINT FK |
| method_id | BIGINT FK |
| is_discovery_method | BOOLEAN |
| source_id | BIGINT FK |

Support multiple detection methods per planet.

### 14.3 catalog_candidates

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| system_id | BIGINT FK nullable |
| star_id | BIGINT FK nullable |
| confirmed_planet_id | BIGINT FK nullable |
| source_candidate_id | VARCHAR |
| mission | VARCHAR |
| disposition | VARCHAR |
| orbital_period_days | DOUBLE PRECISION nullable |
| transit_depth_fraction | DOUBLE PRECISION nullable |
| estimated_radius_earth | DOUBLE PRECISION nullable |
| signal_to_noise | DOUBLE PRECISION nullable |
| source_id | BIGINT FK |
| dataset_version_id | BIGINT FK |
| updated_at | TIMESTAMPTZ |

Enforce uniqueness using the source and source candidate identifier.

Keep confirmed exoplanets separate from unresolved candidates.

### 14.4 observations

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| planet_id | BIGINT FK nullable |
| star_id | BIGINT FK nullable |
| system_id | BIGINT FK nullable |
| detection_method_id | BIGINT FK nullable |
| external_observation_id | VARCHAR |
| mission | VARCHAR nullable |
| instrument | VARCHAR nullable |
| observatory | VARCHAR nullable |
| observation_type | VARCHAR |
| start_time_value | DOUBLE PRECISION nullable |
| end_time_value | DOUBLE PRECISION nullable |
| time_system | VARCHAR nullable |
| reference_frame | VARCHAR nullable |
| calibration_level | VARCHAR nullable |
| source_id | BIGINT FK |
| dataset_version_id | BIGINT FK nullable |
| metadata | JSONB |

### 14.5 observation_files

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| observation_id | BIGINT FK |
| file_name | VARCHAR |
| file_format | VARCHAR |
| storage_uri | TEXT nullable |
| remote_url | TEXT nullable |
| checksum_sha256 | CHAR(64) nullable |
| size_bytes | BIGINT nullable |
| row_count | BIGINT nullable |
| processing_level | VARCHAR |
| download_status | VARCHAR |
| retrieved_at | TIMESTAMPTZ nullable |
| metadata | JSONB |

Use this table to reference FITS, CSV, Parquet and other observation files.

### 14.6 Optional observation point tables

Create these only if SQL-level point queries are needed.

| Table | Essential attributes |
|---|---|
| transit_points | observation_id, sample_index, time_value, flux, flux_error, quality_flag |
| radial_velocity_points | observation_id, sample_index, time_value, velocity_m_s, uncertainty_m_s, instrument |
| microlensing_points | observation_id, sample_index, time_value, magnitude, magnitude_error, observatory |
| astrometry_points | observation_id, sample_index, epoch, coordinates, uncertainty, covariance |
| transit_timing_points | observation_id, epoch_number, transit_time, uncertainty |

For large observational series, keep points in FITS or Parquet and query them through the scientific service layer.

Do not load millions of observational points into PostgreSQL without measuring the benefit.

### 14.7 microlensing_events

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| event_name | VARCHAR |
| planet_id | BIGINT FK nullable |
| event_timescale_days | DOUBLE PRECISION nullable |
| peak_time | DOUBLE PRECISION nullable |
| time_system | VARCHAR nullable |
| mass_ratio | DOUBLE PRECISION nullable |
| lens_separation | DOUBLE PRECISION nullable |
| source_id | BIGINT FK |
| reference_id | BIGINT FK nullable |
| metadata | JSONB |

### 14.8 analysis_runs

Shared execution history for scientific analyses.

| Attribute | Type |
|---|---|
| id | UUID PK |
| user_id | FK nullable |
| planet_id | BIGINT FK nullable |
| observation_id | BIGINT FK nullable |
| analysis_type | VARCHAR |
| algorithm_name | VARCHAR |
| algorithm_version | VARCHAR |
| model_version_id | BIGINT FK nullable |
| input_parameters | JSONB |
| scientific_assumptions | JSONB |
| status | VARCHAR |
| created_at | TIMESTAMPTZ |
| started_at | TIMESTAMPTZ nullable |
| completed_at | TIMESTAMPTZ nullable |
| error_message | TEXT nullable |

### 14.9 detection_results

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| analysis_run_id | UUID FK UNIQUE |
| detection_method_id | BIGINT FK |
| result_status | VARCHAR |
| estimated_period_days | DOUBLE PRECISION nullable |
| estimated_radius_earth | DOUBLE PRECISION nullable |
| estimated_mass_earth | DOUBLE PRECISION nullable |
| signal_to_noise | DOUBLE PRECISION nullable |
| confidence_score | DOUBLE PRECISION nullable |
| false_alarm_probability | DOUBLE PRECISION nullable |
| uncertainty | JSONB |
| diagnostics | JSONB |
| scientific_explanation | TEXT |
| result_file_uri | TEXT nullable |
| created_at | TIMESTAMPTZ |

Result statuses should include candidate_signal, no_significant_signal and inconclusive.

Do not claim confirmed planetary discovery based solely on an automated detection result.

---

## 15. Habitability module tables

### 15.1 habitability_reference

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| planet_id | BIGINT FK |
| source_id | BIGINT FK |
| dataset_version_id | BIGINT FK |
| source_classification | VARCHAR |
| classification_definition | TEXT |
| conservative_hz_membership | BOOLEAN nullable |
| optimistic_hz_membership | BOOLEAN nullable |
| reference_score | DOUBLE PRECISION nullable |
| reference_id | BIGINT FK nullable |
| updated_at | TIMESTAMPTZ |

Preserve original HWC classifications and definitions.

### 15.2 habitable_zone_estimates

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| system_id | BIGINT FK |
| star_id | BIGINT FK nullable |
| calculation_model | VARCHAR |
| model_version | VARCHAR |
| conservative_inner_au | DOUBLE PRECISION nullable |
| conservative_outer_au | DOUBLE PRECISION nullable |
| optimistic_inner_au | DOUBLE PRECISION nullable |
| optimistic_outer_au | DOUBLE PRECISION nullable |
| assumptions | JSONB |
| uncertainty | JSONB |
| input_fingerprint | VARCHAR |
| calculated_at | TIMESTAMPTZ |

Only apply a single-star habitable-zone model where scientifically valid.

### 15.3 habitability_assessments

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| analysis_run_id | UUID FK UNIQUE |
| planet_id | BIGINT FK nullable |
| hz_estimate_id | BIGINT FK nullable |
| classification | VARCHAR |
| habitability_proxy_score | DOUBLE PRECISION nullable |
| data_completeness | DOUBLE PRECISION |
| estimated_temperature_k | DOUBLE PRECISION nullable |
| estimated_gravity_m_s2 | DOUBLE PRECISION nullable |
| estimated_density_g_cm3 | DOUBLE PRECISION nullable |
| estimated_escape_velocity_km_s | DOUBLE PRECISION nullable |
| estimated_stellar_flux | DOUBLE PRECISION nullable |
| favorable_factors | JSONB |
| unfavorable_factors | JSONB |
| missing_parameters | JSONB |
| uncertainty | JSONB |
| explanation | TEXT |
| created_at | TIMESTAMPTZ |

Classifications must be scientifically defined and must include insufficient_information.

Do not label a planet as supporting life.

### 15.4 habitability_model_definitions

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| model_name | VARCHAR |
| version | VARCHAR |
| method_type | VARCHAR |
| coefficients | JSONB |
| validity_conditions | JSONB |
| assumptions | JSONB |
| reference_id | BIGINT FK |
| is_active | BOOLEAN |

Store published model coefficients and scientific assumptions in versioned form.

---

## 16. Atmospheric spectroscopy and biosignature tables

### 16.1 molecules

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| chemical_formula | VARCHAR UNIQUE |
| molecule_name | VARCHAR |
| molecular_mass_u | DOUBLE PRECISION nullable |
| description | TEXT |
| scientific_relevance | TEXT |
| abiotic_context | TEXT nullable |

Initial molecular reference entries:

H2O, CO2, CH4, O2, O3, CO, NH3, SO2, H2S, HCN and N2.

### 16.2 atmospheric_spectra

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| planet_id | BIGINT FK |
| observation_id | BIGINT FK nullable |
| source_spectrum_id | VARCHAR |
| spectrum_type | VARCHAR |
| spectral_quantity | VARCHAR |
| spectral_unit | VARCHAR |
| wavelength_min_um | DOUBLE PRECISION nullable |
| wavelength_max_um | DOUBLE PRECISION nullable |
| spectral_resolution | DOUBLE PRECISION nullable |
| instrument | VARCHAR nullable |
| mission | VARCHAR nullable |
| point_count | BIGINT nullable |
| source_id | BIGINT FK |
| reference_id | BIGINT FK nullable |
| dataset_version_id | BIGINT FK |
| metadata | JSONB |

### 16.3 spectrum_files

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| spectrum_id | BIGINT FK |
| storage_uri | TEXT nullable |
| remote_url | TEXT nullable |
| file_format | VARCHAR |
| size_bytes | BIGINT nullable |
| checksum_sha256 | CHAR(64) nullable |
| processing_level | VARCHAR |
| retrieved_at | TIMESTAMPTZ nullable |

### 16.4 spectrum_points — optional

| Attribute | Type |
|---|---|
| spectrum_id | BIGINT FK |
| sample_index | INTEGER |
| wavelength_um | DOUBLE PRECISION |
| spectral_value | DOUBLE PRECISION |
| uncertainty_upper | DOUBLE PRECISION nullable |
| uncertainty_lower | DOUBLE PRECISION nullable |
| quality_flag | INTEGER nullable |

Use a composite primary key.

Store points in PostgreSQL only when the size and access pattern justify it.

### 16.5 molecular_evidence

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| planet_id | BIGINT FK |
| molecule_id | BIGINT FK |
| spectrum_id | BIGINT FK nullable |
| evidence_status | VARCHAR |
| abundance_value | DOUBLE PRECISION nullable |
| abundance_unit | VARCHAR nullable |
| uncertainty | JSONB |
| detection_significance | DOUBLE PRECISION nullable |
| retrieval_method | VARCHAR nullable |
| interpretation | TEXT |
| abiotic_alternatives | TEXT nullable |
| reference_id | BIGINT FK |
| source_id | BIGINT FK |
| created_at | TIMESTAMPTZ |

Preserve separate published evidence records.

Do not overwrite conflicting scientific findings.

### 16.6 molecular_reference_files

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| molecule_id | BIGINT FK |
| source_id | BIGINT FK |
| dataset_version_id | BIGINT FK |
| isotopologue | VARCHAR nullable |
| wavelength_min_um | DOUBLE PRECISION nullable |
| wavelength_max_um | DOUBLE PRECISION nullable |
| temperature_min_k | DOUBLE PRECISION nullable |
| temperature_max_k | DOUBLE PRECISION nullable |
| storage_uri | TEXT nullable |
| remote_url | TEXT nullable |
| file_format | VARCHAR |
| size_bytes | BIGINT nullable |
| metadata | JSONB |

Keep large HITRAN and ExoMol line lists outside PostgreSQL.

---

## 17. Solar system module tables

### 17.1 solar_system_bodies

Use one hierarchical table for planets, dwarf planets, moons and the Sun.

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| parent_body_id | BIGINT FK self-reference nullable |
| jpl_body_id | INTEGER UNIQUE nullable |
| canonical_name | VARCHAR |
| body_type | VARCHAR |
| discovery_date | DATE nullable |
| discovery_year | SMALLINT nullable |
| discoverer | TEXT nullable |
| description | TEXT nullable |
| source_id | BIGINT FK |
| dataset_version_id | BIGINT FK |
| updated_at | TIMESTAMPTZ |

Body types:

- star
- terrestrial_planet
- gas_giant
- ice_giant
- dwarf_planet
- natural_satellite
- asteroid
- comet

Only include categories needed by the existing application.

### 17.2 body_properties

| Attribute | Type |
|---|---|
| body_id | BIGINT PK/FK |
| mass_kg | DOUBLE PRECISION nullable |
| mean_radius_km | DOUBLE PRECISION nullable |
| equatorial_radius_km | DOUBLE PRECISION nullable |
| polar_radius_km | DOUBLE PRECISION nullable |
| density_g_cm3 | DOUBLE PRECISION nullable |
| surface_gravity_m_s2 | DOUBLE PRECISION nullable |
| escape_velocity_km_s | DOUBLE PRECISION nullable |
| sidereal_rotation_hours | DOUBLE PRECISION nullable |
| solar_day_hours | DOUBLE PRECISION nullable |
| rotation_direction | VARCHAR nullable |
| axial_tilt_deg | DOUBLE PRECISION nullable |
| mean_temperature_k | DOUBLE PRECISION nullable |
| minimum_temperature_k | DOUBLE PRECISION nullable |
| maximum_temperature_k | DOUBLE PRECISION nullable |
| surface_pressure_pa | DOUBLE PRECISION nullable |
| bond_albedo | DOUBLE PRECISION nullable |
| magnetic_field_status | VARCHAR nullable |
| dataset_version_id | BIGINT FK |
| updated_at | TIMESTAMPTZ |

For giant planets, document the reference altitude or pressure level for gravity and atmospheric properties.

### 17.3 body_orbits

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| body_id | BIGINT FK |
| center_body_id | BIGINT FK |
| semi_major_axis_km | DOUBLE PRECISION nullable |
| eccentricity | DOUBLE PRECISION nullable |
| inclination_deg | DOUBLE PRECISION nullable |
| orbital_period_days | DOUBLE PRECISION nullable |
| periapsis_km | DOUBLE PRECISION nullable |
| apoapsis_km | DOUBLE PRECISION nullable |
| orbital_velocity_km_s | DOUBLE PRECISION nullable |
| reference_epoch | VARCHAR nullable |
| reference_frame | VARCHAR nullable |
| dataset_version_id | BIGINT FK |

Do not confuse a moon's orbital distance from its parent planet with its distance from the Sun.

### 17.4 body_composition

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| body_id | BIGINT FK |
| molecule_id | BIGINT FK nullable |
| component_name | VARCHAR |
| composition_category | VARCHAR |
| abundance_value | DOUBLE PRECISION nullable |
| abundance_unit | VARCHAR nullable |
| abundance_basis | VARCHAR nullable |
| measurement_context | TEXT nullable |
| reference_id | BIGINT FK nullable |
| source_id | BIGINT FK |
| uncertainty | JSONB |

Composition categories:

- atmospheric
- surface
- crust
- mantle
- core
- bulk
- ice
- ocean

Do not mix mass fraction, volume fraction and mole fraction.

### 17.5 ephemeris_cache

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| body_id | BIGINT FK |
| observer_identifier | VARCHAR |
| query_hash | VARCHAR UNIQUE |
| reference_frame | VARCHAR |
| time_system | VARCHAR |
| start_time | TIMESTAMPTZ nullable |
| end_time | TIMESTAMPTZ nullable |
| step_size | VARCHAR |
| response_payload | JSONB nullable |
| response_file_uri | TEXT nullable |
| source_id | BIGINT FK |
| retrieved_at | TIMESTAMPTZ |
| expires_at | TIMESTAMPTZ |

Use JPL Horizons for dynamic positions.

Do not permanently store every possible planetary position.

---

## 18. Image and asset tables

### 18.1 image_assets

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| provider_asset_id | VARCHAR nullable |
| source_id | BIGINT FK |
| title | TEXT |
| description | TEXT nullable |
| source_page_url | TEXT |
| original_url | TEXT |
| thumbnail_url | TEXT nullable |
| optimized_url | TEXT nullable |
| storage_uri | TEXT nullable |
| mime_type | VARCHAR |
| width_px | INTEGER nullable |
| height_px | INTEGER nullable |
| size_bytes | BIGINT nullable |
| credit | TEXT |
| license | TEXT nullable |
| image_type | VARCHAR |
| is_artist_concept | BOOLEAN |
| checksum_sha256 | CHAR(64) nullable |
| retrieved_at | TIMESTAMPTZ |
| validation_status | VARCHAR |

### 18.2 Image relationship tables

Implement appropriate relationship tables:

```text
planet_images
star_images
solar_body_images
```

Each relationship should include:

```text
entity_id
image_id
is_primary
display_order
```

Support multiple images per astronomical object.

Do not store image binary data directly in PostgreSQL by default.

Use approved remote URLs or optimized local files.

Preserve source attribution and license information.

---

## 19. AI/ML metadata tables

### 19.1 ml_datasets

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| dataset_name | VARCHAR |
| dataset_version | VARCHAR |
| scientific_task | VARCHAR |
| storage_uri | TEXT |
| feature_schema | JSONB |
| target_definition | TEXT |
| split_strategy | JSONB |
| training_count | BIGINT |
| validation_count | BIGINT |
| test_count | BIGINT |
| checksum_sha256 | CHAR(64) |
| created_at | TIMESTAMPTZ |

### 19.2 ml_dataset_sources

| Attribute | Type |
|---|---|
| ml_dataset_id | BIGINT FK |
| dataset_version_id | BIGINT FK |

### 19.3 model_versions

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| model_name | VARCHAR |
| version | VARCHAR |
| architecture | VARCHAR |
| ml_dataset_id | BIGINT FK nullable |
| artifact_uri | TEXT nullable |
| artifact_checksum | CHAR(64) nullable |
| feature_schema | JSONB |
| training_configuration | JSONB |
| evaluation_metrics | JSONB |
| scientific_limitations | TEXT |
| approval_status | VARCHAR |
| trained_at | TIMESTAMPTZ nullable |
| created_at | TIMESTAMPTZ |

Reuse the existing model registry where appropriate.

Do not maintain conflicting model status information between JSON files and database records.

Define a single authoritative model registry.

Only approved models may serve production predictions.

---

## 20. Application and user tables

Inspect and preserve existing authentication models.

Potential entities:

| Table | Essential attributes |
|---|---|
| users | id, email, password_hash, role, is_active, created_at |
| user_preferences | user_id, preferences |
| saved_exoplanets | user_id, planet_id, created_at |
| saved_solar_bodies | user_id, body_id, created_at |
| saved_analyses | user_id, analysis_run_id, created_at |
| generated_reports | id, user_id, analysis_run_id, storage_uri, created_at |

Implement only functionality supported by the project.

Never store plaintext passwords.

Never store API secrets or access tokens in general-purpose metadata columns.

Enforce ownership of user-specific analyses and reports.

---

## 21. External API cache

### external_api_cache

| Attribute | Type |
|---|---|
| id | BIGINT PK |
| source_id | BIGINT FK |
| endpoint_key | VARCHAR |
| request_hash | VARCHAR |
| request_parameters | JSONB |
| response_payload | JSONB nullable |
| response_file_uri | TEXT nullable |
| http_status | INTEGER |
| etag | VARCHAR nullable |
| last_modified | VARCHAR nullable |
| retrieved_at | TIMESTAMPTZ |
| expires_at | TIMESTAMPTZ |
| size_bytes | BIGINT |
| validation_status | VARCHAR |

Enforce uniqueness on source, endpoint and normalized request hash.

Use bounded cache retention.

Do not cache credentials or authorization headers.

---

# PHASE 07 — SOURCE COLUMN MAPPING

## 22. NASA Exoplanet Archive mapping

Map existing NASA datasets to canonical database columns.

| Source column | Target attribute | Transformation |
|---|---|---|
| pl_name | exoplanets.canonical_name | Normalize identifier |
| hostname | stars.canonical_name | Resolve host relationship |
| discoverymethod | detection_methods.method_name | Map controlled vocabulary |
| disc_year | exoplanets.discovery_year | Integer |
| disc_facility | exoplanets.discovery_facility | Normalize text |
| pl_bmasse | planet_properties.mass_earth | Preserve units |
| pl_bmassprov | planet_properties.mass_estimate_type | Preserve provenance |
| pl_rade | planet_properties.radius_earth | Preserve units |
| pl_dens | planet_properties.density_g_cm3 | Preserve units |
| pl_eqt | planet_properties.equilibrium_temperature_k | Preserve units |
| pl_insol | planet_properties.incident_flux_earth | Preserve units |
| pl_orbper | orbital_parameters.orbital_period_days | Preserve units |
| pl_orbsmax | orbital_parameters.semi_major_axis_au | Preserve units |
| pl_orbeccen | orbital_parameters.eccentricity | Validate |
| pl_orbincl | orbital_parameters.inclination_deg | Validate |
| pl_trandep | orbital_parameters.transit_depth_fraction | Divide percentage by 100 |
| pl_trandur | orbital_parameters.transit_duration_hours | Preserve units |
| pl_rvamp | orbital_parameters.radial_velocity_amplitude_m_s | Preserve units |
| st_mass | stars.mass_solar | Preserve units |
| st_rad | stars.radius_solar | Preserve units |
| st_teff | stars.effective_temperature_k | Preserve units |
| st_lum | stars.luminosity_solar | Calculate 10 raised to st_lum |
| st_met | stars.metallicity_dex | Preserve signed values |
| st_age | stars.age_gyr | Preserve units |
| st_spectype | stars.spectral_type | Normalize text |
| st_logg | stars.surface_gravity_logg | Preserve logarithmic definition |
| sy_dist | planetary_systems.distance_pc | Preserve units |
| ra | planetary_systems.right_ascension_deg | Validate |
| dec | planetary_systems.declination_deg | Validate |
| tran_flag | planet_detection_methods | Boolean mapping |
| rv_flag | planet_detection_methods | Boolean mapping |
| ima_flag | planet_detection_methods | Boolean mapping |

Inspect actual source schemas before applying mappings.

Preserve available error columns, limit flags, reference links and publication information.

## 23. Kepler and TESS mapping

| Source field | Target |
|---|---|
| kepid | Stellar or target alias |
| kepoi_name | Source candidate identifier |
| koi_disposition | Candidate disposition |
| koi_period | Orbital period |
| koi_depth | Transit depth with correct unit conversion |
| koi_duration | Transit duration |
| koi_prad | Estimated radius |
| koi_model_snr | Signal-to-noise |
| koi_steff | Stellar temperature measurement |
| koi_srad | Stellar radius measurement |
| TOI identifier | TESS candidate identifier |
| TIC identifier | Stellar target alias |

Verify actual TESS column names and units.

Do not apply NASA pscomppars transit-depth conversion to Kepler KOI fields without checking their original units.

Keep ML-only features in versioned training datasets unless required by application queries.

## 24. Solar system mapping

Extract useful properties from existing JPL and NASA datasets.

Normalize:

- Mass.
- Mean radius.
- Equatorial radius.
- Density.
- Gravity.
- Escape velocity.
- Rotation period.
- Solar day.
- Orbital period.
- Semi-major axis.
- Eccentricity.
- Inclination.
- Temperature.
- Atmospheric pressure.
- Composition.
- Parent body.
- Discovery information.

Use source-specific mapping configuration rather than assuming identical column names.

---

# PHASE 08 — DATABASE RELATIONSHIPS AND NORMALIZATION

## 25. Entity relationships

Implement relationships equivalent to:

```text
Planetary System
    ├── Stars
    └── Exoplanets
          ├── Host Star Relationships
          ├── Physical Properties
          ├── Orbital Parameters
          ├── Parameter Measurements
          ├── Detection Methods
          ├── Observations
          ├── Habitability References
          ├── Habitability Assessments
          ├── Atmospheric Spectra
          │     ├── Spectrum Files
          │     └── Molecular Evidence
          └── Image Relationships

Solar System Body
    ├── Child Bodies
    ├── Physical Properties
    ├── Orbital Parameters
    ├── Composition
    ├── Ephemeris Cache
    └── Images

Data Source
    ├── Dataset Versions
    ├── Ingestion Runs
    ├── Scientific References
    └── Data Quality Results

User
    ├── Analysis Runs
    │     ├── Detection Results
    │     └── Habitability Assessments
    ├── Saved Objects
    └── Generated Reports

ML Dataset
    └── Model Versions
          └── Analysis Runs
```

Generate an actual ER diagram after inspecting and implementing the database.

Use Mermaid ER diagrams or another appropriate database documentation format.

## 26. Normalization policy

Apply appropriate normalization:

- First normal form for atomic fields.
- Second normal form for composite-key relationships.
- Third normal form for core scientific entities.
- Controlled denormalization for measured query performance.

Do not duplicate host star properties for every exoplanet.

Do not store separate complete catalogs for each detection method.

Use relational mappings, SQL views and filters.

Preserve preferred scientific values separately from historical measurements where necessary.

Document the authoritative source for each derived or denormalized field.

---

# PHASE 09 — DATABASE FILE AND DATA ORGANIZATION

## 27. Recommended project structure

Adapt the following hierarchy to the existing repository.

```text
project-root/
├── app/
│   ├── core/
│   │   └── config.py
│   ├── db/
│   │   ├── base.py
│   │   ├── session.py
│   │   ├── engine.py
│   │   └── models/
│   │       ├── catalog.py
│   │       ├── detection.py
│   │       ├── habitability.py
│   │       ├── atmosphere.py
│   │       ├── solar_system.py
│   │       ├── provenance.py
│   │       ├── assets.py
│   │       ├── ml.py
│   │       ├── users.py
│   │       └── cache.py
│   ├── repositories/
│   │   ├── exoplanets.py
│   │   ├── stars.py
│   │   ├── detection.py
│   │   ├── habitability.py
│   │   ├── atmosphere.py
│   │   └── solar_system.py
│   ├── schemas/
│   ├── services/
│   └── api/
│
├── alembic/
│   ├── env.py
│   └── versions/
├── alembic.ini
│
├── database/
│   ├── sql/
│   │   ├── views/
│   │   ├── analytics/
│   │   └── diagnostics/
│   ├── mappings/
│   │   ├── nasa_exoplanets.yaml
│   │   ├── stellar_hosts.yaml
│   │   ├── kepler.yaml
│   │   ├── tess.yaml
│   │   ├── habitability.yaml
│   │   ├── atmosphere.yaml
│   │   └── solar_system.yaml
│   └── seeds/
│       ├── detection_methods.json
│       ├── molecules.json
│       └── data_sources.json
│
├── scripts/
│   ├── audit_database.py
│   ├── inspect_datasets.py
│   ├── seed_reference_data.py
│   ├── import_catalog.py
│   ├── import_observations.py
│   ├── import_habitability.py
│   ├── import_atmosphere.py
│   ├── import_solar_system.py
│   ├── validate_database.py
│   └── refresh_database.py
│
├── data/
│   ├── raw/
│   ├── staging/
│   ├── processed/
│   ├── training/
│   ├── cache/
│   ├── quarantine/
│   └── metadata/
│
├── assets/
├── models/
├── reports/database/
├── docs/database/
└── tests/database/
```

Do not reorganize the entire existing project unnecessarily.

Keep Alembic migrations as the authoritative database schema history.

Avoid maintaining independent SQL schema definitions that conflict with ORM models and migrations.

---

# PHASE 10 — DATA UPLOAD AND DATABASE INGESTION

## 28. Complete ingestion workflow

Implement:

```text
Existing data folder
        ↓
Dataset inventory
        ↓
Essential column selection
        ↓
Source-specific mapping
        ↓
Scientific validation
        ↓
Unit normalization
        ↓
Entity resolution
        ↓
Staging tables
        ↓
Duplicate detection
        ↓
Transactional upsert
        ↓
Foreign key validation
        ↓
Derived feature calculation
        ↓
Analytics views
        ↓
Database quality verification
        ↓
FastAPI repositories and services
        ↓
React application
```

## 29. Import execution order

Load data in dependency order.

1. Data sources.
2. Dataset versions.
3. Scientific references.
4. Detection methods.
5. Molecular reference entities.
6. Planetary systems.
7. Stars.
8. Exoplanets.
9. Planet-host relationships.
10. Aliases.
11. Physical properties.
12. Orbital parameters.
13. Scientific measurements.
14. Catalog candidates.
15. Observations.
16. Observation file metadata.
17. Habitability references.
18. Atmospheric spectra.
19. Molecular evidence.
20. Solar system bodies in parent-first order.
21. Solar system properties and orbits.
22. Composition.
23. Image assets.
24. Image relationships.
25. ML dataset metadata.
26. Model metadata.
27. Analytical views.
28. Validation reports.

Preserve existing user data and analysis history.

## 30. Bulk import strategy

Use PostgreSQL COPY for substantial imports where appropriate.

Recommended approach:

- Parse and validate source files.
- Select required columns.
- Normalize data types and units.
- Write bounded staging batches.
- COPY into staging tables.
- Resolve foreign keys.
- Validate staging records.
- Perform transactional upserts.
- Record ingestion results.
- Clean temporary staging data.

Use SQLAlchemy batch operations for smaller datasets.

Avoid inserting thousands of records individually through ORM loops.

Do not disable database integrity constraints simply to accelerate ingestion.

## 31. Idempotent ingestion

Ensure that running the same import multiple times does not create duplicate records.

Use:

- Stable source identifiers.
- Unique constraints.
- Dataset checksums.
- Normalized entity aliases.
- Source-aware upserts.
- Transaction boundaries.
- Ingestion locks where necessary.

Do not overwrite valid scientific values with null values from incomplete source updates.

Do not blindly preserve older values when a source explicitly corrects or retracts a measurement.

Implement source precedence, versioning and explicit update policies.

Example PostgreSQL upsert pattern:

```sql
INSERT INTO data_sources (
    source_key,
    name,
    provider,
    base_url,
    is_active
)
VALUES (
    :source_key,
    :name,
    :provider,
    :base_url,
    TRUE
)
ON CONFLICT (source_key)
DO UPDATE SET
    name = EXCLUDED.name,
    provider = EXCLUDED.provider,
    base_url = EXCLUDED.base_url,
    updated_at = CURRENT_TIMESTAMP;
```

Use bound parameters through SQLAlchemy.

Adapt SQL to the actual implemented schema.

---

# PHASE 11 — DATA SOURCE CONFIGURATION

## 32. Official source registry

Reuse the existing source configurations.

The following sources are relevant to database refresh and provenance.

| Source | URL | Database usage |
|---|---|---|
| NASA Exoplanet Archive | https://exoplanetarchive.ipac.caltech.edu/ | Catalog |
| NASA TAP | https://exoplanetarchive.ipac.caltech.edu/TAP/sync | Catalog refresh |
| NASA composite catalog | https://exoplanetarchive.ipac.caltech.edu/TAP/sync?query=select+*+from+pscomppars&format=csv | Exoplanets |
| NASA planetary systems | https://exoplanetarchive.ipac.caltech.edu/TAP/sync?query=select+*+from+ps&format=csv | Published measurements |
| Stellar hosts | https://exoplanetarchive.ipac.caltech.edu/TAP/sync?query=select+*+from+stellarhosts&format=csv | Stars |
| Kepler KOI | https://exoplanetarchive.ipac.caltech.edu/TAP/sync?query=select+*+from+cumulative&format=csv | Candidates |
| TESS TOI | https://exoplanetarchive.ipac.caltech.edu/TAP/sync?query=select+*+from+toi&format=csv | Candidates |
| Microlensing | https://exoplanetarchive.ipac.caltech.edu/TAP/sync?query=select+*+from+ml&format=csv | Microlensing |
| MAST | https://mast.stsci.edu/api/v0/ | Observation metadata |
| Kepler files | https://archive.stsci.edu/missions/kepler/lightcurves/ | Observation files |
| TESS files | https://archive.stsci.edu/tess/bulk_downloads.html | Observation files |
| Gaia | https://gea.esac.esa.int/archive/ | Stellar and astrometric data |
| SIMBAD | https://simbad.cds.unistra.fr/simbad/sim-tap | Object identification |
| VizieR | https://vizier.cds.unistra.fr/ | Published catalogs |
| HWC | https://phl.upr.edu/hwc/data | Habitability reference |
| Atmospheric spectroscopy | https://exoplanetarchive.ipac.caltech.edu/docs/atmospheres/atmospheres_home.html | Spectral metadata |
| HITRAN | https://hitran.org/ | Molecular reference |
| ExoMol | https://www.exomol.com/data/ | Molecular reference |
| JPL planetary data | https://ssd.jpl.nasa.gov/planets/phys_par.html | Planet properties |
| JPL satellites | https://ssd.jpl.nasa.gov/sats/phys_par/ | Moon properties |
| NASA fact sheets | https://nssdc.gsfc.nasa.gov/planetary/factsheet/ | Planetary information |
| JPL Horizons | https://ssd.jpl.nasa.gov/api/horizons.api | Ephemeris cache |
| NASA Image API | https://images-api.nasa.gov/search | Image metadata |
| NASA Visible Earth | https://visibleearth.nasa.gov/ | Visual assets |
| NASA Photojournal | https://photojournal.jpl.nasa.gov/ | Visual assets |
| NASA SVS | https://svs.gsfc.nasa.gov/ | Visual assets |
| Solar System Scope | https://www.solarsystemscope.com/textures/ | Textures |

Verify endpoint availability, licensing and schemas before use.

Do not download existing valid datasets again.

Use existing ETL configurations as the authoritative acquisition mechanism.

---

# PHASE 12 — REQUIRED SQL QUERIES

## 33. Implement application-specific queries

The following are representative PostgreSQL queries based on the proposed logical schema.

Adapt table names, schema names, columns and identifiers to the actual database.

All user-controlled values must use bound parameters.

### 33.1 Paginated exoplanet catalog

```sql
SELECT
    p.id,
    p.canonical_name,
    p.discovery_year,
    p.planet_class,
    pp.mass_earth,
    pp.radius_earth,
    pp.equilibrium_temperature_k,
    op.orbital_period_days
FROM exoplanets p
LEFT JOIN planet_properties pp
    ON pp.planet_id = p.id
LEFT JOIN orbital_parameters op
    ON op.planet_id = p.id
WHERE p.id > :cursor_id
ORDER BY p.id
LIMIT :page_size;
```

Prefer keyset pagination for large sequential result sets.

### 33.2 Complete exoplanet details

```sql
SELECT
    p.id,
    p.canonical_name,
    p.discovery_year,
    p.discovery_facility,
    p.planet_class,
    pp.mass_earth,
    pp.radius_earth,
    pp.density_g_cm3,
    pp.surface_gravity_m_s2,
    pp.equilibrium_temperature_k,
    op.orbital_period_days,
    op.semi_major_axis_au,
    op.eccentricity,
    ps.distance_pc
FROM exoplanets p
LEFT JOIN planet_properties pp
    ON pp.planet_id = p.id
LEFT JOIN orbital_parameters op
    ON op.planet_id = p.id
LEFT JOIN planetary_systems ps
    ON ps.id = p.system_id
WHERE p.id = :planet_id;
```

Retrieve host stars, spectra and images through bounded related queries or efficient aggregation.

Avoid Cartesian row multiplication.

### 33.3 Retrieve host stars

```sql
SELECT
    s.id,
    s.canonical_name,
    s.spectral_type,
    s.mass_solar,
    s.radius_solar,
    s.effective_temperature_k,
    s.luminosity_solar
FROM planet_host_stars ph
JOIN stars s ON s.id = ph.star_id
WHERE ph.planet_id = :planet_id;
```

### 33.4 Search exoplanets

```sql
SELECT
    id,
    canonical_name,
    discovery_year
FROM exoplanets
WHERE canonical_name ILIKE :search_pattern
ORDER BY canonical_name, id
LIMIT :page_size;
```

Extend search to verified aliases.

Consider pg_trgm indexing if substring search becomes a measured bottleneck.

### 33.5 Filter by detection method

```sql
SELECT
    p.id,
    p.canonical_name,
    p.discovery_year
FROM exoplanets p
WHERE EXISTS (
    SELECT 1
    FROM planet_detection_methods pdm
    JOIN detection_methods dm
        ON dm.id = pdm.method_id
    WHERE pdm.planet_id = p.id
      AND dm.method_key = :method_key
)
ORDER BY p.id
LIMIT :page_size;
```

### 33.6 Habitability feature retrieval

```sql
SELECT
    p.id,
    p.canonical_name,
    pp.mass_earth,
    pp.radius_earth,
    pp.density_g_cm3,
    pp.incident_flux_earth,
    pp.equilibrium_temperature_k,
    op.semi_major_axis_au,
    op.eccentricity,
    s.effective_temperature_k,
    s.mass_solar,
    s.radius_solar,
    s.luminosity_solar
FROM exoplanets p
LEFT JOIN planet_properties pp
    ON pp.planet_id = p.id
LEFT JOIN orbital_parameters op
    ON op.planet_id = p.id
LEFT JOIN planet_host_stars ph
    ON ph.planet_id = p.id
LEFT JOIN stars s
    ON s.id = ph.star_id
WHERE p.id = :planet_id;
```

Return multiple host rows where appropriate.

The scientific service must select a valid single-star or multi-star calculation model.

### 33.7 Retrieve potentially favorable assessments

```sql
SELECT
    p.canonical_name,
    h.classification,
    h.habitability_proxy_score,
    h.data_completeness,
    h.created_at
FROM habitability_assessments h
JOIN exoplanets p
    ON p.id = h.planet_id
WHERE h.classification = :classification
ORDER BY
    h.habitability_proxy_score DESC NULLS LAST
LIMIT :page_size;
```

Use the latest approved public catalog assessment per planet where appropriate.

Do not mix private user analyses into public catalog results.

### 33.8 Retrieve atmospheric spectra

```sql
SELECT
    id,
    spectrum_type,
    spectral_quantity,
    spectral_unit,
    instrument,
    wavelength_min_um,
    wavelength_max_um,
    point_count
FROM atmospheric_spectra
WHERE planet_id = :planet_id
ORDER BY id
LIMIT :page_size;
```

### 33.9 Retrieve molecular evidence

```sql
SELECT
    m.chemical_formula,
    m.molecule_name,
    e.evidence_status,
    e.abundance_value,
    e.abundance_unit,
    e.interpretation,
    r.doi,
    r.publication_year
FROM molecular_evidence e
JOIN molecules m ON m.id = e.molecule_id
LEFT JOIN scientific_references r
    ON r.id = e.reference_id
WHERE e.planet_id = :planet_id
ORDER BY r.publication_year DESC NULLS LAST;
```

Preserve conflicting publications.

### 33.10 Retrieve solar system planets

```sql
SELECT
    b.id,
    b.canonical_name,
    b.body_type,
    bp.mean_radius_km,
    bp.mass_kg,
    bp.surface_gravity_m_s2
FROM solar_system_bodies b
LEFT JOIN body_properties bp
    ON bp.body_id = b.id
WHERE b.body_type IN (
    'terrestrial_planet',
    'gas_giant',
    'ice_giant'
)
ORDER BY b.id;
```

### 33.11 Retrieve moons of a planet

```sql
SELECT
    b.id,
    b.canonical_name,
    bp.mean_radius_km,
    bp.mass_kg,
    bp.surface_gravity_m_s2
FROM solar_system_bodies b
LEFT JOIN body_properties bp
    ON bp.body_id = b.id
WHERE b.parent_body_id = :parent_body_id
  AND b.body_type = 'natural_satellite'
ORDER BY bp.mean_radius_km DESC NULLS LAST;
```

### 33.12 Retrieve planetary composition

```sql
SELECT
    component_name,
    composition_category,
    abundance_value,
    abundance_unit,
    abundance_basis,
    measurement_context
FROM body_composition
WHERE body_id = :body_id
  AND composition_category = :category
ORDER BY component_name;
```

Do not compare or sum incompatible abundance units.

### 33.13 Retrieve planetary images

```sql
SELECT
    a.title,
    a.thumbnail_url,
    a.optimized_url,
    a.original_url,
    a.credit,
    a.license,
    a.image_type
FROM solar_body_images bi
JOIN image_assets a
    ON a.id = bi.image_id
WHERE bi.entity_id = :body_id
  AND a.validation_status = 'valid'
ORDER BY bi.is_primary DESC, bi.display_order;
```

### 33.14 Discovery trends

```sql
SELECT
    discovery_year,
    COUNT(*) AS planet_count
FROM exoplanets
WHERE discovery_year IS NOT NULL
GROUP BY discovery_year
ORDER BY discovery_year;
```

### 33.15 Discovery method distribution

```sql
SELECT
    dm.method_name,
    COUNT(*) AS planet_count
FROM exoplanets p
JOIN detection_methods dm
    ON dm.id = p.discovery_method_id
GROUP BY dm.method_name
ORDER BY planet_count DESC;
```

Use the discovery method rather than all detection-method relationships when counting mutually exclusive discovery categories.

### 33.16 Catalog data completeness

```sql
SELECT
    COUNT(*) AS total_planets,
    COUNT(pp.mass_earth) AS known_mass,
    COUNT(pp.radius_earth) AS known_radius,
    COUNT(pp.density_g_cm3) AS known_density,
    COUNT(pp.equilibrium_temperature_k)
        AS known_temperature
FROM exoplanets p
LEFT JOIN planet_properties pp
    ON pp.planet_id = p.id;
```

### 33.17 Atmospheric coverage

```sql
SELECT
    COUNT(DISTINCT planet_id)
        AS planets_with_spectra,
    COUNT(*) AS total_spectra
FROM atmospheric_spectra;
```

### 33.18 User analysis history

```sql
SELECT
    id,
    analysis_type,
    algorithm_name,
    status,
    created_at,
    completed_at
FROM analysis_runs
WHERE user_id = :authenticated_user_id
ORDER BY created_at DESC
LIMIT :page_size;
```

The authenticated user ID must come from the server-side authentication context.

### 33.19 Dataset freshness

```sql
SELECT
    s.name,
    MAX(v.retrieved_at) AS latest_valid_snapshot
FROM data_sources s
LEFT JOIN dataset_versions v
    ON v.source_id = s.id
   AND v.validation_status = 'valid'
GROUP BY s.id, s.name;
```

### 33.20 Database size diagnostics

```sql
SELECT
    pg_size_pretty(
        pg_database_size(current_database())
    ) AS database_size;
```

```sql
SELECT
    schemaname,
    relname,
    pg_size_pretty(
        pg_total_relation_size(relid)
    ) AS total_size
FROM pg_catalog.pg_statio_user_tables
ORDER BY pg_total_relation_size(relid) DESC;
```

Implement actual query repositories rather than exposing arbitrary SQL execution endpoints.

---

# PHASE 13 — VIEWS AND ANALYTICAL QUERIES

## 34. Recommended database views

Create views only when they simplify actual application queries.

| View | Purpose |
|---|---|
| v_exoplanet_catalog | Unified catalog summary |
| v_exoplanet_details | Frequently accessed planetary details |
| v_habitability_features | Physical assessment input features |
| v_detection_method_summary | Detection method statistics |
| v_discovery_year_summary | Discovery trends |
| v_atmospheric_coverage | Spectroscopy coverage |
| v_molecular_evidence_summary | Published molecular evidence |
| v_solar_system_summary | Planet and moon summaries |
| v_data_freshness | Source freshness |
| v_catalog_completeness | Missing scientific parameters |

Example:

```sql
CREATE VIEW v_exoplanet_catalog AS
SELECT
    p.id,
    p.canonical_name,
    p.discovery_year,
    p.planet_class,
    pp.mass_earth,
    pp.radius_earth,
    pp.equilibrium_temperature_k,
    op.orbital_period_days
FROM exoplanets p
LEFT JOIN planet_properties pp
    ON pp.planet_id = p.id
LEFT JOIN orbital_parameters op
    ON op.planet_id = p.id;
```

Use materialized views only for expensive and frequently accessed analytical aggregations.

Define a refresh strategy and freshness metadata.

Do not create redundant physical tables for every dashboard chart.

---

# PHASE 14 — DATABASE INDEXING AND PERFORMANCE

## 35. Indexing strategy

Inspect actual query patterns before creating indexes.

Potential indexes:

| Table | Index columns |
|---|---|
| exoplanets | canonical_name |
| exoplanets | discovery_year |
| exoplanets | system_id |
| exoplanets | discovery_method_id |
| stars | canonical_name |
| stars | system_id |
| planet_host_stars | star_id, planet_id |
| planet_detection_methods | method_id, planet_id |
| parameter_measurements | planet_id, parameter_name |
| parameter_measurements | star_id, parameter_name |
| observations | star_id, observation_type |
| observations | planet_id |
| catalog_candidates | source_id, source_candidate_id |
| atmospheric_spectra | planet_id, spectrum_type |
| molecular_evidence | planet_id, molecule_id |
| solar_system_bodies | parent_body_id |
| solar_system_bodies | body_type |
| analysis_runs | user_id, created_at |
| dataset_versions | source_id, retrieved_at |
| external_api_cache | expires_at |
| ephemeris_cache | expires_at |

Example:

```sql
CREATE INDEX ix_exoplanets_discovery_year
ON exoplanets (discovery_year);
```

```sql
CREATE INDEX ix_analysis_runs_user_created
ON analysis_runs (user_id, created_at DESC);
```

Do not create duplicate indexes for primary keys or existing unique constraints.

Avoid indexing every numerical scientific field.

Use GIN, BRIN or partial indexes only where justified by actual query behavior.

## 36. Query performance analysis

Use:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM exoplanets
WHERE id = :planet_id;
```

Run execution analysis only on safe queries in an appropriate environment.

Measure:

- Query execution time.
- Rows scanned.
- Rows returned.
- Index usage.
- Sequential scans.
- Buffer reads.
- Sort operations.
- Join performance.
- ORM query count.
- API response latency.
- Connection usage.

Consider pg_stat_statements where supported.

Avoid unnecessary full-table scans for interactive endpoints.

Prevent ORM N+1 query problems.

Use SQLAlchemy selectinload or appropriate eager-loading strategies.

Avoid loading entire related collections for catalog summary endpoints.

## 37. Connection pooling

Inspect existing SQLAlchemy engine configuration.

Implement:

- Bounded connection pool.
- Connection timeout.
- Connection health checks.
- Transaction management.
- Session lifecycle management.
- Connection recycling where necessary.
- Rollback on failure.

Choose pool sizes based on database connection limits and actual application worker count.

Do not configure large connection pools blindly.

Use asynchronous database access only if it is consistent with the existing backend architecture.

---

# PHASE 15 — STORAGE OPTIMIZATION

## 38. Database size reduction strategy

Optimize the overall project footprint.

Implement:

- Essential-column extraction.
- Normalized stellar relationships.
- Deduplicated scientific references.
- Deduplicated images.
- Content-addressed scientific files.
- Metadata-only observation storage where appropriate.
- Bounded API caches.
- Compressed Parquet analytics datasets.
- Selective observation downloads.
- Version-aware dataset retention.
- Removal of unnecessary generated duplicates after approval.
- Database views instead of duplicated catalogs.

Do not remove original scientific datasets automatically.

Do not sacrifice numerical precision merely to reduce file size.

## 39. Storage planning targets

Use these as initial planning budgets, not measured requirements.

| Category | Suggested initial budget |
|---|---|
| Core PostgreSQL scientific catalog | 20–150 MB |
| Provenance and reference metadata | 5–100 MB |
| Solar system structured data | 1–20 MB |
| Atmospheric metadata and selected spectra | 10–200 MB |
| User data and analysis results | Usage dependent |
| API cache | Configurable bounded size |
| Observation files outside database | 200 MB–2 GB |
| ML datasets outside database | 100 MB–2 GB |
| Images outside database | 50–500 MB |

Measure actual database and file storage before and after implementation.

Do not claim optimization percentages without measurements.

---

# PHASE 16 — DATABASE DEPLOYMENT AND DATA UPLOAD

## 40. Local development

Reuse the existing database environment.

If PostgreSQL is not available locally, provide a documented setup using an appropriate existing installation or optional Docker Compose configuration.

Example environment configuration:

```env
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/hees
DATA_DIR=./data
ASSET_DIR=./assets
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=5
```

These values are examples and must be adapted to the environment.

Never commit real credentials.

## 41. Production deployment

Inspect the existing Render configuration.

Recommended deployment:

```text
React frontend
       ↓
FastAPI backend
       ↓
Managed PostgreSQL database
       ↓
Structured scientific data

FastAPI backend
       ↓
Persistent file storage or object storage
       ↓
FITS, Parquet, images and model artifacts
```

Do not assume the deployment filesystem is persistent.

Inspect the actual hosting plan, storage limitations and database retention policies.

Use the internal database connection URL where supported.

Keep the database private and accessible only to authorized services.

Do not upload large scientific files into the frontend hosting service.

Do not use GitHub as the primary storage location for large datasets.

## 42. Database initialization commands

Implement or document equivalent actual commands.

```bash
alembic current

alembic upgrade head

python scripts/seed_reference_data.py

python scripts/import_catalog.py --dry-run

python scripts/import_catalog.py

python scripts/import_observations.py --metadata-only

python scripts/import_habitability.py

python scripts/import_atmosphere.py

python scripts/import_solar_system.py

python scripts/validate_database.py
```

Provide a unified import command if appropriate:

```bash
python scripts/import_database.py --all
```

Support:

- Dry run.
- Missing-only import.
- Module-specific import.
- Validation-only execution.
- Offline mode.
- Resume.
- Explicit refresh.
- Bounded batch size.
- Source version selection.

Do not run destructive migrations automatically.

Do not import all large datasets during application startup.

---

# PHASE 17 — API AND DATABASE INTEGRATION

## 43. Repository architecture

Implement or reuse repositories equivalent to:

```text
ExoplanetRepository
StarRepository
ObservationRepository
DetectionRepository
HabitabilityRepository
AtmosphereRepository
SolarSystemRepository
ImageRepository
DataSourceRepository
AnalysisRepository
ModelRepository
```

Repositories should handle database access.

Scientific services should handle physical calculations.

API routes should handle validation, authentication and response formatting.

Do not embed complex scientific logic directly in SQLAlchemy models or route handlers.

## 44. Application API mapping

Adapt existing endpoints to use optimized database queries.

| Endpoint example | Database responsibility |
|---|---|
| GET /api/v1/exoplanets | Paginated catalog |
| GET /api/v1/exoplanets/{id} | Planet details |
| GET /api/v1/exoplanets/{id}/stars | Host stars |
| GET /api/v1/exoplanets/{id}/observations | Observation metadata |
| GET /api/v1/exoplanets/{id}/spectra | Atmospheric spectra |
| GET /api/v1/exoplanets/{id}/molecules | Molecular evidence |
| POST /api/v1/detection/analyze | Create analysis and store result |
| POST /api/v1/habitability/assess | Store assessment |
| GET /api/v1/solar-system/bodies | Solar system catalog |
| GET /api/v1/solar-system/bodies/{id} | Body details |
| GET /api/v1/solar-system/bodies/{id}/moons | Child bodies |
| GET /api/v1/solar-system/bodies/{id}/composition | Composition |
| GET /api/v1/solar-system/bodies/{id}/images | Images |
| GET /api/v1/solar-system/bodies/{id}/ephemeris | Cached or live positions |
| GET /api/v1/analytics/discoveries | Discovery trends |
| GET /api/v1/analytics/summary | Catalog statistics |
| GET /api/v1/data/status | Data freshness |
| GET /api/v1/analyses | Authenticated user history |

These are proposed endpoints.

Preserve existing routes and backward compatibility.

## 45. Read and write separation

Public catalog endpoints should primarily perform bounded read operations.

Scientific analysis endpoints may:

1. Validate user inputs.
2. Retrieve relevant catalog data.
3. Create an analysis run.
4. Execute scientific calculations.
5. Store results transactionally.
6. Return structured results.

Long-running analyses should use an appropriate background execution mechanism where already supported or justified.

Do not hold database transactions open during long external API requests or scientific computations.

---

# PHASE 18 — DATABASE SECURITY

## 46. Security requirements

Implement:

- Parameterized SQL.
- SQL injection prevention.
- Least-privilege database roles.
- Secure connection strings.
- TLS where required.
- Authentication and authorization.
- User data ownership checks.
- Restricted administrative operations.
- Connection limits.
- Query timeouts.
- Transaction rollback.
- Safe file references.
- Secret redaction in logs.
- Database backup access controls.

Separate roles where practical:

| Role | Permissions |
|---|---|
| Migration role | Schema changes |
| Ingestion role | Controlled scientific data writes |
| Application role | Required application reads and writes |
| Analytics role | Read-only scientific analytics |
| Administrator | Restricted operational access |

Do not expose unrestricted database query execution through the API.

Do not use a superuser account for routine application operations.

---

# PHASE 19 — MIGRATIONS, BACKUPS AND RECOVERY

## 47. Alembic migration policy

Before creating migrations:

1. Inspect migration history.
2. Compare ORM models with actual database schema.
3. Identify pending migrations.
4. Detect schema drift.
5. Generate an explicit migration plan.

Create incremental migrations.

Do not use SQLAlchemy create_all as a substitute for production migration management.

Do not blindly accept autogenerated migrations.

Review generated operations for data loss.

Use expand-and-contract migrations for incompatible changes where appropriate.

## 48. Backup and recovery

Implement a documented backup strategy.

Example logical backup:

```bash
pg_dump --format=custom \
  --file=hees_backup.dump \
  "$PG_CONNECTION_URI"
```

Use a libpq-compatible PostgreSQL connection URI for PostgreSQL CLI utilities, not a SQLAlchemy-specific driver URL.

Document safe credential handling.

Restore backups into a separate test database first.

Verify:

- Schema recovery.
- Row counts.
- Foreign keys.
- User data.
- Scientific data.
- Migration version.
- File references.

Back up external scientific files and model artifacts separately when they are not reproducible from source.

Do not assume a PostgreSQL backup includes externally stored FITS, Parquet or image files.

---

# PHASE 20 — TESTING AND VALIDATION

## 49. Required database tests

Implement:

- Migration tests.
- Primary key validation.
- Foreign key validation.
- Unique constraint tests.
- Check constraint tests.
- Duplicate ingestion tests.
- Transaction rollback tests.
- Source update tests.
- Null handling tests.
- Scientific unit tests.
- Data provenance tests.
- Entity resolution tests.
- Query correctness tests.
- Pagination tests.
- User ownership tests.
- API cache expiration tests.
- Backup and restore validation.
- PostgreSQL integration tests.

Do not rely exclusively on SQLite tests for PostgreSQL-specific functionality.

## 50. Scientific validation

Verify:

- Planet mass and radius mappings.
- Stellar luminosity conversion.
- Transit-depth unit conversion.
- Correct planet-host relationships.
- Correct planet-moon relationships.
- Correct distinction between measured and derived values.
- Preservation of measurement uncertainty.
- Preservation of published references.
- Correct molecular evidence classifications.
- Correct distinction between solar and sidereal days.
- Correct handling of missing scientific values.

Do not replace unknown scientific measurements with zero.

## 51. Performance validation

Measure before and after:

| Metric | Required result |
|---|---|
| Database size | Actual measured values |
| Total dataset size | Actual measured values |
| Catalog query latency | Measured |
| Planet details latency | Measured |
| Search latency | Measured |
| Analytics query latency | Measured |
| Import duration | Measured |
| Duplicate record count | Measured |
| API response size | Measured |
| Database connection usage | Measured |

Define realistic performance targets after establishing the baseline.

Do not report fabricated benchmark results.

---

# PHASE 21 — DOCUMENTATION AND DELIVERABLES

## 52. Required documentation

Generate:

```text
docs/database/
├── 01_existing_database_audit.md
├── 02_existing_data_mapping.md
├── 03_database_requirements.md
├── 04_database_architecture.md
├── 05_entity_relationship_diagram.md
├── 06_complete_table_dictionary.md
├── 07_source_column_mapping.md
├── 08_data_ingestion_workflow.md
├── 09_sql_query_reference.md
├── 10_indexing_and_optimization.md
├── 11_storage_strategy.md
├── 12_database_deployment.md
├── 13_security_and_permissions.md
├── 14_migrations_and_backup.md
├── 15_testing_and_validation.md
└── 16_final_implementation_report.md
```

Generate machine-readable reports:

```text
reports/database/
├── database_inventory.json
├── table_statistics.json
├── ingestion_summary.json
├── rejected_records_summary.json
├── data_quality_report.json
├── query_benchmarks.json
└── storage_comparison.json
```

Include actual commands, file paths, table names and implementation evidence.

---

# PHASE 22 — EXECUTION ORDER

## 53. Mandatory implementation sequence

Stage A — Audit:

1. Inspect the existing architecture.
2. Inspect the existing database.
3. Inspect the configured data folder.
4. Identify existing table structures.
5. Identify existing data mappings.
6. Identify duplicate and unnecessary data.
7. Measure current storage and query performance.

Stage B — Design:

8. Identify essential application attributes.
9. Define logical database domains.
10. Design normalized relationships.
11. Define scientific measurement provenance.
12. Select database versus external file storage.
13. Produce the actual ER diagram.
14. Prepare migration and ingestion plans.

Stage C — Implementation:

15. Reuse or update SQLAlchemy models.
16. Create reviewed Alembic migrations.
17. Implement source mappings.
18. Implement staging and bulk imports.
19. Load reference data.
20. Load scientific catalogs.
21. Load habitability and atmospheric data.
22. Load solar system data.
23. Integrate image metadata.
24. Integrate ML metadata.
25. Implement indexes and views.

Stage D — Application integration:

26. Implement optimized repositories.
27. Connect existing FastAPI services.
28. Preserve existing API contracts.
29. Optimize frontend database-backed requests.
30. Implement cache and freshness behavior.

Stage E — Validation:

31. Validate database integrity.
32. Execute scientific tests.
33. Execute application integration tests.
34. Benchmark queries.
35. Measure storage optimization.
36. Validate backup and recovery.
37. Generate final documentation.

Request approval before destructive changes, deletion of original datasets, major schema replacement, production database modifications or paid infrastructure changes.

---

# PHASE 23 — DEFINITION OF DONE

## 54. Acceptance criteria

The database implementation is complete when:

- Existing architecture and data configurations have been inspected.
- Existing database structures have been reused where appropriate.
- Essential scientific data has been extracted.
- Unnecessary duplication has been avoided.
- Scientific measurements and uncertainties are preserved.
- Planetary, stellar and satellite relationships are valid.
- Database migrations are version-controlled.
- Imports are reproducible and idempotent.
- Large scientific files are stored efficiently.
- Database queries are parameterized.
- Indexes are justified by actual query patterns.
- All four scientific modules retrieve the required information.
- User analyses and reports remain secure.
- Data provenance and freshness are traceable.
- Existing functionality remains operational.
- Tests have actually been executed.
- Database size and performance have been measured.
- Backup and recovery procedures are documented.
- Remaining limitations are clearly reported.

Begin with the existing database and data folder audit.

Use the already configured data sources and existing processed datasets.

Do not download, duplicate or restructure data unnecessarily.

Implement the smallest scientifically complete and operationally efficient database architecture that supports the existing project.

Do not stop after generating theoretical schema recommendations. Implement and validate the approved non-destructive improvements in the repository.

Clearly distinguish implemented work, unimplemented recommendations and experimental research functionality.