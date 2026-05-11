# 서버 SBOM 리스트업 실무 가이드 (OceansBio)

## 1. 목적

이 문서는 OceansBio 서버에서 운영 중인 컨테이너 이미지를 기준으로 SBOM(Software Bill of Materials)을 일관되게 생성/보관하기 위한 실무 절차다.

- 도구: Syft
- 출력 위치: `docs/sbom/`
- 권장 포맷: `cyclonedx-json` (기본), 필요 시 `spdx-json` 병행

## 2. 적용 범위 (현재 compose 기준)

기준 파일: `infra/docker-compose.yml`

현재 서비스 중 SBOM 대상 이미지는 아래와 같다.
중복 이미지는 1회만 생성해도 무방하지만, 감사 추적을 위해 서비스 단위 파일도 허용한다.

- nginx: `nginx:stable`
- api: `${API_IMAGE:-oceansbio-caredio-api:latest}`
- redis: `redis:7-alpine`
- postgres: `oceansbio-postgres:local` (로컬 빌드)
- celery-beat: `${CELERY_WORKER_IMAGE:-oceansbio-caredio-worker:latest}`
- celery-worker: `${CELERY_WORKER_IMAGE:-oceansbio-caredio-worker:latest}`
- keycloak: `quay.io/keycloak/keycloak:25.0`
- nfs: `itsthenetwork/nfs-server-alpine:latest`
- jenkins: `oceansbio-jenkins:local` (로컬 빌드)
- flower: `mher/flower:2.0`
- n8n: `n8nio/n8n:latest`
- filebrowser: `filebrowser/filebrowser:latest`
- grafana: `grafana/grafana:latest`
- prometheus: `prom/prometheus:latest`
- blackbox-exporter: `prom/blackbox-exporter:latest`
- node-exporter: `prom/node-exporter:latest`
- cadvisor: `gcr.io/cadvisor/cadvisor:v0.49.1`
- loki: `grafana/loki:2.9.8`
- promtail: `grafana/promtail:2.9.8`

## 3. 사전 준비

작업 위치:

```bash
cd /home/ubuntu/oceansbio/infra
mkdir -p ../docs/sbom
```

이미지 준비 원칙:

1. 로컬 빌드 이미지(`oceansbio-postgres:local`, `oceansbio-jenkins:local`, 내부 커스텀 앱 이미지)는 SBOM 전에 반드시 빌드 완료
2. 원격 이미지(`nginx:stable` 등)는 pull 상태 점검

예시:

```bash
docker compose build postgres jenkins
# 필요 시
docker compose pull
```

## 4. 방법 A: Syft 로컬 설치 후 실행

### 4.1 설치 (Linux)

```bash
curl -sSfL https://raw.githubusercontent.com/anchore/syft/main/install.sh | sh -s -- -b /usr/local/bin
syft version
```

### 4.2 단일 이미지 SBOM 생성

```bash
syft docker:nginx:stable -o cyclonedx-json=../docs/sbom/nginx_stable.cdx.json
```

### 4.3 다중 이미지 일괄 생성 (실무 권장)

```bash
images=$(docker compose config --images | sort -u)
for img in $images; do
  safe_name=$(echo "$img" | tr '/:.' '___')
  syft "docker:$img" -o cyclonedx-json="../docs/sbom/${safe_name}.cdx.json"
done
```

## 5. 방법 B: Syft 설치 없이 임시 Docker 컨테이너로 실행

서버에 Syft를 설치하지 않고, 공식 Syft 이미지를 1회성으로 실행해 SBOM을 생성한다.

### 5.1 단일 이미지

```bash
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$PWD/../docs/sbom:/out" \
  anchore/syft:latest \
  docker:nginx:stable -o cyclonedx-json=/out/nginx_stable.cdx.json
```

### 5.2 다중 이미지 일괄 생성 (실무 권장)

```bash
images=$(docker compose config --images | sort -u)
for img in $images; do
  safe_name=$(echo "$img" | tr '/:.' '___')
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$PWD/../docs/sbom:/out" \
    anchore/syft:latest \
    "docker:$img" -o "cyclonedx-json=/out/${safe_name}.cdx.json"
done
```

## 6. 결과물 네이밍/보관 기준

권장 네이밍:

- 이미지명 구분자 변환: `/`, `:`, `.` -> `_`
- 예: `prom/prometheus:latest` -> `prom_prometheus_latest.cdx.json`

권장 보관 정책:

1. 최소 월 1회 정기 생성
2. 이미지 태그 변경/배포 전후 추가 생성
3. `docs/sbom/`에 산출물 커밋 시 생성일 메타 파일 동시 관리

메타 파일 예시 (`docs/sbom/SBOM_INDEX.md`):

- 생성일(UTC)
- 대상 이미지 목록
- 생성 도구/버전 (`syft version`)
- 생성 옵션 (`cyclonedx-json`, `spdx-json`)

## 7. 검증 체크리스트 (실무)

1. `docker compose config --images | sort -u` 결과와 SBOM 파일 개수가 일치하는지 확인
2. 로컬 빌드 이미지(`*:local`) 누락 여부 확인
3. 최근 배포에 사용된 태그와 SBOM 파일명의 태그가 일치하는지 확인
4. 장애 대응용으로 이전 버전 SBOM도 보관되는지 확인

검증 커맨드 예시:

```bash
expected=$(docker compose config --images | sort -u | wc -l)
actual=$(find ../docs/sbom -maxdepth 1 -name '*.cdx.json' | wc -l)
echo "expected=$expected, actual=$actual"
```

## 8. 운영 권장안 (요약)

- 기본 운영: 방법 B(임시 Docker Syft) 사용
- CI/CD 또는 보안 스캔 자동화 단계: 방법 A(로컬 설치 또는 빌드 에이전트 설치) 사용
- 산출물 포맷: CycloneDX JSON 기본, 외부 감사 요구 시 SPDX JSON 병행

---

이 가이드는 현재 `infra/docker-compose.yml` 기준으로 작성되었으며,
서비스/이미지 태그 변경 시 동일 절차로 갱신한다.
