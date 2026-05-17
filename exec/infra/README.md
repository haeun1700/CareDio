# OceansBio 포팅 문서

이 폴더는 포팅 제출용 문서만 포함합니다. 소스 코드는 포함하지 않습니다.

서버 운영 파일과 설치 스크립트, Docker image tar 파일은 Google Drive 포팅 패키지에 별도로 포함되어 있습니다.

- https://drive.google.com/drive/folders/1xtMhx5jPX7iMqdqFix7-zp1JAtk8rgI9?usp=sharing

## 문서 목록

- `1_빌드_및_배포_문서.md`
  - GitLab clone 이후 빌드/배포 절차
  - JVM, 웹서버, WAS/런타임, DB, Docker 이미지 버전
  - 환경변수 파일 구조
  - 배포 특이사항
  - DB 접속/ERD 관련 파일 목록

- `2_외부_서비스_정보.md`
  - S3, SMS, 인증, 도메인, 인증서, 모니터링 등 외부 서비스 정리
  - 가입/발급/설정이 필요한 항목

- `jenkins_pipeline.groovy`
  - Jenkins pipeline script 전문

- `3_포팅_실행_매뉴얼.md`
  - 새 서버/WSL 설치 순서
  - Docker image load, env 설정, DNS/인증서, 검증 및 장애 대응

## 작성 원칙

- 비밀번호, Access Key, Secret Key, 토큰 원문은 문서에 적지 않습니다.
- 실제 값이 필요한 항목은 env 파일명과 변수명으로 참조합니다.
