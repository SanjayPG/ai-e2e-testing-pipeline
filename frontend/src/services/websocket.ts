import { PipelineStatusUpdate } from '../types';

type StatusUpdateCallback = (update: PipelineStatusUpdate) => void;
type ConnectionCallback = () => void;
type ErrorCallback = (error: Error) => void;

interface WebSocketMessage {
  type: string;
  execution_id?: string;
  status?: string;
  current_stage?: string;
  progress?: number;
  stages_completed?: number;
  total_stages?: number;
  error?: string;
  timestamp?: string;
  [key: string]: any;
}

class WebSocketService {
  private socket: WebSocket | null = null;
  private statusUpdateCallbacks: StatusUpdateCallback[] = [];
  private connectionCallbacks: ConnectionCallback[] = [];
  private errorCallbacks: ErrorCallback[] = [];
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;
  private currentExecutionId: string | null = null;

  // Initialize WebSocket connection for a specific execution
  connectToExecution(executionId: string): void {
    if (this.socket && this.currentExecutionId === executionId) return;

    // Disconnect existing connection
    this.disconnect();

    const wsUrl = process.env.REACT_APP_WS_URL || 'ws://localhost:8000';
    const url = `${wsUrl}/api/v1/ws/pipeline/${executionId}`;
    
    try {
      this.socket = new WebSocket(url);
      this.currentExecutionId = executionId;

      // Set up event listeners
      this.socket.onopen = () => {
        console.log(`WebSocket connected to execution ${executionId}`);
        this.reconnectAttempts = 0;
        this.connectionCallbacks.forEach(callback => callback());
      };

      this.socket.onclose = (event) => {
        console.log('WebSocket disconnected:', event.code, event.reason);
        this.socket = null;
        
        // Attempt to reconnect if not a normal closure
        if (event.code !== 1000 && this.reconnectAttempts < this.maxReconnectAttempts) {
          setTimeout(() => {
            this.reconnectAttempts++;
            console.log(`Attempting to reconnect (${this.reconnectAttempts}/${this.maxReconnectAttempts})`);
            this.connectToExecution(executionId);
          }, this.reconnectDelay * this.reconnectAttempts);
        }
      };

      this.socket.onerror = (error) => {
        console.error('WebSocket error:', error);
        this.errorCallbacks.forEach(callback => callback(new Error('WebSocket connection error')));
      };

      this.socket.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data);
          console.log('WebSocket message received:', message);
          
          // Handle different message types
          switch (message.type) {
            case 'pipeline_update':
            case 'stage_update':
            case 'status_update':
              const statusUpdate: PipelineStatusUpdate = {
                executionId: message.execution_id || executionId,
                status: message.status || 'unknown',
                currentStage: message.current_stage || message.stage,
                progress: message.progress || 0,
                stagesCompleted: message.stages_completed || 0,
                totalStages: message.total_stages || 5,
                error: message.error || null,
                timestamp: message.timestamp || new Date().toISOString()
              };
              this.statusUpdateCallbacks.forEach(callback => callback(statusUpdate));
              break;
              
            case 'error_update':
              const errorUpdate: PipelineStatusUpdate = {
                executionId: message.execution_id || executionId,
                status: 'failed',
                currentStage: message.stage,
                progress: 0,
                stagesCompleted: 0,
                totalStages: 5,
                error: message.error || 'Unknown error',
                timestamp: message.timestamp || new Date().toISOString()
              };
              this.statusUpdateCallbacks.forEach(callback => callback(errorUpdate));
              break;
              
            case 'completion_update':
              const completionUpdate: PipelineStatusUpdate = {
                executionId: message.execution_id || executionId,
                status: message.success ? 'completed' : 'failed',
                currentStage: null,
                progress: 100,
                stagesCompleted: 5,
                totalStages: 5,
                error: message.success ? null : 'Pipeline execution failed',
                timestamp: message.timestamp || new Date().toISOString()
              };
              this.statusUpdateCallbacks.forEach(callback => callback(completionUpdate));
              break;
              
            case 'connection_established':
              console.log('WebSocket connection established:', message.message);
              break;
              
            default:
              console.log('Unknown message type:', message.type);
          }
        } catch (error) {
          console.error('Error parsing WebSocket message:', error);
        }
      };
    } catch (error) {
      console.error('Error creating WebSocket connection:', error);
      this.errorCallbacks.forEach(callback => callback(error as Error));
    }
  }

  // Disconnect WebSocket
  disconnect(): void {
    if (this.socket) {
      this.socket.close(1000, 'Client disconnect');
      this.socket = null;
      this.currentExecutionId = null;
    }
  }

  // Send a message to the WebSocket
  private sendMessage(message: any): void {
    if (this.socket && this.socket.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify(message));
    }
  }

  // Request current status
  requestStatus(): void {
    this.sendMessage({ type: 'get_status' });
  }

  // Send ping to keep connection alive
  ping(): void {
    this.sendMessage({ type: 'ping' });
  }

  // Register callback for status updates
  onStatusUpdate(callback: StatusUpdateCallback): () => void {
    this.statusUpdateCallbacks.push(callback);
    return () => {
      this.statusUpdateCallbacks = this.statusUpdateCallbacks.filter(cb => cb !== callback);
    };
  }

  // Register callback for connection events
  onConnect(callback: ConnectionCallback): () => void {
    this.connectionCallbacks.push(callback);
    return () => {
      this.connectionCallbacks = this.connectionCallbacks.filter(cb => cb !== callback);
    };
  }

  // Register callback for error events
  onError(callback: ErrorCallback): () => void {
    this.errorCallbacks.push(callback);
    return () => {
      this.errorCallbacks = this.errorCallbacks.filter(cb => cb !== callback);
    };
  }

  // Get connection status
  isConnected(): boolean {
    return this.socket !== null && this.socket.readyState === WebSocket.OPEN;
  }

  // Get current execution ID
  getCurrentExecutionId(): string | null {
    return this.currentExecutionId;
  }
}

// Create singleton instance
export const webSocketService = new WebSocketService();