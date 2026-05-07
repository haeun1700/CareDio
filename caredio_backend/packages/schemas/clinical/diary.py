from datetime import datetime

from pydantic import BaseModel, Field


class DiaryMedicineItem(BaseModel):
    medicineDiary_id: int = Field(..., examples=[1])
    medicine_name: str = Field(..., examples=["페니토인"])
    dosage: int | None = Field(None, examples=[3])
    taken_at: datetime = Field(..., examples=["2026-04-22T11:11:11Z"])
    unit: str | None = Field(None, examples=["mg"])


class DiarySeizureItem(BaseModel):
    seizureDiary_id: int = Field(..., examples=[1])
    start_at: datetime = Field(..., examples=["2026-04-25T14:30:00Z"])
    duration_sec: int = Field(..., examples=[120])
    category: str = Field(..., examples=["CONVULSIVE"])
    intensity: str = Field(..., examples=["MODERATE"])
    is_warning: bool = Field(..., examples=[False])
    trigger: str | None = Field(None, examples=["수면 부족"])


class DiarySearchData(BaseModel):
    medicines: list[DiaryMedicineItem]
    seizureDiaries: list[DiarySeizureItem]


class DiarySearchEnvelope(BaseModel):
    status: str = Field("success", examples=["success"])
    message: str = Field("일지 조회 완료", examples=["일지 조회 완료"])
    data: DiarySearchData
