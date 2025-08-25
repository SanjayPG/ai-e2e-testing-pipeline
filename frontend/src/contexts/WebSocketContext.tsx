import React, { createContext, useContext, useEffect, useState, ReactNode } from 'react';
import { usePipeline } from './PipelineContext';

export interface PipelineProgress {
  execution_id: string;
  stage: string;
  status: string;
  progress: number;
  stages_completed: number;
  total_stages: number;
  timestamp: string;
}

export interface ReviewRequest {
  review_id: string;
  execution_id: string;
  stage: string;
  content: any;
  prompt: string;
  timestamp: string;
}

interface WebSocketContextType {
  isConnected: boolean;
  lastMessage: any;
  pipelineProgress: PipelineProgress | null;
  currentReviewRequest: ReviewRequest | null;
  sendMessage: (message: any) => void;
  connect: (executionId?: string) => void;
  disconnect: () => void;
}

const WebSocketContext = createContext<WebSocketContextType | undefined>(undefined);

export const useWebSocket = () => {
  const context = useContext(WebSocketContext);
  if (context === undefined) {
    throw new Error('useWebSocket must be used within a WebSocketProvider');
  }
  return context;
};

interface WebSocketProviderProps {
  children: ReactNode;
}

export const WebSocketProvider: React.FC<WebSocketProviderProps> = ({ children }) => {
  const [socket, setSocket] = useState<WebSocket | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState<any>(null);
  const [pipelineProgress, setPipelineProgress] = useState<PipelineProgress | null>(null);
  const [currentReviewRequest, setCurrentReviewRequest] = useState<ReviewRequest | null>(null);
  const [reconnectAttempts, setReconnectAttempts] = useState(0);
  const [shouldReconnect, setShouldReconnect] = useState(true);
  const [currentExecutionId, setCurrentExecutionId] = useState<string | undefined>();
  const [isConnecting, setIsConnecting] = useState(false);
  
  const { updatePipelineStatus } = usePipeline();

  const connect = (executionId?: string) => {
    // Prevent multiple connections to the same execution
    if (socket && socket.readyState === WebSocket.OPEN && currentExecutionId === executionId) {
      console.log('WebSocket already connected to this execution, skipping');
      return;
    }

    // Prevent multiple connection attempts
    if (isConnecting) {
      console.log('Connection attempt already in progress, skipping');
      return;
    }

    setIsConnecting(true);

    // Close existing connection first
    if (socket) {
      console.log('Closing existing WebSocket connection');
      socket.close(1000, 'Switching connections');
      setSocket(null);
      setIsConnected(false);
      // Add a small delay to ensure the connection is properly closed
      setTimeout(() => {
        createNewConnection(executionId);
      }, 100);
      return;
    }

    createNewConnection(executionId);
  };

  const createNewConnection = (executionId?: string) => {

      const baseUrl = process.env.NODE_ENV === 'production' 
        ? `wss://${window.location.host}/api/v1/ws`
        : 'ws://localhost:8000/api/v1/ws';
      
      const wsUrl = executionId 
        ? `${baseUrl}/pipeline/${executionId}`
        : `${baseUrl}/general`;

      console.log('🔌 Creating new WebSocket connection to:', wsUrl);
      setCurrentExecutionId(executionId);
      setShouldReconnect(true);
      
      const newSocket = new WebSocket(wsUrl);

      newSocket.onopen = () => {
        console.log('WebSocket connected');
        setIsConnected(true);
        setReconnectAttempts(0);
        setIsConnecting(false);
      };

      newSocket.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          setLastMessage(data);
          
          // Handle heartbeat messages
          if (data.type === 'heartbeat') {
            // Respond to heartbeat to keep connection alive
            if (newSocket.readyState === WebSocket.OPEN) {
              newSocket.send(JSON.stringify({ type: 'pong' }));
            }
            return;
          }
          
          // Handle pipeline progress updates
          if (data.type === 'pipeline_update') {
            const progressData = {
              execution_id: data.execution_id,
              stage: data.current_stage || data.stage || 'unknown',
              status: data.status || 'running',
              progress: data.progress || 0,
              stages_completed: data.stages_completed || 0,
              total_stages: data.total_stages || 5,
              timestamp: data.timestamp
            };
            setPipelineProgress(progressData);
            
            // Update pipeline status in PipelineContext
            updatePipelineStatus({
              execution_id: data.execution_id,
              status: data.status || 'running',
              current_stage: data.current_stage || data.stage,
              progress: data.progress || 0,
              stages_completed: data.stages_completed || 0,
              total_stages: data.total_stages || 5,
              error: data.error
            });
          }
          
          // Handle stage updates
          if (data.type === 'stage_update') {
            const progressData = {
              execution_id: data.execution_id,
              stage: data.stage,
              status: data.status,
              progress: data.progress,
              stages_completed: data.stages_completed || 0,
              total_stages: data.total_stages || 5,
              timestamp: data.timestamp
            };
            setPipelineProgress(progressData);
            
            // Update pipeline status in PipelineContext
            updatePipelineStatus({
              execution_id: data.execution_id,
              status: data.status,
              current_stage: data.stage,
              progress: data.progress,
              stages_completed: data.stages_completed || 0,
              total_stages: data.total_stages || 5,
              error: data.error
            });
          }
          
          // Handle completion updates
          if (data.type === 'completion_update') {
            const progressData = {
              execution_id: data.execution_id,
              stage: 'completed',
              status: data.success ? 'completed' : 'failed',
              progress: 100,
              stages_completed: data.success ? 5 : 0,
              total_stages: 5,
              timestamp: data.timestamp
            };
            setPipelineProgress(progressData);
            
            // Update pipeline status in PipelineContext
            updatePipelineStatus({
              execution_id: data.execution_id,
              status: data.success ? 'completed' : 'failed',
              current_stage: 'completed',
              progress: 100,
              stages_completed: data.success ? 5 : 0,
              total_stages: 5,
              error: data.error
            });
          }
          
          // Handle review requests
          if (data.type === 'review_request') {
            setCurrentReviewRequest({
              review_id: data.review_id,
              execution_id: data.execution_id,
              stage: data.stage,
              content: data.content,
              prompt: data.prompt,
              timestamp: data.timestamp
            });
          }
        } catch (error) {
          console.error('Error parsing WebSocket message:', error, 'Raw data:', event.data);
        }
      };

      newSocket.onclose = (event) => {
        console.log('WebSocket disconnected', event.code, event.reason);
        setIsConnected(false);
        setIsConnecting(false);
        
        // Only attempt to reconnect if it wasn't a manual close and we should reconnect
        if (shouldReconnect && event.code !== 1000 && reconnectAttempts < 3) {
          const delay = Math.min(1000 * Math.pow(2, reconnectAttempts), 10000);
          console.log(`Attempting to reconnect in ${delay}ms (attempt ${reconnectAttempts + 1}/3)`);
          
          setTimeout(() => {
            setReconnectAttempts(prev => prev + 1);
            connect(currentExecutionId);
          }, delay);
        } else if (reconnectAttempts >= 3) {
          console.log('Max reconnection attempts reached, giving up');
          setShouldReconnect(false);
        }
      };

      newSocket.onerror = (error) => {
        console.error('WebSocket error:', error);
        setIsConnected(false);
        setIsConnecting(false);
      };

      setSocket(newSocket);
    };

  const disconnect = () => {
    console.log('Manually disconnecting WebSocket');
    setShouldReconnect(false);
    if (socket) {
      socket.close(1000, 'Manual disconnect');
      setSocket(null);
      setIsConnected(false);
    }
    setCurrentExecutionId(undefined);
    setReconnectAttempts(0);
  };

  const sendMessage = (message: any) => {
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify(message));
    } else {
      console.warn('WebSocket is not connected');
    }
  };

  useEffect(() => {
    // Only connect to general updates initially
    connect();

    return () => {
      console.log('WebSocketProvider unmounting, cleaning up connection');
      setShouldReconnect(false);
      if (socket) {
        socket.close(1000, 'Component unmounting');
      }
    };
  }, []); // Empty dependency array - only run once on mount

  const value = {
    isConnected,
    lastMessage,
    pipelineProgress,
    currentReviewRequest,
    sendMessage,
    connect,
    disconnect,
  };

  return (
    <WebSocketContext.Provider value={value}>
      {children}
    </WebSocketContext.Provider>
  );
};