import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { ThemeProvider } from './theme/ThemeProvider';
import { WebSocketProvider } from './contexts/WebSocketContext';
import { PipelineProvider } from './contexts/PipelineContext';
import Layout from './components/layout/Layout';
import Dashboard from './pages/Dashboard';
import PipelineExecution from './pages/PipelineExecution/PipelineExecution';
import ErrorBoundary from './components/ErrorBoundary';

function App() {
  return (
    <ErrorBoundary>
      <ThemeProvider>
        <PipelineProvider>
          <WebSocketProvider>
            <Router>
              <Layout>
                <Routes>
                  <Route path="/" element={<Dashboard />} />
                  <Route path="/pipeline" element={<PipelineExecution />} />
                  <Route path="/pipeline-execution" element={<PipelineExecution />} />
                </Routes>
              </Layout>
            </Router>
          </WebSocketProvider>
        </PipelineProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
}

export default App;