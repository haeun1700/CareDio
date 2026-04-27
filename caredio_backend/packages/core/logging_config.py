# packages/src/core/logging_config.py

import os, sys
import logging
import structlog


def configure_logging() -> None:
    log_level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    log_level = getattr(logging, log_level_name, logging.INFO)
    log_format = os.getenv("LOG_FORMAT", "json").lower()    # dev | json 스위칭

    handler = logging.StreamHandler(sys.stdout)
    if log_format == "dev":
        # 개발모드: 사람이 읽기 좋은 콘솔 렌더러
        formatter = structlog.stdlib.ProcessorFormatter(
            processor=structlog.dev.ConsoleRenderer(),
            foreign_pre_chain=[
                structlog.processors.TimeStamper(fmt="iso", utc=True),
                structlog.stdlib.add_log_level,
            ],
        )
    else:
        # 운영모드: JSON 한 줄
        formatter = structlog.stdlib.ProcessorFormatter(
            processor=structlog.processors.JSONRenderer(),
            foreign_pre_chain=[
                structlog.processors.TimeStamper(fmt="iso", utc=True),    # ts
                structlog.stdlib.add_log_level,    # level
            ],
        )
    handler.setFormatter(formatter)

    # 2) 루트 로거를 위 핸들러 하나만 사용하도록 세팅
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(log_level)

    # 3) structlog 자체 구성
    structlog.configure(
        processors=[
            # structlog 이벤트 공통 필드
            structlog.contextvars.merge_contextvars,
            # structlog.processors.add_logger_name,  # ← 이러면 logger명 출력됨
            structlog.stdlib.add_log_level,    # <-- structlog 로그에도 level 주입
            structlog.processors.TimeStamper(fmt="iso", utc=True), # <-- structlog 로그에도 timestamp 주입
            structlog.processors.EventRenamer("message"),    # event -> message (선택)
            # !!!!! 핵심: ProcessorFormatter에 넘길 수 있게 래핑 (항상 마지막) !!!!!
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
