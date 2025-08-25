"""Human review endpoints for interactive pipeline stages."""

import asyncio
import uuid
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ...core.models import ReviewDecision
from ...agents.logging_config import log_agent_operation

router = APIRouter()

# In-memory storage for pending reviews (use Redis in production)
pending_reviews: Dict[str, Dict[str, Any]] = {}
review_responses: Dict[str, Dict[str, Any]] = {}
uploaded_files: Dict[str, Dict[str, Any]] = {}  # Store uploaded files by review_id


class ReviewRequest(BaseModel):
    """Request model for human review."""
    execution_id: str = Field(..., description="Pipeline execution ID")
    stage: str = Field(..., description="Pipeline stage requiring review")
    content: Dict[str, Any] = Field(..., description="Content to review")
    prompt: str = Field(..., description="Review prompt for user")
    timeout: Optional[int] = Field(default=300, description="Timeout in seconds")


class ReviewResponse(BaseModel):
    """Response model for human review."""
    review_id: str = Field(..., description="Review request ID")
    decision: ReviewDecision = Field(..., description="User decision")
    feedback: Optional[str] = Field(default="", description="User feedback")
    modified_content: Optional[Dict[str, Any]] = Field(default=None, description="Modified content if any")


@router.post("/request-review")
async def request_human_review(request: ReviewRequest):
    """Request human review for a pipeline stage."""
    try:
        review_id = str(uuid.uuid4())
        
        # Store the review request
        pending_reviews[review_id] = {
            "review_id": review_id,
            "execution_id": request.execution_id,
            "stage": request.stage,
            "content": request.content,
            "prompt": request.prompt,
            "timeout": request.timeout,
            "created_at": asyncio.get_event_loop().time(),
            "status": "pending"
        }
        
        log_agent_operation(
            "HumanReviewAPI",
            "request_review",
            f"Created review request {review_id} for execution {request.execution_id}, stage {request.stage}"
        )
        
        # Send WebSocket notification to frontend
        from .websocket import send_review_request
        
        log_agent_operation(
            "HumanReviewAPI",
            "request_review",
            f"Sending WebSocket review request to execution {request.execution_id}"
        )
        
        await send_review_request(request.execution_id, {
            "review_id": review_id,
            "stage": request.stage,
            "content": request.content,
            "prompt": request.prompt
        })
        
        log_agent_operation(
            "HumanReviewAPI",
            "request_review",
            f"WebSocket review request sent successfully to execution {request.execution_id}"
        )
        
        return {
            "success": True,
            "data": {
                "review_id": review_id,
                "message": "Review request created successfully"
            }
        }
        
    except Exception as e:
        log_agent_operation(
            "HumanReviewAPI",
            "request_review",
            f"Failed to create review request: {str(e)}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/submit-review")
async def submit_human_review(response: ReviewResponse):
    """Submit human review response."""
    try:
        log_agent_operation(
            "HumanReviewAPI",
            "submit_review",
            f"Received review submission: review_id={response.review_id}, decision={response.decision}, feedback_length={len(response.feedback or '')}"
        )
        
        if response.review_id not in pending_reviews:
            raise HTTPException(status_code=404, detail="Review request not found")
        
        review_request = pending_reviews[response.review_id]
        
        if review_request["status"] != "pending":
            raise HTTPException(status_code=400, detail="Review already completed")
        
        # Store the response
        review_responses[response.review_id] = {
            "review_id": response.review_id,
            "decision": response.decision,
            "feedback": response.feedback,
            "modified_content": response.modified_content,
            "submitted_at": asyncio.get_event_loop().time()
        }
        
        # Update request status
        pending_reviews[response.review_id]["status"] = "completed"
        
        log_agent_operation(
            "HumanReviewAPI",
            "submit_review",
            f"Received review response {response.review_id}: {response.decision}"
        )
        
        return {
            "success": True,
            "data": {
                "message": "Review submitted successfully"
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_agent_operation(
            "HumanReviewAPI",
            "submit_review",
            f"Failed to submit review: {str(e)}"
        )
        raise HTTPException(status_code=500, detail=str(e))


async def store_uploaded_files(review_id: str, content: Dict[str, Any]):
    """Store uploaded files for a review."""
    uploaded_files[review_id] = content
    log_agent_operation(
        "HumanReviewAPI",
        "store_uploaded_files",
        f"Stored uploaded files for review {review_id}"
    )


@router.get("/uploaded-files/{review_id}")
async def get_uploaded_files(review_id: str):
    """Get uploaded files for a review."""
    try:
        if review_id not in uploaded_files:
            return {"success": True, "data": None}
        
        return {
            "success": True,
            "data": uploaded_files[review_id]
        }
        
    except Exception as e:
        log_agent_operation(
            "HumanReviewAPI",
            "get_uploaded_files",
            f"Failed to get uploaded files: {str(e)}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/pending-reviews/{execution_id}")
async def get_pending_reviews(execution_id: str):
    """Get pending reviews for an execution."""
    try:
        execution_reviews = [
            review for review in pending_reviews.values()
            if review["execution_id"] == execution_id and review["status"] == "pending"
        ]
        
        return {
            "success": True,
            "data": {
                "reviews": execution_reviews,
                "count": len(execution_reviews)
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/review-status/{review_id}")
async def get_review_status(review_id: str):
    """Get status of a specific review."""
    try:
        if review_id not in pending_reviews:
            raise HTTPException(status_code=404, detail="Review not found")
        
        review = pending_reviews[review_id]
        response = review_responses.get(review_id)
        
        return {
            "success": True,
            "data": {
                "review": review,
                "response": response,
                "status": review["status"]
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


async def wait_for_review_response(review_id: str, timeout: int = 300) -> Dict[str, Any]:
    """Wait for a review response with timeout."""
    start_time = asyncio.get_event_loop().time()
    
    while True:
        if review_id in review_responses:
            response = review_responses[review_id].copy()
            
            # If user chose to modify and uploaded files, merge them
            if response["decision"] == "modify" and review_id in uploaded_files:
                uploaded_content = uploaded_files[review_id]
                if response["modified_content"]:
                    # Merge uploaded files with any existing modified content
                    response["modified_content"].update(uploaded_content)
                else:
                    response["modified_content"] = uploaded_content
                
                log_agent_operation(
                    "HumanReviewAPI",
                    "wait_for_review_response",
                    f"Merged uploaded files for review {review_id}"
                )
            
            return response
        
        # Check timeout
        if asyncio.get_event_loop().time() - start_time > timeout:
            # Mark as timed out
            if review_id in pending_reviews:
                pending_reviews[review_id]["status"] = "timeout"
            raise TimeoutError(f"Review {review_id} timed out after {timeout} seconds")
        
        # Wait a bit before checking again
        await asyncio.sleep(1)


def cleanup_completed_reviews():
    """Clean up old completed reviews."""
    current_time = asyncio.get_event_loop().time()
    cleanup_age = 3600  # 1 hour
    
    # Clean up old pending reviews
    expired_reviews = [
        review_id for review_id, review in pending_reviews.items()
        if current_time - review["created_at"] > cleanup_age
    ]
    
    for review_id in expired_reviews:
        del pending_reviews[review_id]
        if review_id in review_responses:
            del review_responses[review_id]
    
    if expired_reviews:
        log_agent_operation(
            "HumanReviewAPI",
            "cleanup",
            f"Cleaned up {len(expired_reviews)} expired reviews"
        )