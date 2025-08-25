"""Pipeline execution endpoints."""

import asyncio
import uuid
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel, Field

from ...core.models import ExecutionMode, PipelineStage, PipelineResult
from ...services.pipeline_coordinator import PipelineCoordinator
from ...services.group_chat_manager import GroupChatManager
from ...agents.logging_config import log_agent_operation

router = APIRouter()

# In-memory storage for pipeline executions (use Redis in production)
pipeline_executions: Dict[str, Dict[str, Any]] = {}
pipeline_coordinators: Dict[str, PipelineCoordinator] = {}


async def create_pipeline_downloads(execution_id: str, result: PipelineResult) -> Dict[str, Any]:
    """Create download packages for all pipeline stages."""
    try:
        from ...services.file_download_service import FileDownloadService
        
        download_service = FileDownloadService()
        downloads = {}
        
        # Create downloads for each completed stage
        for stage_result in result.stages:
            if stage_result.output and stage_result.success:
                try:
                    # Determine stage files
                    stage_files = []
                    if isinstance(stage_result.output, list):
                        stage_files.extend(stage_result.output)
                    else:
                        stage_files.append(stage_result.output)
                    
                    if stage_files:
                        # Create download package for this stage
                        package = await download_service.package_files(
                            stage=stage_result.stage,
                            files=stage_files,
                            format="zip"
                        )
                        
                        downloads[stage_result.stage.value] = {
                            "filename": package.filename,
                            "download_url": f"/api/v1/downloads/file/{package.filename}",
                            "size": package.size,
                            "created_at": package.created_at.isoformat()
                        }
                        
                        log_agent_operation(
                            "PipelineAPI",
                            "create_downloads",
                            f"Created download package for stage {stage_result.stage.value}: {package.filename}"
                        )
                        
                except Exception as e:
                    log_agent_operation(
                        "PipelineAPI",
                        "create_downloads",
                        f"Failed to create download for stage {stage_result.stage.value}: {str(e)}"
                    )
        
        # Also create a comprehensive results download if test results exist
        if execution_id in pipeline_executions:
            execution = pipeline_executions[execution_id]
            if execution.get("current_stage_data"):
                try:
                    # Create a comprehensive results package
                    results_package = await download_service.create_comprehensive_results_package(
                        execution_id=execution_id,
                        execution_data=execution
                    )
                    
                    downloads["comprehensive_results"] = {
                        "filename": results_package.filename,
                        "download_url": f"/api/v1/downloads/file/{results_package.filename}",
                        "size": results_package.size,
                        "created_at": results_package.created_at.isoformat(),
                        "description": "Complete test results with reports and artifacts"
                    }
                    
                    log_agent_operation(
                        "PipelineAPI",
                        "create_downloads",
                        f"Created comprehensive results package: {results_package.filename}"
                    )
                    
                except Exception as e:
                    log_agent_operation(
                        "PipelineAPI",
                        "create_downloads",
                        f"Failed to create comprehensive results package: {str(e)}"
                    )
        
        return downloads
        
    except Exception as e:
        log_agent_operation(
            "PipelineAPI",
            "create_downloads",
            f"Failed to create pipeline downloads: {str(e)}"
        )
        return {}


class PipelineRequest(BaseModel):
    """Request model for pipeline execution."""
    requirements: str = Field(..., description="Requirements text to process")
    execution_mode: ExecutionMode = Field(
        default=ExecutionMode.AUTOMATIC,
        description="Execution mode: automatic or human-in-loop"
    )
    config: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional configuration parameters"
    )


class PipelineResponse(BaseModel):
    """Response model for pipeline execution."""
    execution_id: str = Field(..., description="Unique execution identifier")
    status: str = Field(..., description="Current execution status")
    message: str = Field(..., description="Status message")
    websocket_url: Optional[str] = Field(
        default=None,
        description="WebSocket URL for real-time updates"
    )


class PipelineStatusResponse(BaseModel):
    """Response model for pipeline status."""
    execution_id: str
    status: str
    current_stage: Optional[PipelineStage]
    progress: float = Field(..., ge=0.0, le=100.0)
    stages_completed: int
    total_stages: int
    started_at: str
    completed_at: Optional[str]
    error: Optional[str]
    result: Optional[PipelineResult]


async def get_pipeline_coordinator() -> PipelineCoordinator:
    """Dependency to get pipeline coordinator instance."""
    return PipelineCoordinator()


async def execute_pipeline_background(
    execution_id: str,
    requirements: str,
    execution_mode: ExecutionMode,
    config: Optional[Dict[str, Any]] = None
):
    """Execute pipeline in background task."""
    try:
        log_agent_operation(
            "PipelineAPI",
            "execute_background",
            f"Starting pipeline execution {execution_id} with requirements: {repr(requirements)}"
        )
        
        # Update status to running
        pipeline_executions[execution_id].update({
            "status": "running",
            "current_stage": PipelineStage.REQUIREMENTS_ANALYSIS,
            "progress": 0.0
        })
        
        # Initialize pipeline coordinator with config
        log_agent_operation(
            "PipelineAPI",
            "execute_background",
            f"Received config: {config}"
        )
        coordinator = PipelineCoordinator(config=config, execution_id=execution_id)
        
        # Store coordinator for debugging
        pipeline_coordinators[execution_id] = coordinator
        
        # Register progress callback to update WebSocket clients
        async def progress_callback(progress_data: Dict[str, Any]):
            # Update in-memory storage
            pipeline_executions[execution_id].update({
                "current_stage": progress_data.get("stage"),
                "progress": progress_data.get("progress", 0.0),
                "stages_completed": progress_data.get("stages_completed", 0),
                "total_stages": progress_data.get("total_stages", 5)
            })
            
            # Send WebSocket update
            from .websocket import send_pipeline_update
            await send_pipeline_update(execution_id, {
                "status": "running",
                "current_stage": progress_data.get("stage"),
                "progress": progress_data.get("progress", 0.0),
                "stages_completed": progress_data.get("stages_completed", 0),
                "total_stages": progress_data.get("total_stages", 5)
            })
        
        coordinator.register_progress_callback(progress_callback)
        
        # Execute pipeline
        result = await coordinator.execute_pipeline(
            requirements=requirements,
            execution_mode=execution_mode,
            config=config or {}
        )
        
        # Update final status
        final_status = "completed" if result.success else "failed"
        pipeline_executions[execution_id].update({
            "status": final_status,
            "progress": 100.0,
            "completed_at": result.completed_at.isoformat() if result.completed_at else None,
            "result": result,
            "error": None if result.success else "Pipeline execution failed"
        })
        
        # Create download packages for completed pipeline
        download_info = await create_pipeline_downloads(execution_id, result)
        
        # Send final WebSocket update with download information
        from .websocket import send_completion_update
        await send_completion_update(execution_id, result.success, {
            "status": final_status,
            "progress": 100.0,
            "completed_at": result.completed_at.isoformat() if result.completed_at else None,
            "downloads": download_info
        })
        
        log_agent_operation(
            "PipelineAPI",
            "execute_background",
            f"Pipeline execution {execution_id} completed with status: {'success' if result.success else 'failed'}"
        )
        
    except Exception as e:
        log_agent_operation(
            "PipelineAPI",
            "execute_background",
            f"Pipeline execution {execution_id} failed: {str(e)}"
        )
        
        pipeline_executions[execution_id].update({
            "status": "failed",
            "progress": 0.0,
            "error": str(e),
            "completed_at": None
        })
        
        # Send error WebSocket update
        from .websocket import send_error_update
        await send_error_update(execution_id, str(e))


@router.post("/execute")
async def execute_pipeline(
    request: PipelineRequest,
    background_tasks: BackgroundTasks,
    coordinator: PipelineCoordinator = Depends(get_pipeline_coordinator)
):
    """
    Execute the E2E testing pipeline.
    
    This endpoint starts a pipeline execution and returns immediately with an execution ID.
    Use the status endpoint or WebSocket connection to monitor progress.
    """
    try:
        # Generate unique execution ID
        execution_id = str(uuid.uuid4())
        
        # Initialize execution tracking
        pipeline_executions[execution_id] = {
            "execution_id": execution_id,
            "status": "queued",
            "current_stage": None,
            "progress": 0.0,
            "stages_completed": 0,
            "total_stages": 5,  # Requirements, Test Cases, Cucumber, JavaScript, Execution
            "started_at": None,
            "completed_at": None,
            "error": None,
            "result": None,
            "requirements": request.requirements,
            "execution_mode": request.execution_mode,
            "config": request.config
        }
        
        # Start background execution
        background_tasks.add_task(
            execute_pipeline_background,
            execution_id,
            request.requirements,
            request.execution_mode,
            request.config
        )
        
        log_agent_operation(
            "PipelineAPI",
            "execute_pipeline",
            f"Started pipeline execution {execution_id} in {request.execution_mode} mode with requirements: {repr(request.requirements)}"
        )
        
        response_data = PipelineResponse(
            execution_id=execution_id,
            status="queued",
            message="Pipeline execution started",
            websocket_url=f"/api/v1/ws/pipeline/{execution_id}"
        )
        
        return {
            "success": True,
            "data": response_data.dict()
        }
        
    except Exception as e:
        log_agent_operation(
            "PipelineAPI",
            "execute_pipeline",
            f"Failed to start pipeline execution: {str(e)}"
        )
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/status/{execution_id}")
async def get_pipeline_status(execution_id: str):
    """
    Get the current status of a pipeline execution.
    """
    try:
        if execution_id not in pipeline_executions:
            return {
                "success": False,
                "error": f"Pipeline execution {execution_id} not found"
            }
        
        execution = pipeline_executions[execution_id]
        
        response_data = PipelineStatusResponse(
            execution_id=execution_id,
            status=execution["status"],
            current_stage=execution["current_stage"],
            progress=execution["progress"],
            stages_completed=execution["stages_completed"],
            total_stages=execution["total_stages"],
            started_at=execution["started_at"] or "",
            completed_at=execution["completed_at"],
            error=execution["error"],
            result=execution["result"]
        )
        
        return {
            "success": True,
            "data": response_data.dict()
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/executions")
async def list_pipeline_executions():
    """
    List all pipeline executions.
    """
    executions = []
    for execution_id, execution in pipeline_executions.items():
        executions.append({
            "execution_id": execution_id,
            "status": execution["status"],
            "current_stage": execution["current_stage"],
            "progress": execution["progress"],
            "started_at": execution["started_at"],
            "completed_at": execution["completed_at"]
        })
    
    return {
        "executions": executions,
        "total": len(executions)
    }


@router.post("/cancel/{execution_id}")
async def cancel_pipeline_execution(execution_id: str):
    """
    Cancel a running pipeline execution.
    """
    try:
        if execution_id not in pipeline_executions:
            return {
                "success": False,
                "error": f"Pipeline execution {execution_id} not found"
            }
        
        execution = pipeline_executions[execution_id]
        
        if execution["status"] in ["completed", "failed", "cancelled"]:
            return {
                "success": False,
                "error": f"Cannot cancel execution with status: {execution['status']}"
            }
        
        # Update status to cancelled
        pipeline_executions[execution_id].update({
            "status": "cancelled",
            "completed_at": None,
            "error": "Execution cancelled by user"
        })
        
        log_agent_operation(
            "PipelineAPI",
            "cancel_execution",
            f"Pipeline execution {execution_id} cancelled"
        )
        
        return {
            "success": True,
            "data": {
                "message": f"Pipeline execution {execution_id} cancelled",
                "execution_id": execution_id,
                "status": "cancelled"
            }
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


@router.post("/validate-requirements")
async def validate_requirements(request: Dict[str, str]):
    """
    Validate requirements without executing the full pipeline.
    """
    requirements = request.get("requirements", "")
    
    if not requirements.strip():
        raise HTTPException(
            status_code=400,
            detail="Requirements cannot be empty"
        )
    
    try:
        # Use requirements analyst to validate
        from ...agents.requirements_analyst import RequirementsAnalystAgent
        
        analyst = RequirementsAnalystAgent()
        validation_result = await analyst.validate_requirements(requirements)
        
        return {
            "valid": validation_result.valid,
            "errors": validation_result.errors,
            "warnings": validation_result.warnings,
            "suggestions": validation_result.suggestions
        }
        
    except Exception as e:
        log_agent_operation(
            "PipelineAPI",
            "validate_requirements",
            f"Requirements validation failed: {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Requirements validation failed: {str(e)}"
        )


@router.get("/debug/text-format/{execution_id}")
async def get_text_format_debug(execution_id: str):
    """
    Debug endpoint to show the raw text format used for agent communication.
    This proves that text-based communication is working internally.
    """
    try:
        if execution_id not in pipeline_coordinators:
            raise HTTPException(
                status_code=404,
                detail=f"Pipeline execution {execution_id} not found"
            )
        
        coordinator = pipeline_coordinators[execution_id]
        
        # Get the raw text format
        raw_text = getattr(coordinator, 'raw_text_test_cases', None)
        
        if not raw_text:
            return {
                "success": False,
                "message": "No text format available - pipeline may not have reached test case generation stage"
            }
        
        return {
            "success": True,
            "execution_id": execution_id,
            "raw_text_format": raw_text,
            "format_type": "human-readable text",
            "note": "This is the actual text format used for agent communication internally. The JSON you see in downloads is the final structured output."
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get text format: {str(e)}"
        )