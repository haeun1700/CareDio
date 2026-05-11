# Infra SBOM Index

## 1. 생성 기준

| 항목 | 값 |
|---|---|
| 기준 compose | `infra/docker-compose.yml` |
| 이미지 목록 파일 | `docs/sbom/infra-images.txt` |
| 생성 도구 | Syft 1.44.0 |
| 출력 포맷 | CycloneDX JSON |
| 생성 시각 | 2026-05-11T05:55:29Z UTC |
| 생성 위치 | `docs/sbom/` |

## 2. SBOM 파일 목록

| Docker Image | SBOM File | Format | Tool |
|---|---|---|---|
| `filebrowser/filebrowser:latest` | `filebrowser_filebrowser_latest.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `gcr.io/cadvisor/cadvisor:v0.49.1` | `gcr_io_cadvisor_cadvisor_v0_49_1.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `grafana/grafana:latest` | `grafana_grafana_latest.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `grafana/loki:2.9.8` | `grafana_loki_2_9_8.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `grafana/promtail:2.9.8` | `grafana_promtail_2_9_8.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `itsthenetwork/nfs-server-alpine:latest` | `itsthenetwork_nfs-server-alpine_latest.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `mher/flower:2.0` | `mher_flower_2_0.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `n8nio/n8n:latest` | `n8nio_n8n_latest.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `nginx:stable` | `nginx_stable.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `oceansbio-caredio-api:latest` | `oceansbio-caredio-api_latest.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `oceansbio-caredio-worker:latest` | `oceansbio-caredio-worker_latest.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `oceansbio-jenkins:local` | `oceansbio-jenkins_local.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `oceansbio-postgres:local` | `oceansbio-postgres_local.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `prom/blackbox-exporter:latest` | `prom_blackbox-exporter_latest.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `prom/node-exporter:latest` | `prom_node-exporter_latest.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `prom/prometheus:latest` | `prom_prometheus_latest.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `quay.io/keycloak/keycloak:25.0` | `quay_io_keycloak_keycloak_25_0.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
| `redis:7-alpine` | `redis_7-alpine.cdx.json` | CycloneDX JSON | Syft 1.44.0 |
