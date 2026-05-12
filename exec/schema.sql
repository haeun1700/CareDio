-- ──────────────────────────────────────────────────────────────
-- Caredio Schema
-- ──────────────────────────────────────────────────────────────

-- ──────────────────────────────────────────────────────────────
-- User
-- ──────────────────────────────────────────────────────────────

CREATE TABLE doctor (
    id           SERIAL PRIMARY KEY,
    name         VARCHAR(50)  NOT NULL,
    keycloak_id  VARCHAR(36)  NOT NULL,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ,
    deleted_at   TIMESTAMPTZ
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_doctor_keycloak_id
ON public.doctor (keycloak_id);

CREATE TABLE patient (
    id            SERIAL PRIMARY KEY,
    doctor_id     INTEGER      REFERENCES doctor(id),
    name          VARCHAR(50)  NOT NULL,
    phone_number  VARCHAR(50),
    keycloak_id   VARCHAR(36)  NOT NULL UNIQUE,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ,
    deleted_at    TIMESTAMPTZ
);


-- ──────────────────────────────────────────────────────────────
-- Recording
-- ──────────────────────────────────────────────────────────────

CREATE TABLE session (
    id           SERIAL PRIMARY KEY,
    patient_id   INTEGER      NOT NULL REFERENCES patient(id),
    start_at     TIMESTAMPTZ,
    end_at       TIMESTAMPTZ,
    upload_type  VARCHAR(50)  DEFAULT 'stream',
    fs           INTEGER,
    final_seq_no INTEGER,
    file_path    VARCHAR(200) NOT NULL DEFAULT '',
    status       VARCHAR(50)  NOT NULL DEFAULT 'RECORDING',
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE batch (
    id             SERIAL PRIMARY KEY,
    session_id     INTEGER     NOT NULL REFERENCES session(id),
    batch_duration INTEGER     NOT NULL,
    created_at     TIMESTAMPTZ
);

CREATE INDEX ix_batch_session_id ON batch(session_id);

CREATE TABLE preprocessing (
    id                  INTEGER     PRIMARY KEY REFERENCES batch(id),
    processing_duration FLOAT,
    measured_at         TIMESTAMPTZ,
    hash                TEXT        NOT NULL DEFAULT '',
    file_path           TEXT        NOT NULL DEFAULT '',
    status              VARCHAR(50) DEFAULT 'WAITING',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- signal: 원본 신호 1건. session 과는 1:N (signal.session_id 로 직접 참조).
-- batch 와는 batch_signal junction 으로 M:N 매핑(슬라이딩 윈도우, 워커가 채움).
CREATE TABLE signal (
    id         SERIAL PRIMARY KEY,
    session_id INTEGER     NOT NULL REFERENCES session(id),
    seq_no     INTEGER     NOT NULL,
    start_at   TIMESTAMPTZ,
    end_at     TIMESTAMPTZ,
    duration   INTEGER     NOT NULL,
    file_path  TEXT,
    hash       TEXT,
    status     VARCHAR(50) DEFAULT 'WAITING',
    send_at    TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_signal_session_seq ON signal(session_id, seq_no);

-- batch_signal: batch ↔ signal 다대다 junction.
-- 한 signal 이 여러 window(batch) 에 속할 수 있고, batch 내부 순서는 seq_no 로 유지.
CREATE TABLE batch_signal (
    signal_id  INTEGER     NOT NULL REFERENCES signal(id),
    batch_id   INTEGER     NOT NULL REFERENCES batch(id),
    seq_no     INTEGER     NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (signal_id, batch_id),
    CONSTRAINT uq_batch_signal_batch_seq UNIQUE (batch_id, seq_no)
);

CREATE INDEX ix_batch_signal_batch_seq ON batch_signal(batch_id, seq_no);


-- ──────────────────────────────────────────────────────────────
-- Analysis
-- ──────────────────────────────────────────────────────────────

CREATE TABLE model (
    id              SERIAL PRIMARY KEY,
    model_name      VARCHAR(100),
    model_version   VARCHAR(10),
    system_name     VARCHAR(100),
    system_version  VARCHAR(10),
    indication      VARCHAR(100),
    description     VARCHAR(500),
    limitation      VARCHAR(500),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE feature (
    id         INTEGER     PRIMARY KEY REFERENCES batch(id),
    features   JSONB       NOT NULL,
    status     VARCHAR(50) NOT NULL DEFAULT 'QUEUED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE predict_result (
    id                  SERIAL PRIMARY KEY,
    session_id          INTEGER     NOT NULL REFERENCES session(id),
    model_id            INTEGER     NOT NULL REFERENCES model(id),
    score               FLOAT,
    processing_duration FLOAT,
    status              VARCHAR(50),
    measured_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE predict_feature (
    predict_result_id  INTEGER     NOT NULL REFERENCES predict_result(id),
    feature_id         INTEGER     NOT NULL REFERENCES feature(id),
    feature_seq_no     INTEGER     NOT NULL,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (predict_result_id, feature_id)
);


-- ──────────────────────────────────────────────────────────────
-- Alert
-- ──────────────────────────────────────────────────────────────

CREATE TABLE alert (
    id           SERIAL PRIMARY KEY,
    doctor_id    INTEGER      NOT NULL REFERENCES doctor(id),
    patient_id   INTEGER      NOT NULL REFERENCES patient(id),
    alert_type   VARCHAR(50)  NOT NULL,
    alert_level  VARCHAR(50),
    title        VARCHAR(50),
    message      VARCHAR(200) NOT NULL,
    triggered_at TIMESTAMPTZ,
    read_at      TIMESTAMPTZ,
    status       VARCHAR(50)  NOT NULL DEFAULT 'CREATED',
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    deleted_at   TIMESTAMPTZ
);


-- ──────────────────────────────────────────────────────────────
-- Clinical
-- ──────────────────────────────────────────────────────────────

CREATE TABLE seizure_diary (
    id           SERIAL PRIMARY KEY,
    patient_id   INTEGER      NOT NULL REFERENCES patient(id),
    content      VARCHAR(1000),
    start_at     TIMESTAMPTZ  NOT NULL,
    duration_sec INTEGER      NOT NULL,
    category     VARCHAR(50)  NOT NULL,
    type         VARCHAR(50)  NOT NULL,
    intensity    VARCHAR(50)  NOT NULL,
    trigger      VARCHAR(150),
    note         VARCHAR(1000),
    location     VARCHAR(200),
    is_warning   BOOLEAN      NOT NULL,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    deleted_at   TIMESTAMPTZ
);

CREATE TABLE medication_diary (
    id            SERIAL PRIMARY KEY,
    patient_id    INTEGER      NOT NULL REFERENCES patient(id),
    medicine_name VARCHAR(100) NOT NULL,
    dosage        INTEGER,
    taken_at      TIMESTAMPTZ  NOT NULL,
    unit          VARCHAR(10),
    note          TEXT,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ,
    deleted_at    TIMESTAMPTZ
);

CREATE TABLE hrv_bookmark (
    id         SERIAL PRIMARY KEY,
    doctor_id  INTEGER      NOT NULL REFERENCES doctor(id),
    session_id INTEGER      NOT NULL REFERENCES session(id),
    start_at   TIMESTAMPTZ  NOT NULL,
    end_at     TIMESTAMPTZ  NOT NULL,
    note       VARCHAR(1000),
    created_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE emergency_contact (
    id            SERIAL PRIMARY KEY,
    patient_id    INTEGER     NOT NULL REFERENCES patient(id),
    phone_number  VARCHAR(20),
    relationship  VARCHAR(50),
    contact_name  VARCHAR(100),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- ──────────────────────────────────────────────────────────────
-- System
-- ──────────────────────────────────────────────────────────────

CREATE TABLE enum_code_group (
    group_code VARCHAR(50)  PRIMARY KEY,
    group_name VARCHAR(100) NOT NULL,
    is_use     BOOLEAN      NOT NULL DEFAULT TRUE
);

CREATE TABLE enum_code_detail (
    group_code        VARCHAR(50) REFERENCES enum_code_group(group_code),
    group_code_detail VARCHAR(50),
    code_name         VARCHAR(100) NOT NULL,
    PRIMARY KEY (group_code, group_code_detail)
);

CREATE TABLE config (
    id                      SERIAL PRIMARY KEY,
    model_id                INTEGER     NOT NULL REFERENCES model(id),
    redis_signals_max_count INTEGER,
    redis_features_max_count INTEGER,
    soft_time_limit_sec     INTEGER     NOT NULL,
    created_at              TIMESTAMPTZ
);

CREATE TABLE audit (
    id              INT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    keycloak_id     VARCHAR(36),
    task_id         TEXT        NOT NULL,
    session_id      INTEGER     REFERENCES session(id),
    request_id      TEXT,
    task_name       VARCHAR(100) NOT NULL,
    service_name    VARCHAR(50)  NOT NULL,
    result          VARCHAR(20)  NOT NULL,
    content         JSONB,
    access_log_path TEXT,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    completed_at    TIMESTAMPTZ,
    CONSTRAINT chk_audit_result CHECK (result IN ('success', 'failed'))
);


-- stored procedure
CREATE OR REPLACE PROCEDURE create_window_result(
      p_session_id      INT,
      p_newest_batch_id INT,
      p_window_size     INT DEFAULT 12
  )
  LANGUAGE plpgsql AS $$
  BEGIN
      INSERT INTO preprocessing (id, status, hash, file_path, created_at)
      VALUES (p_newest_batch_id, 'WAITING', '', '', NOW());

      INSERT INTO batch_signal (signal_id, batch_id, seq_no, created_at)
      SELECT s.id, p_newest_batch_id, s.seq_no, NOW()
      FROM (
          SELECT id, seq_no
          FROM signal
          WHERE session_id = p_session_id
            AND status = 'QUEUED'
          ORDER BY seq_no DESC
          LIMIT p_window_size
      ) s;
  END;
  $$;