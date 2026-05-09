import os
import sys
import time
import logging
import structlog
from logging.handlers import TimedRotatingFileHandler


class DailyFileHandler(TimedRotatingFileHandler):
    def __init__(self, log_dir: str, **kwargs):
        self.log_dir = log_dir
        filename = self._dated_filename()
        super().__init__(filename=filename, **kwargs)

    def _dated_filename(self) -> str:
        from packages.core.audit.log_helper import get_today_log_filename
        return os.path.join(self.log_dir, get_today_log_filename())

    def doRollover(self):
        if self.stream:
            self.stream.close()
            self.stream = None

        self.baseFilename = self._dated_filename()
        self.stream = self._open()

        self.rolloverAt = self.computeRollover(int(time.time()))


def configure_logging() -> None:
    # ── 환경변수 읽기 ──────────────────────────────────────────────────────────
    log_level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    log_level = getattr(logging, log_level_name, logging.INFO)

    log_format = os.getenv("LOG_FORMAT", "json").lower()

    common_pre_chain = [
        structlog.processors.TimeStamper(fmt="%Y-%m-%dT%H:%M:%S.%fZ", utc=True),
        structlog.stdlib.add_log_level,
    ]

    # ── 콘솔 핸들러 ──────────────────────────────────────────────────────────
    console_handler = logging.StreamHandler(sys.stdout)

    if log_format == "dev":
        console_formatter = structlog.stdlib.ProcessorFormatter(
            processor=structlog.dev.ConsoleRenderer(),
            foreign_pre_chain=common_pre_chain,
        )
    else:
        console_formatter = structlog.stdlib.ProcessorFormatter(
            processor=structlog.processors.JSONRenderer(),
            foreign_pre_chain=common_pre_chain,
        )
    console_handler.setFormatter(console_formatter)

    # ── 파일 핸들러 ───────────────────────────────────────────────────────────
    log_dir = os.getenv("ACCESS_LOG_DIR", "./storage/log/access")
    os.makedirs(log_dir, exist_ok=True)

    file_handler = DailyFileHandler(
        log_dir=log_dir,
        when="midnight",
        interval=1,
        backupCount=0,
        encoding="utf-8",
        utc=True,
    )

    # 파일은 항상 JSON으로 저장
    file_formatter = structlog.stdlib.ProcessorFormatter(
        processor=structlog.processors.JSONRenderer(),
        foreign_pre_chain=common_pre_chain,
    )
    file_handler.setFormatter(file_formatter)
    file_handler.setLevel(logging.INFO)

    # ── 루트 로거에 두 핸들러 등록 ───────────────────────────────────────────
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(console_handler)
    root.addHandler(file_handler)
    root.setLevel(log_level)

    # ── structlog 구성 ────────────────────────────────────────────────────────
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="%Y-%m-%dT%H:%M:%S.%fZ", utc=True),
            structlog.processors.EventRenamer("message"),
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    