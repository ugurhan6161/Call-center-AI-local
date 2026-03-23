"""
Health check endpoints
"""
from fastapi import APIRouter, Depends
from typing import Dict, Any
import psutil
import redis.asyncio as aioredis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.connection import get_db
from app.api.deps import get_redis

router = APIRouter()


@router.get("/health")
async def health_check() -> Dict[str, str]:
    """Temel sağlık kontrolü"""
    return {
        "status": "sağlıklı",
        "servis": settings.app_name,
        "version": settings.app_version,
        "ortam": settings.environment
    }


@router.get("/ready")
async def readiness_check(
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis)
) -> Dict[str, Any]:
    """Bağımlılıklar dahil hazırlık kontrolü"""
    checks = {
        "status": "hazır",
        "kontroller": {
            "veritabanı": False,
            "redis": False,
            "modeller": False,
            "disk_alanı": False,
            "bellek": False
        }
    }
    
    # Veritabanı kontrolü
    try:
        await db.execute(text("SELECT 1"))
        checks["kontroller"]["veritabanı"] = True
    except Exception as e:
        checks["status"] = "hazır_değil"
        checks["hatalar"] = {"veritabanı": str(e)}
    
    # Redis kontrolü
    try:
        await redis.ping()
        checks["kontroller"]["redis"] = True
    except Exception as e:
        checks["status"] = "hazır_değil"
        if "hatalar" not in checks:
            checks["hatalar"] = {}
        checks["hatalar"]["redis"] = str(e)
    
    # Disk alanı kontrolü
    disk_usage = psutil.disk_usage("/")
    if disk_usage.percent < 90:
        checks["kontroller"]["disk_alanı"] = True
    else:
        checks["status"] = "hazır_değil"
        if "hatalar" not in checks:
            checks["hatalar"] = {}
        checks["hatalar"]["disk_alanı"] = f"Disk kullanımı: %{disk_usage.percent}"
    
    # Bellek kontrolü
    memory = psutil.virtual_memory()
    if memory.percent < 90:
        checks["kontroller"]["bellek"] = True
    else:
        checks["status"] = "hazır_değil"
        if "hatalar" not in checks:
            checks["hatalar"] = {}
        checks["hatalar"]["bellek"] = f"Bellek kullanımı: %{memory.percent}"
    
    # TODO: Modellerin yüklenip yüklenmediğini kontrol et
    checks["kontroller"]["modeller"] = True
    
    return checks


@router.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint"""
    # This would be implemented with prometheus_client
    # For now, return basic metrics
    metrics_data = []
    
    # System metrics
    cpu_percent = psutil.cpu_percent()
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    
    metrics_data.extend([
        f"# HELP system_cpu_usage_percent CPU usage percentage",
        f"# TYPE system_cpu_usage_percent gauge",
        f"system_cpu_usage_percent {cpu_percent}",
        "",
        f"# HELP system_memory_usage_percent Memory usage percentage",
        f"# TYPE system_memory_usage_percent gauge", 
        f"system_memory_usage_percent {memory.percent}",
        "",
        f"# HELP system_disk_usage_percent Disk usage percentage",
        f"# TYPE system_disk_usage_percent gauge",
        f"system_disk_usage_percent {disk.percent}",
        ""
    ])
    
    return "\n".join(metrics_data)
