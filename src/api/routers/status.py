"""System status and monitoring endpoints."""

import psutil
import platform
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ...core.config import get_settings
from ...agents.logging_config import log_agent_operation

router = APIRouter()


class SystemStatus(BaseModel):
    """System status information."""
    status: str
    timestamp: str
    uptime_seconds: float
    system_info: Dict[str, Any]
    resource_usage: Dict[str, Any]
    service_health: Dict[str, Any]


class ServiceHealth(BaseModel):
    """Individual service health status."""
    service_name: str
    status: str
    last_check: str
    response_time_ms: Optional[float] = None
    error_message: Optional[str] = None


# Track service start time
service_start_time = time.time()


def get_system_info() -> Dict[str, Any]:
    """Get system information."""
    return {
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "architecture": platform.architecture()[0],
        "processor": platform.processor(),
        "hostname": platform.node()
    }


def get_resource_usage() -> Dict[str, Any]:
    """Get current resource usage."""
    try:
        # CPU usage
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_count = psutil.cpu_count()
        
        # Memory usage
        memory = psutil.virtual_memory()
        
        # Disk usage
        disk = psutil.disk_usage('/')
        
        return {
            "cpu": {
                "usage_percent": cpu_percent,
                "count": cpu_count
            },
            "memory": {
                "total_bytes": memory.total,
                "available_bytes": memory.available,
                "used_bytes": memory.used,
                "usage_percent": memory.percent
            },
            "disk": {
                "total_bytes": disk.total,
                "free_bytes": disk.free,
                "used_bytes": disk.used,
                "usage_percent": (disk.used / disk.total) * 100
            }
        }
    except Exception as e:
        log_agent_operation(
            "StatusAPI",
            "get_resource_usage",
            f"Failed to get resource usage: {str(e)}"
        )
        return {
            "error": f"Failed to get resource usage: {str(e)}"
        }


async def check_service_health() -> Dict[str, Any]:
    """Check health of various services."""
    health_checks = {}
    
    # Check file download service
    try:
        from ...services.file_download_service import FileDownloadService
        start_time = time.time()
        service = FileDownloadService()
        # Simple health check - verify service can be instantiated
        response_time = (time.time() - start_time) * 1000
        health_checks["file_download_service"] = {
            "status": "healthy",
            "response_time_ms": response_time
        }
    except Exception as e:
        health_checks["file_download_service"] = {
            "status": "unhealthy",
            "error": str(e)
        }
    
    # Check pipeline coordinator
    try:
        from ...services.pipeline_coordinator import PipelineCoordinator
        start_time = time.time()
        coordinator = PipelineCoordinator()
        response_time = (time.time() - start_time) * 1000
        health_checks["pipeline_coordinator"] = {
            "status": "healthy",
            "response_time_ms": response_time
        }
    except Exception as e:
        health_checks["pipeline_coordinator"] = {
            "status": "unhealthy",
            "error": str(e)
        }
    
    # Check group chat manager
    try:
        from ...services.group_chat_manager import GroupChatManager
        start_time = time.time()
        manager = GroupChatManager()
        response_time = (time.time() - start_time) * 1000
        health_checks["group_chat_manager"] = {
            "status": "healthy",
            "response_time_ms": response_time
        }
    except Exception as e:
        health_checks["group_chat_manager"] = {
            "status": "unhealthy",
            "error": str(e)
        }
    
    # Check configuration
    try:
        settings = get_settings()
        health_checks["configuration"] = {
            "status": "healthy",
            "openai_configured": bool(settings.openai_api_key)
        }
    except Exception as e:
        health_checks["configuration"] = {
            "status": "unhealthy",
            "error": str(e)
        }
    
    return health_checks


@router.get("/health", response_model=SystemStatus)
async def get_system_status():
    """
    Get comprehensive system health status.
    """
    current_time = datetime.now()
    uptime = time.time() - service_start_time
    
    # Get system information
    system_info = get_system_info()
    resource_usage = get_resource_usage()
    service_health = await check_service_health()
    
    # Determine overall status
    overall_status = "healthy"
    for service, health in service_health.items():
        if health.get("status") != "healthy":
            overall_status = "degraded"
            break
    
    return SystemStatus(
        status=overall_status,
        timestamp=current_time.isoformat(),
        uptime_seconds=uptime,
        system_info=system_info,
        resource_usage=resource_usage,
        service_health=service_health
    )


@router.get("/health/simple")
async def get_simple_health():
    """
    Simple health check endpoint.
    """
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": "e2e-testing-flow-api"
    }


@router.get("/metrics")
async def get_metrics():
    """
    Get application metrics.
    """
    try:
        # Import here to avoid circular imports
        from ..routers.pipeline import pipeline_executions
        
        # Pipeline execution metrics
        total_executions = len(pipeline_executions)
        completed_executions = sum(
            1 for exec in pipeline_executions.values()
            if exec["status"] == "completed"
        )
        failed_executions = sum(
            1 for exec in pipeline_executions.values()
            if exec["status"] == "failed"
        )
        running_executions = sum(
            1 for exec in pipeline_executions.values()
            if exec["status"] == "running"
        )
        
        # Download metrics
        try:
            from ...services.file_download_service import FileDownloadService
            download_service = FileDownloadService()
            download_stats = download_service.get_download_stats()
        except Exception:
            download_stats = {
                "total_packages": 0,
                "total_downloads": 0,
                "total_size_bytes": 0
            }
        
        return {
            "timestamp": datetime.now().isoformat(),
            "uptime_seconds": time.time() - service_start_time,
            "pipeline_executions": {
                "total": total_executions,
                "completed": completed_executions,
                "failed": failed_executions,
                "running": running_executions,
                "success_rate": (completed_executions / total_executions * 100) if total_executions > 0 else 0
            },
            "downloads": {
                "total_packages": download_stats["total_packages"],
                "total_downloads": download_stats["total_downloads"],
                "total_size_bytes": download_stats["total_size_bytes"]
            },
            "system": get_resource_usage()
        }
        
    except Exception as e:
        log_agent_operation(
            "StatusAPI",
            "get_metrics",
            f"Failed to get metrics: {str(e)}"
        )
        return {
            "error": f"Failed to get metrics: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }


@router.get("/version")
async def get_version():
    """
    Get application version information.
    """
    return {
        "name": "E2E Testing Flow API",
        "version": "1.0.0",
        "build_date": "2025-01-21",
        "python_version": platform.python_version(),
        "platform": platform.platform()
    }


@router.get("/config")
async def get_configuration():
    """
    Get non-sensitive configuration information.
    """
    try:
        settings = get_settings()
        
        return {
            "environment": getattr(settings, 'environment', 'development'),
            "debug": getattr(settings, 'debug', False),
            "openai_configured": bool(settings.openai_api_key),
            "log_level": getattr(settings, 'log_level', 'INFO'),
            "max_conversation_rounds": getattr(settings, 'max_conversation_rounds', 15),
            "max_review_iterations": getattr(settings, 'max_review_iterations', 3)
        }
        
    except Exception as e:
        log_agent_operation(
            "StatusAPI",
            "get_configuration",
            f"Failed to get configuration: {str(e)}"
        )
        return {
            "error": f"Failed to get configuration: {str(e)}"
        }