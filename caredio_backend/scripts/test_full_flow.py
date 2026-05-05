# scripts/test_full_flow.py

import requests
import hashlib
import time
from pathlib import Path
import json

BASE_URL = "http://localhost:8000/api/v1"
CHUNK_DIR = "testfiles"  # 0.csv ~ 8.csv 있는 폴더

# 1. 세션 시작
resp = requests.post(f"{BASE_URL}/session/start", json={
    "patient_id": 1,
    "fs": 250,
    "upload_type": "stream",
    "batch_duration": 120,
})
print(resp.json())
session_id = resp.json()["session_id"]
print(f"✅ 세션 시작: session_id={session_id}")

# 2. CSV 파일들 순서대로 전송
chunk_files = sorted(
    Path(CHUNK_DIR).glob("*.csv"),
    key=lambda f: int(f.stem)  # 0, 1, 2 순서
)

for seq_no, csv_file in enumerate(chunk_files):
    raw = csv_file.read_bytes()
    hash_value = hashlib.sha256(raw).hexdigest()

    # 1초씩 증가
    seconds = seq_no
    start_at = f"2026-05-04T00:00:{seconds:02d}Z"

    resp = requests.post(
        f"{BASE_URL}/session/send",
        data={
            "session_id": session_id,
            "seq_no": seq_no,
            "start_at": start_at,
            "duration": 1,  # ← 1초
            "hash": hash_value,
        },
        files={"file": (csv_file.name, raw, "text/csv")},
    )
    print(f"  seq_no={seq_no} ({csv_file.name}): {resp.status_code} {resp.json()}")
    time.sleep(0.3)

print(f"\n✅ {len(chunk_files)}개 전송 완료")
print("Celery 분석 대기 중... (15초)")
time.sleep(15)

# 3. 결과 조회
resp = requests.get(f"{BASE_URL}/recordings/{session_id}/result")
print(f"\n결과 조회: {resp.status_code}")
print(json.dumps(resp.json(), indent=2, ensure_ascii=False))