import React, { createContext, useContext, useState, ReactNode } from 'react';

export interface PipelineStage {
  stage: string;
  success: boolean;
  output?: any;
  error?: string;
  started_at: string;
  completed_at?: string;
}

export interface PipelineResult {
  execution_id: string;
  requirements: string;
  execution_mode: string;
  stages: PipelineStage[];
  success: boolean;
  error?: string;
  started_at: string;
  completed_at?: string;
  execution_time_seconds: number;
}

export interface PipelineStatus {
  execution_id: string;
  status: string;
  current_stage?: string;
  progress: number;
  stages_completed: number;
  total_stages: number;
  error?: string;
}

interface PipelineContextType {
  currentPipeline: PipelineResult | null;
  pipelineStatus: PipelineStatus | null;
  isExecuting: boolean;
  executionHistory: PipelineResult[];
  startPipeline: (requirements: string, executionMode: string, config?: Record<string, any>) => Promise<void>;
  cancelPipeline: () => Promise<void>;
  updatePipelineStatus: (status: PipelineStatus) => void;
  addToHistory: (result: PipelineResult) => void;
  clearHistory: () => void;
}

const PipelineContext = createContext<PipelineContextType | undefined>(undefined);

export const usePipeline = () => {
  const context = useContext(PipelineContext);
  if (context === undefined) {
    throw new Error('usePipeline must be used within a PipelineProvider');
  }
  return context;
};

interface PipelineProviderProps {
  children: ReactNode;
}

export const PipelineProvider: React.FC<PipelineProviderProps> = ({ children }) => {
  const [currentPipeline, setCurrentPipeline] = useState<PipelineResult | null>(null);
  const [pipelineStatus, setPipelineStatus] = useState<PipelineStatus | null>(null);
  const [isExecuting, setIsExecuting] = useState(false);
  const [executionHistory, setExecutionHistory] = useState<PipelineResult[]>([]);

  const startPipeline = async (requirements: string, executionMode: string, config?: Record<string, any>) => {
    try {
      setIsExecuting(true);
      
      const response = await fetch('/api/v1/pipeline/execute', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          requirements,
          execution_mode: executionMode,
          config,
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const result = await response.json();
      
      if (result.success && result.data) {
        // Store the execution ID for status tracking
        const executionId = result.data.execution_id;
        
        setPipelineStatus({
          execution_id: executionId,
          status: 'running',
          current_stage: undefined,
          progress: 0,
          stages_completed: 0,
          total_stages: 5,
        });
        
        // Store a minimal pipeline result for WebSocket connection
        setCurrentPipeline({
          execution_id: executionId,
          success: false,
          stages: [],
        } as any);
      } else if (result.error) {
        throw new Error(result.error);
      } else {
        throw new Error('Unexpected response format');
      }
    } catch (error) {
      console.error('Error starting pipeline:', error);
      throw error;
    } finally {
      setIsExecuting(false);
    }
  };

  const cancelPipeline = async () => {
    try {
      if (!pipelineStatus?.execution_id) {
        return;
      }

      const response = await fetch(`/api/v1/pipeline/${pipelineStatus.execution_id}/cancel`, {
        method: 'POST',
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      setIsExecuting(false);
    } catch (error) {
      console.error('Error cancelling pipeline:', error);
      throw error;
    }
  };

  const updatePipelineStatus = (status: PipelineStatus) => {
    setPipelineStatus(status);
  };

  const addToHistory = (result: PipelineResult) => {
    setExecutionHistory(prev => [result, ...prev.slice(0, 9)]); // Keep last 10 executions
  };

  const clearHistory = () => {
    setExecutionHistory([]);
  };

  const value = {
    currentPipeline,
    pipelineStatus,
    isExecuting,
    executionHistory,
    startPipeline,
    cancelPipeline,
    updatePipelineStatus,
    addToHistory,
    clearHistory,
  };

  return (
    <PipelineContext.Provider value={value}>
      {children}
    </PipelineContext.Provider>
  );
};