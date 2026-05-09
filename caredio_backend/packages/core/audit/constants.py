# packages/core/constants.py

class AuditResult:
    SUCCESS = "success"
    FAILED = "failed"


class AuditAction:
    SESSION_START = "session_start"
    SIGNAL_SEND = "signal_send"
    SESSION_FINISH = "session_finish"
    SESSION_ACTIVE_GET = "session_active_get"

    RESULT_LIST = "result_list"
    RESULT_DETAIL = "result_detail"

    WS_SESSION_CONNECT = "ws_session_connect"
    WS_PATIENT_CONNECT = "ws_patient_connect"


class AuditMessage:
    API_SESSION_START = "api_session_start"
    API_SIGNAL_SEND = "api_signal_send"
    API_SESSION_FINISH = "api_session_finish"
    API_SESSION_ACTIVE = "api_session_active"

    API_RESULT_LIST = "api_result_list"
    API_RESULT_DETAIL = "api_result_detail"
