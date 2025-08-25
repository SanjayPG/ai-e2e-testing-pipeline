import axios, { AxiosError } from 'axios';
import {
  ApiResponse,
  ExecutePipelineRequest,
  PipelineResult,
  PipelineExecuteResponse,
} from '../types';

// Create axios instance with base URL and default headers
const api = axios.create({
  baseURL: process.env.REACT_APP_API_URL || 'http://localhost:8000',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Handle API errors
const handleApiError = (error: unknown): never => {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{ detail: string }>;
    if (axiosError.response?.data) {
      throw new Error(
        axiosError.response.data.detail || 'An error occurred while communicating with the server'
      );
    }
  }
  throw new Error('An unexpected error occurred');
};

// API service functions
export const apiService = {
  // Execute pipeline
  executePipeline: async (request: ExecutePipelineRequest): Promise<ApiResponse<PipelineExecuteResponse>> => {
    try {
      const response = await api.post<ApiResponse<PipelineExecuteResponse>>('/api/v1/pipeline/execute', request);
      return response.data;
    } catch (error) {
      throw handleApiError(error);
    }
  },

  // Get pipeline status
  getPipelineStatus: async (executionId: string): Promise<ApiResponse<PipelineResult>> => {
    try {
      const response = await api.get<ApiResponse<PipelineResult>>(`/api/v1/pipeline/status/${executionId}`);
      return response.data;
    } catch (error) {
      throw handleApiError(error);
    }
  },

  // Cancel pipeline execution
  cancelPipeline: async (executionId: string): Promise<ApiResponse<void>> => {
    try {
      const response = await api.post<ApiResponse<void>>(`/api/v1/pipeline/cancel/${executionId}`);
      return response.data;
    } catch (error) {
      throw handleApiError(error);
    }
  },

  // Get download URL for a file
  getDownloadUrl: (fileType: string, executionId: string, filename: string): string => {
    return `${api.defaults.baseURL}/api/v1/downloads/${fileType}/${executionId}/${filename}`;
  },

  // Get all available downloads for an execution
  getAvailableDownloads: async (executionId: string): Promise<ApiResponse<Record<string, string[]>>> => {
    try {
      const response = await api.get<ApiResponse<Record<string, string[]>>>(
        `/api/v1/downloads/available/${executionId}`
      );
      return response.data;
    } catch (error) {
      throw handleApiError(error);
    }
  },

  // Download all files as ZIP
  getZipDownloadUrl: (executionId: string): string => {
    return `${api.defaults.baseURL}/api/v1/downloads/zip/${executionId}`;
  },
};