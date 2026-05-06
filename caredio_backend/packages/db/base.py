# packages/db/base.py
# 이 파일을 import 하면 모든 ORM 모델이 Base.metadata 에 등록된다.

from .session import Base
from .models.user import Doctor, Patient
from .models.recording import RecordSession, Batch, Preprocessing, Signal, BatchSignal
from .models.analysis import AIModel, Feature, PredictResult, PredictFeature
from .models.clinical import SeizureDiary, MedicationDiary, HrvBookmark, EmergencyContact
from .models.alert import Alert
from .models.system import Config, Audit, EnumCodeGroup, EnumCodeDetail

__all__ = [
    "Base",
    "Doctor", "Patient",
    "RecordSession", "Batch", "Preprocessing", "Signal", "BatchSignal",
    "AIModel", "Feature", "PredictResult", "PredictFeature",
    "SeizureDiary", "MedicationDiary", "HrvBookmark", "EmergencyContact",
    "Alert",
    "Config", "Audit",
    "EnumCodeGroup", "EnumCodeDetail",
]
