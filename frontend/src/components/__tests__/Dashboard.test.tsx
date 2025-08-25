import React from 'react';
import { render, screen } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import Dashboard from '../../pages/Dashboard';
import { ThemeProvider } from '../../theme/ThemeProvider';

// Mock the hooks and services
jest.mock('../../hooks/usePipeline', () => ({
  usePipeline: () => ({
    executePipeline: jest.fn(),
    cancelPipeline: jest.fn(),
    pipelineResult: null,
    statusUpdate: null,
    loading: false,
    error: null,
  }),
}));

jest.mock('../../services/api', () => ({
  apiService: {
    getAvailableDownloads: jest.fn(),
    getDownloadUrl: jest.fn(),
    getZipDownloadUrl: jest.fn(),
  },
}));

const renderWithProviders = (component: React.ReactElement) => {
  return render(
    <BrowserRouter>
      <ThemeProvider>
        {component}
      </ThemeProvider>
    </BrowserRouter>
  );
};

describe('Dashboard Component', () => {
  test('renders dashboard title', () => {
    renderWithProviders(<Dashboard />);
    const titleElement = screen.getByText('E2E Testing Pipeline Dashboard');
    expect(titleElement).toBeInTheDocument();
  });

  test('renders requirements input section', () => {
    renderWithProviders(<Dashboard />);
    const requirementsTitle = screen.getByText('Requirements Input');
    expect(requirementsTitle).toBeInTheDocument();
  });

  test('renders execution mode section', () => {
    renderWithProviders(<Dashboard />);
    const executionModeTitle = screen.getByText('Execution Mode');
    expect(executionModeTitle).toBeInTheDocument();
  });

  test('renders start pipeline button', () => {
    renderWithProviders(<Dashboard />);
    const startButton = screen.getByText('Start Pipeline');
    expect(startButton).toBeInTheDocument();
  });
});