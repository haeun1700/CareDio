import requests
import hashlib
from datetime import datetime, timezone

# FastAPI 서버 주소
# 수정 후
BASE_URL = "http://localhost:14000/api/v1/session"

def run_test():
    print("=== 1. 테스트용 세션 시작 (/start) ===")
    start_resp = requests.post(f"{BASE_URL}/start", json={
        "patient_id": 1,
        "fs": 250,
        "upload_type": "stream",
        "batch_duration": 300
    })
    
    # 404나 500 에러 대비
    start_resp.raise_for_status() 
    session_id = start_resp.json()["session_id"]
    print(f"세션 생성 완료! session_id: {session_id}\n")

    # 가짜 심전도 CSV 데이터 (바이트 형태)
    dummy_csv_content = b"0.12, 0.34\n0.56, 0.78\n0.90, 1.12"
    
    # 실제 데이터의 진짜 SHA-256 해시 계산
    real_hash = hashlib.sha256(dummy_csv_content).hexdigest()

    # 공통 Form 데이터
    form_data = {
        "session_id": session_id,
        "start_at": datetime.now(timezone.utc).isoformat(),
        "duration": 10
    }

    # ---------------------------------------------------------
    print("=== 2. [성공 케이스] 진짜 해시값 전송 테스트 ===")
    form_data["seq_no"] = 0
    form_data["hash"] = real_hash  # 👈 진짜 해시 입력

    files = {"file": ("0.csv", dummy_csv_content, "text/csv")}
    
    success_resp = requests.post(f"{BASE_URL}/send", data=form_data, files=files)
    
    if success_resp.status_code == 200:
        print(f" 성공! (상태 코드: {success_resp.status_code})")
        print(f"응답: {success_resp.json()}\n")
    else:
        print(f"실패 (상태 코드: {success_resp.status_code}) - {success_resp.text}\n")


    # ---------------------------------------------------------
    print("=== 3. [실패 케이스] 변조된 가짜 해시값 전송 테스트 ===")
    form_data["seq_no"] = 1
    form_data["hash"] = "invalid_fake_hash_1234567890abcdef" # 👈 가짜 해시 입력 (누군가 데이터 변조 시도)

    files = {"file": ("1.csv", dummy_csv_content, "text/csv")}
    
    fail_resp = requests.post(f"{BASE_URL}/send", data=form_data, files=files)
    
    if fail_resp.status_code == 422:
        print(f" (상태 코드: {fail_resp.status_code})")
        print(f"에러 메시지: {fail_resp.json()['detail']}")
    else:
        print(f"예외 처리 실패 (상태 코드: {fail_resp.status_code}) - 무사통과되면 안 됨!\n")

if __name__ == "__main__":
    run_test()