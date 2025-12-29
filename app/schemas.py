from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List

class CurrencyRateBase(BaseModel):
    currency_code: str = Field(..., min_length=3, max_length=3, example="EUR")
    rate: float = Field(..., gt=0, example=0.92)
    source: str = Field(default="exchangerate-api", example="exchangerate-api")

class CurrencyRateCreate(CurrencyRateBase):
    pass

class CurrencyRate(CurrencyRateBase):
    id: int
    fetched_at: datetime
    
    class Config:
        from_attributes = True

class CurrencyRateUpdate(BaseModel):
    rate: float = Field(..., gt=0, example=0.92)
    source: Optional[str] = Field(default="exchangerate-api", example="exchangerate-api")

class DeleteResponse(BaseModel):
    message: str
    deleted_count: Optional[int] = None
    currency_code: Optional[str] = None
    rate: Optional[float] = None
    fetched_at: Optional[datetime] = None

class TaskLogBase(BaseModel):
    task_name: str
    status: str
    message: Optional[str] = None

class TaskLog(TaskLogBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class TaskRunResponse(BaseModel):
    message: str
    task_id: Optional[str] = None

class WebSocketMessage(BaseModel):
    type: str = Field(..., example="rate_update")
    data: dict
    timestamp: datetime = Field(default_factory=datetime.now)

class CurrencyUpdateData(BaseModel):
    currency_code: str
    old_rate: Optional[float] = None
    new_rate: float
    change_percent: Optional[float] = None