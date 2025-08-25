import React from 'react';
import { render, screen } from '@testing-library/react';
import App from './App';

// Mock the components to avoid complex dependencies in basic test
jest.mock('./pages/Dashboard', () => {
  return function MockDashboard() {
    return <div>Mock Dashboard</div>;
  };
});

describe('App', () => {
  it('renders without crashing', () => {
    render(<App />);
    expect(screen.getAllByText('E2E Testing Flow')).toHaveLength(2); // Header and footer
  });

  it('renders the header', () => {
    render(<App />);
    expect(screen.getByRole('banner')).toBeInTheDocument();
  });

  it('renders the main content', () => {
    render(<App />);
    expect(screen.getByRole('main')).toBeInTheDocument();
  });

  it('renders the footer', () => {
    render(<App />);
    expect(screen.getByRole('contentinfo')).toBeInTheDocument();
  });
});