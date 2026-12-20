# 05 — Actual Entity Relationship Diagram

Represents the implemented **28 tables and 7 SQL views** at Alembic revision `a7d3e9f2c1b4`.

```mermaid
erDiagram
    users ||--o{ analysis_runs : creates
    users ||--o{ saved_targets : saves
    users ||--o{ comments : posts
    users ||--o{ alerts : configures
    users ||--o{ activity_logs : logs
    users ||--o{ workspaces : owns

    analysis_runs ||--o{ model_runs : records
    planets ||--o{ observations : observed_in
    planets ||--o{ saved_targets : bookmarked
    planets }o--|| stars : "host_star (logical)"
    planets ||--o{ atmospheric_spectra : "planet_name (logical)"
    planets ||--o{ molecular_evidence : "planet_name (logical)"
    planets ||--o{ object_aliases : "canonical_name (logical)"

    data_sources ||--o{ dataset_versions : versions
    data_sources ||--o{ ingestion_runs : tracks
    ingestion_runs ||--o{ data_quality_results : validates

    solar_system_bodies ||--o{ solar_system_bodies : "parent_body_id (moons)"
    solar_system_bodies ||--o{ image_assets : "object_name (logical)"

    ml_datasets }o..o{ model_versions : "dataset_version_label"
```

## Table Domains (28 Tables)

| Domain | Tables |
|---|---|
| Core / Users | `users`, `workspaces`, `activity_logs`, `alerts`, `comments`, `saved_targets` |
| Catalog | `planets` (6,505), `stars` (5,350), `object_aliases` (42,541) |
| Detection | `detection_methods` (6), `tess_candidates` (8,183), `observations` (7), `analysis_runs` (73), `model_runs` (12), `active_learning_queue` |
| Atmosphere | `molecules` (11), `atmospheric_spectra` (1,495), `molecular_evidence` (6) |
| Solar System | `solar_system_bodies` (25) |
| Assets | `image_assets` (3) |
| Provenance | `data_sources` (17), `dataset_versions` (12), `ingestion_runs` (6), `data_quality_results` (6), `alembic_version` (1) |
| ML & Cache | `ml_datasets` (3), `model_versions` (10), `external_cache` |
