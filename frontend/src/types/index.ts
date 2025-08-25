// Pipeline related types
export enum ExecutionMode {
  AUTOMATIC = 'automatic',
  HUMAN_IN_LOOP = 'human-in-loop',
}

export enum PipelineStage {
  REQUIREMENTS_ANALYSIS = 'requirements_analysis',
  TEST_CASES = 'test_cases',
  CUCUMBER_FILES = 'cucumber_files',
  JAVASCRIPT_FILES = 'javascript_files',
  EXECUTION = 'execution',
}

export enum PipelineStatus {
  INITIALIZING = 'initializing',
  RUNNING = 'running',
  WAITING_FOR_HUMAN = 'waiting_for_human',
  COMPLETED = 'completed',
  FAILED = 'failed',
  CANCELLED = 'cancelled',
}

export enum StageStatus {
  PENDING = 'pending',
  RUNNING = 'running',
  WAITING_FOR_HUMAN = 'waiting_for_human',
  COMPLETED = 'completed',
  FAILED = 'failed',
  SKIPPED = 'skipped',
}

export enum ReviewDecision {
  APPROVE = 'approve',
  MODIFY = 'modify',
  REJECT = 'reject',
  REGENERATE = 'regenerate',
}

// Pipeline result types
export interface StageResult {
  stage: PipelineStage;
  success: boolean;
  output?: any;
  error?: string;
  metadata?: Record<string, any>;
  started_at: string;
  completed_at: string;
}

export interface PipelineExecuteResponse {
  execution_id: string;
  status: string;
  message: string;
  websocket_url?: string;
}

export interface PipelineResult {
  execution_id: string;
  success: boolean;
  execution_mode: ExecutionMode;
  stages: StageResult[];
  execution_time: number;
  artifacts?: any[];
  final_result?: any;
  started_at: string;
  completed_at?: string;
}

// Pipeline status update from WebSocket
export interface PipelineStatusUpdate {
  executionId: string;
  status: string;
  currentStage: string | null;
  progress: number;
  stagesCompleted: number;
  totalStages: number;
  error: string | null;
  timestamp: string;
}

// Test case types
export interface TestStep {
  id: string;
  description: string;
  expected_result?: string;
  type: 'given' | 'when' | 'then' | 'and' | 'but';
}

export interface TestCase {
  id: string;
  title: string;
  description: string;
  steps: TestStep[];
  test_type: 'positive' | 'negative' | 'edge';
  priority: 'high' | 'medium' | 'low';
  tags?: string[];
}

// Cucumber file types
export interface CucumberScenario {
  name: string;
  steps: TestStep[];
  tags?: string[];
}

export interface CucumberFile {
  feature_name: string;
  description: string;
  scenarios: CucumberScenario[];
  content: string;
  filename: string;
}

// JavaScript file types
export interface JavaScriptFile {
  filename: string;
  code: string;
  related_feature?: string;
}

// Test execution result types
export interface TestExecutionResult {
  success: boolean;
  total_tests: number;
  passed_tests: number;
  failed_tests: number;
  skipped_tests: number;
  execution_time: number;
  results: Array<{
    name: string;
    status: 'passed' | 'failed' | 'skipped';
    error?: string;
    duration: number;
  }>;
  logs?: string;
  screenshots?: Array<{
    name: string;
    path: string;
    data: string; // base64 encoded
  }>;
  feedback?: string;
}

// API request types
export interface ExecutePipelineRequest {
  requirements: string;
  execution_mode: ExecutionMode;
  config?: Record<string, any>;
}

// API response types
export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
}