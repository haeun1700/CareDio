# SBOM Report

## 1. 문서 목적

본 문서는 OceansBio ECG 분석 솔루션 MVP의 소프트웨어 구성요소를 식별하고,
Docker 이미지 및 주요 오픈소스 의존성의 추적성을 확보하기 위한 SBOM(Software Bill of Materials) 산출물이다.

본 프로젝트에서는 SBOM을 통해 다음 사항을 관리한다.

- 배포 환경에 포함된 Docker 이미지 식별
- API 서버 및 AI Worker 의존성 추적
- 오픈소스 구성요소의 버전 및 출처 확인
- 향후 취약점 스캔 및 라이선스 검토의 기준 자료 확보

## 2. 작성 범위

본 문서는 서버 및 인프라 배포 구성요소를 1차 범위로 한다.

### 2.1 Backend / AI

- FastAPI API Server
- Celery Worker / Beat

### 2.2 Infra Runtime

- Nginx
- PostgreSQL
- Redis
- Keycloak
- NFS Server

### 2.3 Observability

- Grafana
- Prometheus
- Blackbox Exporter
- Node Exporter
- cAdvisor
- Loki
- Promtail

### 2.4 Admin / DevOps

다음 구성요소는 CI/CD, 모니터링, 자동화, 파일 관리 등 운영 보조 목적의 Admin / DevOps 도구로,
SBOM 범위에는 포함한다. 다만 ECG 분석 서비스의 필수 런타임 구성요소로 분류하지 않는다.

- Jenkins: CI/CD 운영 도구. SBOM 범위에 포함
- Flower: Celery 모니터링 도구. 필수 런타임 구성요소에서는 제외
- n8n: 운영 자동화 도구. 필수 런타임 구성요소에서는 제외
- Filebrowser: 파일 관리 보조 도구. 필수 런타임 구성요소에서는 제외

## 3. 생성 기준

| 항목 | 내용 |
|---|---|
| 기준 compose | `infra/docker-compose.yml` |
| 이미지 목록 | `docs/sbom/infra-images.txt` |
| 생성 도구 | Syft |
| 도구 버전 | `docs/sbom/syft-version.txt` 참조 |
| 출력 포맷 | CycloneDX JSON |
| 출력 위치 | `docs/sbom/` |
| 인덱스 문서 | `docs/sbom/SBOM_INDEX.md` |

## 4. 생성 산출물

| 산출물 | 설명 |
|---|---|
| `docs/sbom/infra-images.txt` | Docker Compose 기준 SBOM 대상 이미지 목록 |
| `docs/sbom/syft-version.txt` | SBOM 생성에 사용한 Syft 버전 정보 |
| `docs/sbom/SBOM_INDEX.md` | 이미지와 SBOM JSON 파일의 매핑 목록 |
| `docs/sbom/*.cdx.json` | 이미지별 CycloneDX JSON SBOM 원본 |
| `docs/sbom/server-sbom-listing-practice.md` | 서버 SBOM 생성 절차서 |

## 5. Backend 상세 SBOM 및 보안 점검

Backend API Server와 Celery Worker의 상세 SBOM, Python dependency 취약점 스캔,
라이선스 검토 결과는 Backend 문서에서 별도 관리한다.

| 산출물 | 위치 | 설명 |
|---|---|---|
| Backend SBOM Report | `caredio_backend/docs/sbom-fastapi.md` | API / Worker 의존성, 취약점, 라이선스 상세 요약 |
| API Server SBOM | `caredio_backend/docs/sbom-fastapi-api.cdx.json` | FastAPI API 서버 CycloneDX SBOM |
| Worker SBOM | `caredio_backend/docs/sbom-fastapi-worker.cdx.json` | Celery Worker CycloneDX SBOM |
| Python 취약점 스캔 | `caredio_backend/docs/pip-audit-api.json`, `caredio_backend/docs/pip-audit-worker.json` | pip-audit 결과 |
| 라이선스 검토 | `caredio_backend/docs/licenses-api.json`, `caredio_backend/docs/licenses-worker.json` | pip-licenses 결과 |
| 컨테이너 취약점 스캔 | `caredio_backend/docs/grype-*.json` | grype 기반 일부 이미지 취약점 스캔 결과 |

단, Backend 문서의 grype 결과는 Backend 작업 당시의 기준 이미지에 대한 취약점 스캔 결과이며,
현재 Infra SBOM의 전체 Docker 이미지 목록과는 범위가 다를 수 있다.

## 6. SBOM과 취약점 스캔의 구분

SBOM은 소프트웨어 구성요소 목록이며, 취약점 스캔 결과와는 구분하여 관리한다.

| 구분 | 설명 |
|---|---|
| SBOM | 구성요소, 버전, 식별자, 의존성 정보 |
| 취약점 스캔 | 구성요소의 CVE 및 보안 리스크 확인 |
| 라이선스 검토 | 오픈소스 라이선스 조건 확인 |

본 문서의 1차 목적은 SBOM 리스트업이며, 취약점 스캔 결과는 별도 보안 점검 자료로 관리한다.

## 7. 한계 및 보완 사항

- SBOM은 생성 시점 기준의 구성요소 목록이다.
- `latest` 태그 이미지는 동일 태그라도 시간이 지나면 이미지 내용이 변경될 수 있다.
- 운영 배포에서는 명시 버전 또는 image digest pinning을 권장한다.
- Dockerfile, docker-compose.yml, requirements 파일, 이미지 태그 변경 시 SBOM을 재생성해야 한다.
- Flutter Client SBOM은 별도 산출물로 관리한다.

## 8. 재생성 정책

다음 상황에서는 SBOM을 재생성한다.

- Docker 이미지 태그 변경
- Dockerfile 변경
- docker-compose.yml 변경
- Backend / Worker requirements 변경
- 주요 배포 전후
- 보안 점검 또는 제출 산출물 갱신 시점

## 9. 재생성 명령어

```bash
cd /home/ubuntu/oceansbio/infra

mkdir -p ../docs/sbom

docker compose config --images | sort -u | tee ../docs/sbom/infra-images.txt

docker run --rm anchore/syft:latest version | tee ../docs/sbom/syft-version.txt

while read -r img; do
  safe_name=$(echo "$img" | tr '/:.' '___')
  echo "==> generating SBOM: $img -> ${safe_name}.cdx.json"

  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$PWD/../docs/sbom:/out" \
    anchore/syft:latest \
    "docker:$img" \
    -o "cyclonedx-json=/out/${safe_name}.cdx.json"
done < ../docs/sbom/infra-images.txt
