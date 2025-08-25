import { useState, useEffect, useCallback } from 'react';
import { apiService } from '../services/api';
import { webSocketService } from '../services/websocket';
import {
  ExecutePipelineRequest,
  PipelineResult,
  PipelineStatusUpdate,
  ExecutionMode,
} from '../types';

interface UsePipelineReturn {
  executePipeline: (requirements: string, mode: ExecutionMode, config?: Record<string, any>) => Promise<string>;
  cancelPipeline: () => Promise<void>;
  pipelineResult: PipelineResult | null;
  statusUpdate: PipelineStatusUpdate | null;
  loading: boolean;
  error: string | null;
}

export const usePipeline = (initialExecutionId?: string): UsePipelineReturn => {
  const [executionId, setExecutionId] = useState<string | null>(initialExecutionId || null);
  const [pipelineResult, setPipelineResult] = useState<PipelineResult | null>(null);
  const [statusUpdate, setStatusUpdate] = useState<PipelineStatusUpdate | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Handle WebSocket status updates
  const handleStatusUpdate = useCallback((update: PipelineStatusUpdate) => {
    if (update.executionId === executionId) {
      setStatusUpdate(update);
      
      // Update loading state based on status
      if (update.status === 'completed' || update.status === 'failed') {
        setLoading(false);
      }
      
      // Set error if pipeline failed
      if (update.status === 'failed' && update.error) {
        setError(update.error);
      }
    }
  }, [executionId]);

  // Subscribe to WebSocket updates when executionId changes
  useEffect(() => {
    if (executionId) {
      // Connect to WebSocket for this execution
      webSocketService.connectToExecution(executionId);
      
      // Register status update callback
      const unsubscribe = webSocketService.onStatusUpdate(handleStatusUpdate);
      
      // Fetch initial status
      fetchPipelineStatus(executionId);
      
      return () => {
        // Clean up
        unsubscribe();
        webSocketService.disconnect();
      };
    }
  }, [executionId, handleStatusUpdate]);

  // Fetch pipeline status
  const fetchPipelineStatus = async (id: string) => {
    try {
      setLoading(true);
      const response = await apiService.getPipelineStatus(id);
      if (response.success && response.data) {
        setPipelineResult(response.data);
      } else if (response.error) {
        setError(response.error);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch pipeline status');
    } finally {
      setLoading(false);
    }
  };

  // Execute pipeline
  const executePipeline = async (requirements: string, mode: ExecutionMode, config?: Record<string, any>): Promise<string> => {
    try {
      setLoading(true);
      setError(null);
      setPipelineResult(null);
      setStatusUpdate(null);
      
      const request: ExecutePipelineRequest = {
        requirements,
        execution_mode: mode,
        config,
      };
      
      const response = await apiService.executePipeline(request);
      
      if (response.success && response.data) {
        // response.data is now properly typed as PipelineExecuteResponse
        setExecutionId(response.data.execution_id);
        return response.data.execution_id;
      } else if (response.error) {
        setError(response.error);
        throw new Error(response.error);
      }
      
      throw new Error('Failed to execute pipeline');
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to execute pipeline';
      setError(errorMessage);
      throw new Error(errorMessage);
    } finally {
      setLoading(false);
    }
  };

  // Cancel pipeline
  const cancelPipeline = async (): Promise<void> => {
    if (!executionId) {
      setError('No active pipeline to cancel');
      return;
    }
    
    try {
      const response = await apiService.cancelPipeline(executionId);
      
      if (!response.success && response.error) {
        setError(response.error);
      }
      
      // Refresh status after cancellation
      await fetchPipelineStatus(executionId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to cancel pipeline');
    }
  };

  return {
    executePipeline,
    cancelPipeline,
    pipelineResult,
    statusUpdate,
    loading,
    error,
  };
};