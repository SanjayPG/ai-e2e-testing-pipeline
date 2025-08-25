"""WebSocket endpoints for real-time updates."""

import json
import asyncio
from typing import Dict, Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from datetime import datetime

from ...agents.logging_config import log_agent_operation

router = APIRouter()

# Connection manager for WebSocket connections
class ConnectionManager:
    """Manages WebSocket connections."""
    
    def __init__(self):
        # Store active connections by execution_id
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        # Store general connections (not tied to specific execution)
        self.general_connections: Set[WebSocket] = set()
        # Connection limits to prevent resource exhaustion
        self.max_connections_per_execution = 10
        self.max_general_connections = 25
    
    async def connect(self, websocket: WebSocket, execution_id: str = None):
        """Accept a WebSocket connection."""
        # Clean up stale connections before checking limits
        await self.cleanup_stale_connections()
        
        if execution_id:
            # Check connection limit for this execution
            if execution_id not in self.active_connections:
                self.active_connections[execution_id] = set()
            
            if len(self.active_connections[execution_id]) >= self.max_connections_per_execution:
                await websocket.close(code=1008, reason="Too many connections for this execution")
                log_agent_operation(
                    "WebSocketAPI",
                    "connect_rejected",
                    f"Connection rejected for execution {execution_id}: too many connections"
                )
                return
            
            await websocket.accept()
            self.active_connections[execution_id].add(websocket)
            log_agent_operation(
                "WebSocketAPI",
                "connect",
                f"Client connected to execution {execution_id} ({len(self.active_connections[execution_id])}/{self.max_connections_per_execution})"
            )
        else:
            # Check general connection limit
            if len(self.general_connections) >= self.max_general_connections:
                await websocket.close(code=1008, reason="Too many general connections")
                log_agent_operation(
                    "WebSocketAPI",
                    "connect_rejected",
                    "General connection rejected: too many connections"
                )
                return
            
            await websocket.accept()
            self.general_connections.add(websocket)
            log_agent_operation(
                "WebSocketAPI",
                "connect",
                f"Client connected to general updates ({len(self.general_connections)}/{self.max_general_connections})"
            )
    
    def disconnect(self, websocket: WebSocket, execution_id: str = None):
        """Remove a WebSocket connection."""
        if execution_id and execution_id in self.active_connections:
            self.active_connections[execution_id].discard(websocket)
            if not self.active_connections[execution_id]:
                del self.active_connections[execution_id]
            log_agent_operation(
                "WebSocketAPI",
                "disconnect",
                f"Client disconnected from execution {execution_id}"
            )
        else:
            self.general_connections.discard(websocket)
            log_agent_operation(
                "WebSocketAPI",
                "disconnect",
                "Client disconnected from general updates"
            )
    
    async def send_personal_message(self, message: dict, websocket: WebSocket):
        """Send a message to a specific WebSocket."""
        try:
            # Check if connection is still open before sending
            if websocket.client_state == 3:  # CLOSED
                return False
            await websocket.send_text(json.dumps(message))
            return True
        except Exception as e:
            # Only log if it's not a connection closed error
            if "close message has been sent" not in str(e):
                log_agent_operation(
                    "WebSocketAPI",
                    "send_personal_message",
                    f"Failed to send message: {str(e)}"
                )
            return False
    
    async def broadcast_to_execution(self, message: dict, execution_id: str):
        """Broadcast a message to all connections for a specific execution."""
        if execution_id in self.active_connections:
            disconnected = set()
            for connection in self.active_connections[execution_id]:
                try:
                    if connection.client_state == 3:  # CLOSED
                        disconnected.add(connection)
                        continue
                    await connection.send_text(json.dumps(message))
                except Exception as e:
                    # Only log if it's not a connection closed error
                    if "close message has been sent" not in str(e):
                        log_agent_operation(
                            "WebSocketAPI",
                            "broadcast_to_execution",
                            f"Failed to send to connection: {str(e)}"
                        )
                    disconnected.add(connection)
            
            # Remove disconnected connections
            for connection in disconnected:
                self.active_connections[execution_id].discard(connection)
            
            # Clean up empty execution sets
            if not self.active_connections[execution_id]:
                del self.active_connections[execution_id]
    
    async def broadcast_general(self, message: dict):
        """Broadcast a message to all general connections."""
        disconnected = set()
        for connection in self.general_connections:
            try:
                if connection.client_state == 3:  # CLOSED
                    disconnected.add(connection)
                    continue
                await connection.send_text(json.dumps(message))
            except Exception as e:
                # Only log if it's not a connection closed error
                if "close message has been sent" not in str(e):
                    log_agent_operation(
                        "WebSocketAPI",
                        "broadcast_general",
                        f"Failed to send to connection: {str(e)}"
                    )
                disconnected.add(connection)
        
        # Remove disconnected connections
        for connection in disconnected:
            self.general_connections.discard(connection)
    
    def get_connection_count(self, execution_id: str = None) -> int:
        """Get the number of active connections."""
        if execution_id:
            return len(self.active_connections.get(execution_id, set()))
        else:
            return len(self.general_connections)
    
    async def cleanup_stale_connections(self):
        """Remove stale/closed connections."""
        # Clean up execution connections
        for execution_id in list(self.active_connections.keys()):
            stale_connections = set()
            for connection in self.active_connections[execution_id]:
                if connection.client_state == 3:  # CLOSED
                    stale_connections.add(connection)
            
            for connection in stale_connections:
                self.active_connections[execution_id].discard(connection)
            
            # Remove empty execution sets
            if not self.active_connections[execution_id]:
                del self.active_connections[execution_id]
        
        # Clean up general connections
        stale_general = set()
        for connection in self.general_connections:
            if connection.client_state == 3:  # CLOSED
                stale_general.add(connection)
        
        for connection in stale_general:
            self.general_connections.discard(connection)
        
        log_agent_operation(
            "WebSocketAPI",
            "cleanup",
            f"Cleaned up {len(stale_general)} stale general connections"
        )


# Global connection manager instance
manager = ConnectionManager()

# Periodic cleanup task
async def periodic_cleanup():
    """Periodically clean up stale connections."""
    while True:
        try:
            await asyncio.sleep(10)  # Run every 10 seconds for more aggressive cleanup
            await manager.cleanup_stale_connections()
        except Exception as e:
            log_agent_operation(
                "WebSocketAPI",
                "periodic_cleanup",
                f"Error during cleanup: {str(e)}"
            )

# Cleanup task will be started when the first WebSocket connects
_cleanup_task = None

async def ensure_cleanup_task():
    """Ensure the cleanup task is running."""
    global _cleanup_task
    if _cleanup_task is None or _cleanup_task.done():
        _cleanup_task = asyncio.create_task(periodic_cleanup())
        log_agent_operation(
            "WebSocketAPI",
            "cleanup_task",
            "Started periodic cleanup task"
        )


@router.websocket("/pipeline/{execution_id}")
async def websocket_pipeline_updates(websocket: WebSocket, execution_id: str):
    """
    WebSocket endpoint for real-time pipeline execution updates.
    """
    # Ensure cleanup task is running
    await ensure_cleanup_task()
    
    await manager.connect(websocket, execution_id)
    
    try:
        # Send initial connection confirmation
        success = await manager.send_personal_message({
            "type": "connection_established",
            "execution_id": execution_id,
            "timestamp": datetime.now().isoformat(),
            "message": f"Connected to pipeline execution {execution_id}"
        }, websocket)
        
        if not success:
            # Connection already closed, exit early
            return
        
        # Import here to avoid circular imports
        from ..routers.pipeline import pipeline_executions
        
        # Send current status if execution exists
        if execution_id in pipeline_executions:
            execution = pipeline_executions[execution_id]
            await manager.send_personal_message({
                "type": "status_update",
                "execution_id": execution_id,
                "status": execution["status"],
                "current_stage": execution["current_stage"],
                "progress": execution["progress"],
                "timestamp": datetime.now().isoformat()
            }, websocket)
        
        # Keep connection alive and handle incoming messages
        while websocket.client_state != 3:  # While not CLOSED
            try:
                # Wait for messages from client with timeout
                data = await asyncio.wait_for(websocket.receive_text(), timeout=60.0)
                message = json.loads(data)
                
                # Handle different message types
                if message.get("type") == "ping":
                    success = await manager.send_personal_message({
                        "type": "pong",
                        "timestamp": datetime.now().isoformat()
                    }, websocket)
                    if not success:
                        break
                
                elif message.get("type") == "get_status":
                    if execution_id in pipeline_executions:
                        execution = pipeline_executions[execution_id]
                        await manager.send_personal_message({
                            "type": "status_update",
                            "execution_id": execution_id,
                            "status": execution["status"],
                            "current_stage": execution["current_stage"],
                            "progress": execution["progress"],
                            "stages_completed": execution["stages_completed"],
                            "total_stages": execution["total_stages"],
                            "error": execution["error"],
                            "timestamp": datetime.now().isoformat()
                        }, websocket)
                
            except asyncio.TimeoutError:
                # Send heartbeat if no message received
                await manager.send_personal_message({
                    "type": "heartbeat",
                    "timestamp": datetime.now().isoformat()
                }, websocket)
                
            except WebSocketDisconnect:
                break
            except json.JSONDecodeError:
                await manager.send_personal_message({
                    "type": "error",
                    "message": "Invalid JSON format",
                    "timestamp": datetime.now().isoformat()
                }, websocket)
            except Exception as e:
                await manager.send_personal_message({
                    "type": "error",
                    "message": f"Error processing message: {str(e)}",
                    "timestamp": datetime.now().isoformat()
                }, websocket)
    
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket, execution_id)


@router.websocket("/general")
async def websocket_general_updates(websocket: WebSocket):
    """
    WebSocket endpoint for general system updates.
    """
    # Ensure cleanup task is running
    await ensure_cleanup_task()
    
    await manager.connect(websocket)
    
    try:
        # Send initial connection confirmation
        success = await manager.send_personal_message({
            "type": "connection_established",
            "timestamp": datetime.now().isoformat(),
            "message": "Connected to general updates"
        }, websocket)
        
        if not success:
            # Connection already closed, exit early
            return
        
        # Keep connection alive and handle incoming messages
        while websocket.client_state != 3:  # While not CLOSED
            try:
                # Wait for messages from client with timeout
                data = await asyncio.wait_for(websocket.receive_text(), timeout=60.0)
                message = json.loads(data)
                
                # Handle different message types
                if message.get("type") == "ping":
                    success = await manager.send_personal_message({
                        "type": "pong",
                        "timestamp": datetime.now().isoformat()
                    }, websocket)
                    if not success:
                        break
                
                elif message.get("type") == "get_stats":
                    # Send system statistics
                    from ..routers.pipeline import pipeline_executions
                    
                    stats = {
                        "type": "stats_update",
                        "total_executions": len(pipeline_executions),
                        "active_connections": sum(
                            len(connections) for connections in manager.active_connections.values()
                        ) + len(manager.general_connections),
                        "timestamp": datetime.now().isoformat()
                    }
                    await manager.send_personal_message(stats, websocket)
                
            except asyncio.TimeoutError:
                # Send heartbeat if no message received
                await manager.send_personal_message({
                    "type": "heartbeat",
                    "timestamp": datetime.now().isoformat()
                }, websocket)
                
            except WebSocketDisconnect:
                break
            except json.JSONDecodeError:
                await manager.send_personal_message({
                    "type": "error",
                    "message": "Invalid JSON format",
                    "timestamp": datetime.now().isoformat()
                }, websocket)
            except Exception as e:
                await manager.send_personal_message({
                    "type": "error",
                    "message": f"Error processing message: {str(e)}",
                    "timestamp": datetime.now().isoformat()
                }, websocket)
    
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)


# Helper functions to send updates from other parts of the application
async def send_pipeline_update(execution_id: str, update_data: dict):
    """Send a pipeline update to all connected clients for a specific execution."""
    message = {
        "type": "pipeline_update",
        "execution_id": execution_id,
        "timestamp": datetime.now().isoformat(),
        **update_data
    }
    await manager.broadcast_to_execution(message, execution_id)


async def send_stage_update(execution_id: str, stage: str, status: str, progress: float):
    """Send a stage update to all connected clients."""
    message = {
        "type": "stage_update",
        "execution_id": execution_id,
        "stage": stage,
        "status": status,
        "progress": progress,
        "timestamp": datetime.now().isoformat()
    }
    await manager.broadcast_to_execution(message, execution_id)


async def send_error_update(execution_id: str, error_message: str, stage: str = None):
    """Send an error update to all connected clients."""
    message = {
        "type": "error_update",
        "execution_id": execution_id,
        "error": error_message,
        "stage": stage,
        "timestamp": datetime.now().isoformat()
    }
    await manager.broadcast_to_execution(message, execution_id)


async def send_completion_update(execution_id: str, success: bool, result_data: dict = None):
    """Send a completion update to all connected clients."""
    message = {
        "type": "completion_update",
        "execution_id": execution_id,
        "success": success,
        "result": result_data,
        "timestamp": datetime.now().isoformat()
    }
    await manager.broadcast_to_execution(message, execution_id)


def make_json_serializable(obj, _seen=None):
    """Convert complex objects to JSON-serializable format."""
    if _seen is None:
        _seen = set()
    
    # Prevent infinite recursion
    obj_id = id(obj)
    if obj_id in _seen:
        return f"<Circular reference to {type(obj).__name__}>"
    
    # Handle basic types first
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    
    # Handle enums
    if hasattr(obj, 'value') and hasattr(obj, 'name'):
        return obj.value
    
    # Handle datetime objects
    if hasattr(obj, 'isoformat'):
        return obj.isoformat()
    
    # Add to seen set for complex objects
    _seen.add(obj_id)
    
    try:
        if isinstance(obj, dict):
            result = {}
            for key, value in obj.items():
                result[str(key)] = make_json_serializable(value, _seen)
            return result
        elif isinstance(obj, (list, tuple)):
            return [make_json_serializable(item, _seen) for item in obj]
        elif hasattr(obj, '__dict__'):
            # Convert objects with __dict__ to dictionaries
            result = {}
            for key, value in obj.__dict__.items():
                if not key.startswith('_'):  # Skip private attributes
                    result[key] = make_json_serializable(value, _seen)
            return result
        else:
            # For other types, convert to string
            return str(obj)
    finally:
        # Remove from seen set when done
        _seen.discard(obj_id)

async def send_review_request(execution_id: str, review_data: dict):
    """Send a review request to all connected clients."""
    try:
        # Make the review_data JSON serializable
        serializable_data = make_json_serializable(review_data)
        
        message = {
            "type": "review_request",
            "execution_id": execution_id,
            "timestamp": datetime.now().isoformat(),
            **serializable_data
        }
        
        # Log the message being sent (truncated for readability)
        print(f"[WebSocket] Sending review request to execution {execution_id}")
        
        # Check if there are any connections for this execution
        connection_count = manager.get_connection_count(execution_id)
        print(f"[WebSocket] Found {connection_count} connections for execution {execution_id}")
        
        await manager.broadcast_to_execution(message, execution_id)
        
        print(f"[WebSocket] Review request sent successfully to execution {execution_id}")
        
    except Exception as e:
        print(f"[WebSocket] Error sending review request to execution {execution_id}: {str(e)}")
        raise


@router.get("/connections")
async def get_connection_stats():
    """
    Get WebSocket connection statistics.
    """
    execution_connections = {
        execution_id: len(connections)
        for execution_id, connections in manager.active_connections.items()
    }
    
    return {
        "general_connections": len(manager.general_connections),
        "execution_connections": execution_connections,
        "total_connections": len(manager.general_connections) + sum(
            len(connections) for connections in manager.active_connections.values()
        ),
        "active_executions": len(manager.active_connections)
    }


@router.post("/cleanup")
async def cleanup_connections():
    """
    Manually trigger cleanup of stale connections.
    """
    await manager.cleanup_stale_connections()
    
    execution_connections = {
        execution_id: len(connections)
        for execution_id, connections in manager.active_connections.items()
    }
    
    return {
        "message": "Cleanup completed",
        "general_connections": len(manager.general_connections),
        "execution_connections": execution_connections,
        "total_connections": len(manager.general_connections) + sum(
            len(connections) for connections in manager.active_connections.values()
        )
    }