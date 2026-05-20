# Oceansbio Infra SBOM

## 생성 기준

| 항목 | 값 |
|---|---|
| 생성 시각 | `2026-05-17T09:18:02+00:00` |
| 기준 Compose | `/home/ubuntu/oceansbio/infra/docker-compose.yml` |
| Compose SHA-256 | `70a0395c162a7844be70f20effac03c9022b40b4520890f9a5b3303d6b25b6e0` |
| 범위 | Docker Compose 서비스, 이미지, 포트, 볼륨, 네트워크, env 파일/변수명 |
| 제외 | env 값, 인증서/키 원문, 이미지 내부 OS/package 상세 목록 |

## 서비스 구성

| Service | Container | Image | Ports | Expose | Env files | Volumes |
|---|---|---|---|---|---|---|
| `api` | `api` | `oceansbio-caredio-api:latest` | - | `14000` | `infra/env/common.env`<br>`infra/env/api-worker.env`<br>`infra/env/api.env` | `bind:/home/ubuntu/oceansbio/infra/postgres/certs/ca.crt->/etc/ssl/postgres/ca.crt:ro`<br>`volume:nfs_data->/data/ecg-raw` |
| `blackbox-exporter` | `blackbox-exporter` | `prom/blackbox-exporter:v0.28.0` | - | `9115` | - | `bind:/home/ubuntu/oceansbio/infra/monitoring/blackbox.yml->/etc/blackbox/blackbox.yml:ro` |
| `celery-beat` | `celery-beat` | `oceansbio-caredio-worker:latest` | - | - | `infra/env/common.env`<br>`infra/env/api-worker.env` | `bind:/home/ubuntu/oceansbio/infra/postgres/certs/ca.crt->/etc/ssl/postgres/ca.crt:ro`<br>`volume:nfs_data->/data/ecg-raw` |
| `celery-worker` | `celery-worker` | `oceansbio-caredio-worker:latest` | - | - | `infra/env/common.env`<br>`infra/env/api-worker.env`<br>`infra/env/celery-worker.env` | `bind:/home/ubuntu/oceansbio/infra/postgres/certs/ca.crt->/etc/ssl/postgres/ca.crt:ro`<br>`volume:nfs_data->/data/ecg-raw` |
| `filebrowser` | `filebrowser` | `filebrowser/filebrowser:v2.63.2` | - | `14091` | - | `volume:nfs_data->/srv/nfs:ro`<br>`volume:filebrowser_config->/config` |
| `flower` | `flower` | `mher/flower:2.0.1` | - | `14070` | `infra/env/flower.env` | - |
| `grafana` | `grafana` | `grafana/grafana:13.0.1` | - | `14060` | `infra/env/grafana.env` | `volume:grafana_data->/var/lib/grafana`<br>`bind:/home/ubuntu/oceansbio/infra/monitoring/provisioning/datasources->/etc/grafana/provisioning/datasources:ro`<br>`bind:/home/ubuntu/oceansbio/infra/monitoring/provisioning/dashboards->/etc/grafana/provisioning/dashboards:ro`<br>`bind:/home/ubuntu/oceansbio/infra/monitoring/dashboards->/var/lib/grafana/dashboards:ro` |
| `jenkins` | `jenkins` | `oceansbio-jenkins:local` | - | `14050` | - | `volume:jenkins_home->/var/jenkins_home`<br>`bind:/home/ubuntu/oceansbio/apps/src->/home/ubuntu/oceansbio/apps/src`<br>`bind:/var/run/docker.sock->/var/run/docker.sock`<br>`bind:/home/ubuntu/oceansbio/infra->/home/ubuntu/oceansbio/infra:ro`<br>`bind:/home/ubuntu/oceansbio/apps->/home/ubuntu/oceansbio/apps` |
| `keycloak` | `keycloak` | `oceansbio-keycloak:signup-role-listener` | - | `14031` | `infra/env/keycloak.env` | `volume:keycloak_data->/opt/keycloak/data` |
| `loki` | `loki` | `grafana/loki:2.9.8` | - | `3100` | - | `bind:/home/ubuntu/oceansbio/infra/monitoring/loki-config.yml->/etc/loki/config.yml:ro`<br>`volume:loki_data->/loki` |
| `n8n` | `n8n` | `n8nio/n8n:2.17.8` | - | `14080` | `infra/env/n8n.env` | `volume:n8n_data->/home/node/.n8n` |
| `nfs` | `nfs` | `itsthenetwork/nfs-server-alpine:12` | `127.0.0.1:14090:2049/tcp` | - | - | `volume:nfs_data->/nfsshare` |
| `nginx` | `nginx` | `nginx:1.30.0` | `80:80/tcp`<br>`443:443/tcp` | - | - | `bind:/home/ubuntu/oceansbio/infra/nginx/nginx.conf->/etc/nginx/nginx.conf:ro`<br>`bind:/home/ubuntu/oceansbio/infra/nginx/conf.d->/etc/nginx/conf.d:ro`<br>`bind:/home/ubuntu/oceansbio/infra/nginx/snippets->/etc/nginx/snippets:ro`<br>`bind:/home/ubuntu/oceansbio/infra/nginx/includes->/etc/nginx/includes:ro`<br>`bind:/home/ubuntu/oceansbio/infra/nginx/certs->/etc/nginx/certs:ro`<br>`bind:/home/ubuntu/oceansbio/infra/nginx/.htpasswd->/etc/nginx/.htpasswd:ro`<br>`bind:/etc/letsencrypt->/etc/letsencrypt:ro`<br>`bind:/home/ubuntu/oceansbio/infra/nginx/html->/var/www/certbot:ro` |
| `node-exporter` | `node-exporter` | `prom/node-exporter:v1.11.1` | - | `9100` | - | `bind:/->/host:ro` |
| `postgres` | `postgres` | `oceansbio-postgres:local` | `127.0.0.1:14030:14030/tcp` | `14030` | `infra/env/postgres.env` | `volume:postgres_data->/var/lib/postgresql/data`<br>`bind:/home/ubuntu/oceansbio/infra/postgres/certs/ca.crt->/etc/postgres/certs/ca.crt:ro`<br>`bind:/home/ubuntu/oceansbio/infra/postgres/certs/server.crt->/etc/postgres/certs/server.crt:ro`<br>`bind:/home/ubuntu/oceansbio/infra/postgres/certs/server.key->/etc/postgres/certs/server.key:ro` |
| `prometheus` | `prometheus` | `prom/prometheus:v3.11.2` | - | `14061` | - | `bind:/home/ubuntu/oceansbio/infra/monitoring/prometheus.yml->/etc/prometheus/prometheus.yml:ro`<br>`volume:prometheus_data->/prometheus` |
| `promtail` | `promtail` | `grafana/promtail:2.9.8` | - | - | - | `bind:/home/ubuntu/oceansbio/infra/monitoring/promtail-config.yml->/etc/promtail/config.yml:ro`<br>`bind:/var/run/docker.sock->/var/run/docker.sock:ro`<br>`bind:/var/lib/docker/containers->/var/lib/docker/containers:ro`<br>`volume:promtail_positions->/tmp` |
| `redis` | `redis` | `redis:7.4.8-alpine` | - | `14020` | - | `volume:redis_data->/data` |

## 이미지 인벤토리

| Image | Present | Image ID | Created | Size MB | OS/Arch | Repo digests |
|---|---:|---|---|---:|---|---|
| `filebrowser/filebrowser:v2.63.2` | `true` | `4dce87308b9f` | `2026-04-11T06:09:08.07971568Z` | 15.7 | `linux/amd64` | `filebrowser/filebrowser@sha256:4dce87308b9f9cfbcf8d0a284fc9565d2b515530a6bae2d920b388161e093f26` |
| `grafana/grafana:13.0.1` | `true` | `0f86bada30d6` | `2026-04-17T01:19:35.960073948Z` | 330.9 | `linux/amd64` | `grafana/grafana@sha256:0f86bada30d65ef9d0183b90c1e2682ac92d53d95da8bed322b984ea78a4a73a` |
| `grafana/loki:2.9.8` | `true` | `8b5bd7748d0e` | `2024-05-03T07:52:28.971319785Z` | 23.5 | `linux/amd64` | `grafana/loki@sha256:8b5bd7748d0e4da66cd741ac276e485517514af0bea32167e27c0e1a95bcf8aa` |
| `grafana/promtail:2.9.8` | `true` | `45d54f0ebd7a` | `2024-05-03T07:52:15.392482638Z` | 71.9 | `linux/amd64` | `grafana/promtail@sha256:45d54f0ebd7a19acbcd4693a3227d84d27d98abe1dc7ea3068d31d5d02dbe696` |
| `itsthenetwork/nfs-server-alpine:12` | `true` | `7fa99ae65c23` | `2019-05-08T19:04:15.956145113Z` | 7.4 | `linux/amd64` | `itsthenetwork/nfs-server-alpine@sha256:7fa99ae65c23c5af87dd4300e543a86b119ed15ba61422444207efc7abd0ba20` |
| `mher/flower:2.0.1` | `true` | `51c3c3db5be3` | `2023-08-13T14:41:18.274115415Z` | 29.3 | `linux/amd64` | `mher/flower@sha256:51c3c3db5be343e6335e3dbca5348708932bbcca992df6a39f1dad91e3b340df` |
| `n8nio/n8n:2.17.8` | `true` | `a50abe80b18e` | `2026-04-27T09:38:13.119852626Z` | 295.7 | `linux/amd64` | `n8nio/n8n@sha256:a50abe80b18ed7f5a8b253d3870d640c0b6af2d4b55c325b316ed3174a0b705f` |
| `nginx:1.30.0` | `true` | `55d1fb0944aa` | `2026-05-08T19:22:51.400186055Z` | 60.0 | `linux/amd64` | `nginx@sha256:55d1fb0944aafb8534b253e486c6cf57d3e0c785c4f6a7b3e9f02c5a080fb2ce` |
| `oceansbio-caredio-api:latest` | `true` | `c8680d61791f` | `2026-05-17T06:10:28.495916393Z` | 318.5 | `linux/amd64` | `oceansbio-caredio-api@sha256:c8680d61791f0b91d4c7992941305a99cad98bb393963dacec8ff8ab6a18cf12`<br>`oceansbio-caredio-worker@sha256:c8680d61791f0b91d4c7992941305a99cad98bb393963dacec8ff8ab6a18cf12` |
| `oceansbio-caredio-worker:latest` | `true` | `c8680d61791f` | `2026-05-17T06:10:28.495916393Z` | 318.5 | `linux/amd64` | `oceansbio-caredio-api@sha256:c8680d61791f0b91d4c7992941305a99cad98bb393963dacec8ff8ab6a18cf12`<br>`oceansbio-caredio-worker@sha256:c8680d61791f0b91d4c7992941305a99cad98bb393963dacec8ff8ab6a18cf12` |
| `oceansbio-jenkins:local` | `true` | `f8a02a7625cc` | `2026-05-04T07:24:20.31911055Z` | 314.5 | `linux/amd64` | `oceansbio-jenkins@sha256:f8a02a7625cc626af88d41878498c7a20f6243ab716b16c4e2ea0f0d361181db` |
| `oceansbio-keycloak:signup-role-listener` | `true` | `df3d9063b779` | `2026-05-12T08:19:52.778031873Z` | 225.8 | `linux/amd64` | `oceansbio-keycloak@sha256:df3d9063b7798947ef41d4496e3ec8a278c8c1a3d7ceceb06f441edcbb6b21a2` |
| `oceansbio-postgres:local` | `true` | `1e5ba51990e4` | `2026-04-29T05:05:54.016460544Z` | 539.4 | `linux/amd64` | `oceansbio-postgres@sha256:1e5ba51990e44416992bcfe7ba77d489213d49f6fb4ac67231aa9660eb705b7f` |
| `prom/blackbox-exporter:v0.28.0` | `true` | `e753ff9f3fc4` | `2025-12-06T13:27:37.484881828Z` | 16.8 | `linux/amd64` | `prom/blackbox-exporter@sha256:e753ff9f3fc458d02cca5eddab5a77e1c175eee484a8925ac7d524f04366c2fc` |
| `prom/node-exporter:v1.11.1` | `true` | `e9cff4fc67b1` | `2026-04-07T15:51:25.177329481Z` | 12.7 | `linux/amd64` | `prom/node-exporter@sha256:e9cff4fc67b1818f8c97adb115b9f12c9a54b533de86765d4a0effc01b357205` |
| `prom/prometheus:v3.11.2` | `true` | `5550dc63da36` | `2026-04-13T12:34:36.298231524Z` | 145.8 | `linux/amd64` | `prom/prometheus@sha256:5550dc63da361dc30f6fe02ac0e4dfc736ededfef3c8d12a634db04a67824d78` |
| `redis:7.4.8-alpine` | `true` | `7aec734b2bb2` | `2026-04-17T00:21:59.857043829Z` | 16.5 | `linux/amd64` | `redis@sha256:7aec734b2bb298a1d769fd8729f13b8514a41bf90fcdd1f38ec52267fbaa8ee6` |

## Env 파일과 변수명

값은 포함하지 않고 변수명만 기록합니다.

### `infra/env/api-worker.env`

- Example: `infra/env_example/api-worker.env.example`
- Variables: `AWS_ACCESS_KEY_ID`, `AWS_DEFAULT_REGION`, `AWS_SECRET_ACCESS_KEY`, `ECG_MERGE_DIR`, `ECG_PREPROCESS_DIR`, `ECG_SEGMENT_DIR`, `KEYCLOAK_ANDROID_CLIENT_ID`, `KEYCLOAK_AUDIENCE`, `KEYCLOAK_BACKEND_CLIENT_ID`, `KEYCLOAK_BASE_URL`, `KEYCLOAK_ISSUER_URL`, `KEYCLOAK_JWKS_CACHE_TTL_SECONDS`, `KEYCLOAK_JWKS_URL`, `KEYCLOAK_REALM`, `KEYCLOAK_WINDOWS_CLIENT_ID`, `NFS_MOUNT_PATH`, `S3_BUCKET_NAME`, `S3_ENDPOINT_URL`, `S3_PREFIX_MERGED`, `S3_PREFIX_PREPROCESSED`, `S3_PREFIX_RAW`, `S3_REGION`

### `infra/env/api.env`

- Example: `infra/env_example/api.env.example`
- Variables: `ALERT_PAGE_BASE_URL`, `CORS_ALLOWED_ORIGINS`, `SMS_API_KEY`, `SMS_API_SECRET`, `SMS_ENABLED`, `SMS_FROM_NUMBER`, `SMS_PROVIDER`

### `infra/env/celery-worker.env`

- Example: `infra/env_example/celery-worker.env.example`
- Variables: `ALERT_PAGE_BASE_URL`, `SMS_API_KEY`, `SMS_API_SECRET`, `SMS_ENABLED`, `SMS_FROM_NUMBER`, `SMS_PROVIDER`

### `infra/env/common.env`

- Example: `infra/env_example/common.env.example`
- Variables: `APP_DB_NAME`, `APP_ENV`, `AUDIT_DB_NAME`, `CA_CERT_PATH`, `DB_HOST`, `DB_PASSWORD`, `DB_PORT`, `DB_USER`, `LOG_FORMAT`, `PROJECT_NAME`, `PROJECT_VERSION`, `REDIS_CACHE_EXPIRATION_SECONDS`, `REDIS_HOST`, `REDIS_PORT`

### `infra/env/compose.env`

- Example: `infra/env_example/compose.env.example`
- Variables: `API_IMAGE`, `CELERY_WORKER_IMAGE`

### `infra/env/flower.env`

- Example: `infra/env_example/flower.env.example`
- Variables: `CELERY_BROKER_URL`, `FLOWER_BASIC_AUTH`

### `infra/env/grafana.env`

- Example: `infra/env_example/grafana.env.example`
- Variables: `GF_AUTH_ANONYMOUS_ENABLED`, `GF_SECURITY_ADMIN_PASSWORD`, `GF_SECURITY_ADMIN_USER`, `GF_SECURITY_ALLOW_EMBEDDING`, `GF_SECURITY_COOKIE_SAMESITE`, `GF_SECURITY_COOKIE_SECURE`, `GF_SERVER_DOMAIN`, `GF_SERVER_ENFORCE_DOMAIN`, `GF_SERVER_HTTP_PORT`, `GF_SERVER_ROOT_URL`, `GF_USERS_ALLOW_SIGN_UP`, `TZ`

### `infra/env/keycloak.env`

- Example: `infra/env_example/keycloak.env.example`
- Variables: `KEYCLOAK_ADMIN`, `KEYCLOAK_ADMIN_PASSWORD`

### `infra/env/n8n.env`

- Example: `infra/env_example/n8n.env.example`
- Variables: `GENERIC_TIMEZONE`, `N8N_EDITOR_BASE_URL`, `N8N_ENCRYPTION_KEY`, `N8N_HOST`, `N8N_LOG_LEVEL`, `N8N_PORT`, `N8N_PROTOCOL`, `N8N_PROXY_HOPS`, `N8N_PUSH_BACKEND`, `WEBHOOK_URL`

### `infra/env/postgres.env`

- Example: `infra/env_example/postgres.env.example`
- Variables: `ENABLE_PG_TDE`, `PGPORT`, `PGTZ`, `POSTGRES_DB`, `POSTGRES_PASSWORD`, `POSTGRES_USER`, `TZ`

## 산출물

- `INFRA_SBOM_CURRENT.md`: 사람이 읽는 infra SBOM
- `infra-compose-sbom.cdx.json`: CycloneDX 1.6 형식의 infra-level SBOM

