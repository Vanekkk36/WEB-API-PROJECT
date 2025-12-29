from sqlalchemy import Column, Integer, String, Float, DateTime, Index
from sqlalchemy.sql import func
from app.database import Base

class CurrencyRate(Base):
    """Модель для хранения курсов валют"""
    __tablename__ = "currency_rates"
    
    id = Column(Integer, primary_key=True, index=True)
    currency_code = Column(String(3), nullable=False, index=True)  
    rate = Column(Float, nullable=False)  # Курс к USD
    source = Column(String(50), default="exchangerate-api")
    fetched_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Индекс для быстрого поиска последних курсов
    __table_args__ = (
        Index('ix_currency_code_fetched_at', 'currency_code', 'fetched_at'),
    )
    
    def __repr__(self):
        return f"<CurrencyRate {self.currency_code}={self.rate}>"

class TaskLog(Base):
    """Модель для логов фоновых задач"""
    __tablename__ = "task_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    task_name = Column(String(100), nullable=False)
    status = Column(String(20), nullable=False)  
    message = Column(String(500))
    created_at = Column(DateTime(timezone=True), server_default=func.now())