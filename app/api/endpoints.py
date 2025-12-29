from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func, delete
from datetime import datetime, timedelta
from typing import List, Optional
from app.database import get_db
from app import schemas, models
from app.services.background_task import run_task_manually

router = APIRouter()

@router.get("/rates/", response_model=List[schemas.CurrencyRate])
async def get_rates(
    skip: int = 0,
    limit: int = 100,
    currency_code: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Получение списка курсов валют"""
    try:
        query = select(models.CurrencyRate)
        
        if currency_code:
            query = query.where(models.CurrencyRate.currency_code == currency_code.upper())
        
        query = query.order_by(desc(models.CurrencyRate.fetched_at)).offset(skip).limit(limit)
        
        result = await db.execute(query)
        rates = result.scalars().all()
        
        return rates
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/rates/latest/", response_model=List[schemas.CurrencyRate])
async def get_latest_rates(
    db: AsyncSession = Depends(get_db)
):
    """Получение последних курсов для каждой валюты"""
    try:
        # Подзапрос для получения последней даты для каждой валюты
        subquery = (
            select(
                models.CurrencyRate.currency_code,
                func.max(models.CurrencyRate.fetched_at).label("max_date")
            )
            .group_by(models.CurrencyRate.currency_code)
            .subquery()
        )
        
        # Основной запрос для получения записей с последней датой
        query = (
            select(models.CurrencyRate)
            .join(
                subquery,
                (models.CurrencyRate.currency_code == subquery.c.currency_code) &
                (models.CurrencyRate.fetched_at == subquery.c.max_date)
            )
            .order_by(models.CurrencyRate.currency_code)
        )
        
        result = await db.execute(query)
        rates = result.scalars().all()
        
        return rates
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/rates/{currency_code}/history/", response_model=List[schemas.CurrencyRate])
async def get_currency_history(
    currency_code: str,
    hours: int = Query(24, ge=1, le=168, description="Количество часов истории"),
    db: AsyncSession = Depends(get_db)
):
    """Получение истории курса конкретной валюты"""
    try:
        time_threshold = datetime.now() - timedelta(hours=hours)
        
        query = (
            select(models.CurrencyRate)
            .where(
                (models.CurrencyRate.currency_code == currency_code.upper()) &
                (models.CurrencyRate.fetched_at >= time_threshold)
            )
            .order_by(models.CurrencyRate.fetched_at.desc())
        )
        
        result = await db.execute(query)
        rates = result.scalars().all()
        
        if not rates:
            raise HTTPException(
                status_code=404,
                detail=f"Нет данных для валюты {currency_code} за последние {hours} часов"
            )
        
        return rates
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/rates/", response_model=schemas.CurrencyRate)
async def create_rate(
    rate: schemas.CurrencyRateCreate,
    db: AsyncSession = Depends(get_db)
):
    """Создание нового курса валюты (для тестирования)"""
    try:
        db_rate = models.CurrencyRate(**rate.model_dump())
        db.add(db_rate)
        await db.commit()
        await db.refresh(db_rate)
        return db_rate
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/rates/{currency_code}/", response_model=schemas.CurrencyRate)
async def update_rate(
    currency_code: str,
    rate_update: schemas.CurrencyRateCreate,
    db: AsyncSession = Depends(get_db)
):
    """Обновление курса валюты"""
    try:
        # Получаем последний курс для этой валюты
        query = (
            select(models.CurrencyRate)
            .where(models.CurrencyRate.currency_code == currency_code.upper())
            .order_by(desc(models.CurrencyRate.fetched_at))
            .limit(1)
        )
        
        result = await db.execute(query)
        existing_rate = result.scalar_one_or_none()
        
        if not existing_rate:
            raise HTTPException(
                status_code=404,
                detail=f"Курс для валюты {currency_code} не найден"
            )
        
        # Обновляем курс
        existing_rate.rate = rate_update.rate
        existing_rate.source = rate_update.source
        existing_rate.fetched_at = datetime.now()
        
        await db.commit()
        await db.refresh(existing_rate)
        
        return existing_rate
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/rates/{currency_code}/")
async def delete_currency_rates(
    currency_code: str,
    hours: Optional[int] = Query(None, ge=1, description="Удалить курсы за последние N часов"),
    db: AsyncSession = Depends(get_db)
):
    """Удаление курсов валюты"""
    try:
        query = delete(models.CurrencyRate).where(
            models.CurrencyRate.currency_code == currency_code.upper()
        )
        
        # Если указано количество часов, удаляем только за этот период
        if hours:
            time_threshold = datetime.now() - timedelta(hours=hours)
            query = query.where(models.CurrencyRate.fetched_at >= time_threshold)
        
        result = await db.execute(query)
        deleted_count = result.rowcount
        
        if deleted_count == 0:
            raise HTTPException(
                status_code=404,
                detail=f"Курсы для валюты {currency_code} не найдены"
            )
        
        await db.commit()
        
        return {
            "message": f"Удалено {deleted_count} записей для валюты {currency_code}",
            "deleted_count": deleted_count
        }
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/rates/id/{rate_id}/")
async def delete_rate_by_id(
    rate_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Удаление конкретного курса по ID"""
    try:
        query = select(models.CurrencyRate).where(models.CurrencyRate.id == rate_id)
        result = await db.execute(query)
        rate = result.scalar_one_or_none()
        
        if not rate:
            raise HTTPException(
                status_code=404,
                detail=f"Курс с ID {rate_id} не найден"
            )
        
        await db.delete(rate)
        await db.commit()
        
        return {
            "message": f"Курс {rate.currency_code} удален",
            "currency_code": rate.currency_code,
            "rate": rate.rate,
            "fetched_at": rate.fetched_at
        }
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/task-logs/", response_model=List[schemas.TaskLog])
async def get_task_logs(
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db)
):
    """Получение логов фоновых задач"""
    try:
        query = (
            select(models.TaskLog)
            .order_by(desc(models.TaskLog.created_at))
            .offset(skip)
            .limit(limit)
        )
        
        result = await db.execute(query)
        logs = result.scalars().all()
        return logs
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/tasks/run", response_model=schemas.TaskRunResponse)
async def run_background_task():
    """Принудительный запуск фоновой задачи"""
    try:
        result = await run_task_manually()
        return schemas.TaskRunResponse(
            message=result["message"],
            task_id=result.get("task_id")
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/nats/status")
async def get_nats_status():
    """Получение статуса подключения к NATS"""
    from app.services.nats_client import nats_manager
    return {
        "connected": nats_manager.is_connected,
        "subscriptions": list(nats_manager.subscriptions.keys())
    }
