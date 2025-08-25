import React, { useState, useEffect } from 'react';
import {
  Box,
  Typography,
  Button,
  Paper,
  Grid,
  Card,
  CardContent,
  CardActions,
  Fab,
  Alert,
  Snackbar,
  Tabs,
  Tab,


} from '@mui/material';
import {
  PlayArrow,
  Stop,
  Settings,
  Download,
} from '@mui/icons-material';
import { useNavigate } from 'react-router-dom';
import { usePipeline } from '../hooks/usePipeline';
import { ExecutionMode, PipelineStage } from '../types';
import FileUpload from '../components/FileUpload';
import PipelineProgress from '../components/PipelineProgress';
import CodeViewer from '../components/CodeViewer';
import TestResults from '../components/TestResults';
import ConfigModal, { ConfigValues } from '../components/ConfigModal';
import DownloadModal from '../components/DownloadModal';
import { apiService } from '../services/api';

interface TabPanelProps {
  children?: React.ReactNode;
  index: number;
  value: number;
}

const TabPanel: React.FC<TabPanelProps> = ({ children, value, index }) => {
  return (
    <div hidden={value !== index}>
      {value === index && <Box sx={{ p: 3 }}>{children}</Box>}
    </div>
  );
};

const Dashboard: React.FC = () => {
  const navigate = useNavigate();
  const [requirements, setRequirements] = useState<string>('');
  const [executionMode, setExecutionMode] = useState<ExecutionMode>(ExecutionMode.AUTOMATIC);
  const [pipelineConfig, setPipelineConfig] = useState<ConfigValues>({
    executionMode: ExecutionMode.AUTOMATIC,
    maxRetries: 3,
    timeoutSeconds: 30,
    enableScreenshots: true,
    browserType: 'chromium',
    headless: true,
    apiKey: '',
  });
  const [configModalOpen, setConfigModalOpen] = useState<boolean>(false);
  const [downloadsModalOpen, setDownloadsModalOpen] = useState<boolean>(false);
  const [availableDownloads, setAvailableDownloads] = useState<Record<string, string[]>>({});
  const [tabValue, setTabValue] = useState<number>(0);
  const [snackbar, setSnackbar] = useState<{ open: boolean; message: string; severity: 'success' | 'error' | 'info' }>({
    open: false,
    message: '',
    severity: 'info',
  });

  const {
    executePipeline,
    cancelPipeline,
    pipelineResult,
    statusUpdate,
    loading,
    error,
  } = usePipeline();

  // Show snackbar for errors
  useEffect(() => {
    if (error) {
      setSnackbar({
        open: true,
        message: error,
        severity: 'error',
      });
    }
  }, [error]);

  // Load available downloads when pipeline completes (successfully or with failures)
  useEffect(() => {
    console.log('Status update changed:', statusUpdate);
    // Load downloads when pipeline completes or fails (some stages might have succeeded)
    if ((statusUpdate?.status === 'completed' || statusUpdate?.status === 'failed') && statusUpdate.executionId) {
      console.log('Triggering download load for status:', statusUpdate.status);
      loadAvailableDownloads(statusUpdate.executionId);
    }
  }, [statusUpdate]);

  const loadAvailableDownloads = async (executionId: string) => {
    try {
      console.log('Loading available downloads for execution:', executionId);
      const response = await apiService.getAvailableDownloads(executionId);
      console.log('Download API response:', response);
      if (response.success && response.data) {
        console.log('Available downloads:', response.data);
        setAvailableDownloads(response.data);
      } else {
        console.log('No downloads available or API error:', response);
      }
    } catch (err) {
      console.error('Failed to load available downloads:', err);
    }
  };

  const handleExecutePipeline = async () => {
    if (!requirements.trim()) {
      setSnackbar({
        open: true,
        message: 'Please provide requirements before starting the pipeline',
        severity: 'error',
      });
      return;
    }

    try {
      const config = {
        headless: pipelineConfig.headless,
        timeout: pipelineConfig.timeoutSeconds * 1000, // Convert to milliseconds
        screenshot: pipelineConfig.enableScreenshots ? "only-on-failure" : "off",
        browser: pipelineConfig.browserType,
      };
      
      console.log('Executing pipeline with config:', config);
      await executePipeline(requirements, executionMode, config);
      setSnackbar({
        open: true,
        message: 'Pipeline started successfully',
        severity: 'success',
      });
    } catch (err) {
      // Error is already handled by the hook
    }
  };

  const handleCancelPipeline = async () => {
    try {
      await cancelPipeline();
      setSnackbar({
        open: true,
        message: 'Pipeline cancelled',
        severity: 'info',
      });
    } catch (err) {
      // Error is already handled by the hook
    }
  };

  const handleConfigSave = (config: ConfigValues) => {
    setExecutionMode(config.executionMode);
    setPipelineConfig(config);
    
    // Save configuration to localStorage for use in PipelineExecution page
    localStorage.setItem('pipelineConfig', JSON.stringify(config));
    
    setSnackbar({
      open: true,
      message: 'Configuration saved',
      severity: 'success',
    });
    
    // If human-in-the-loop mode is selected, navigate to pipeline execution page
    if (config.executionMode === ExecutionMode.HUMAN_IN_LOOP) {
      navigate('/pipeline-execution');
    }
  };

  const handleDownload = (fileType: string, filename: string) => {
    if (statusUpdate?.executionId) {
      const url = apiService.getDownloadUrl(fileType, statusUpdate.executionId, filename);
      window.open(url, '_blank');
    }
  };

  const handleDownloadAll = () => {
    if (statusUpdate?.executionId) {
      const url = apiService.getZipDownloadUrl(statusUpdate.executionId);
      window.open(url, '_blank');
    }
  };

  const isRunning = statusUpdate?.status === 'running' || loading;
  const canExecute = requirements.trim() && !isRunning;

  // Get current stage statuses
  const getStageStatuses = () => {
    const statuses: Record<PipelineStage, any> = {
      [PipelineStage.REQUIREMENTS_ANALYSIS]: 'pending',
      [PipelineStage.TEST_CASES]: 'pending',
      [PipelineStage.CUCUMBER_FILES]: 'pending',
      [PipelineStage.JAVASCRIPT_FILES]: 'pending',
      [PipelineStage.EXECUTION]: 'pending',
    };

    if (pipelineResult?.stages) {
      pipelineResult.stages.forEach((stage) => {
        statuses[stage.stage] = stage.success ? 'completed' : 'failed';
      });
    }

    if (statusUpdate && statusUpdate.currentStage) {
      // Map backend stage names to frontend enum values
      const stageMapping: Record<string, PipelineStage> = {
        'requirements-analysis': PipelineStage.REQUIREMENTS_ANALYSIS,
        'test-cases': PipelineStage.TEST_CASES,
        'cucumber-files': PipelineStage.CUCUMBER_FILES,
        'javascript-files': PipelineStage.JAVASCRIPT_FILES,
        'execution': PipelineStage.EXECUTION,
      };
      
      const frontendStage = stageMapping[statusUpdate.currentStage];
      if (frontendStage) {
        // Map backend status to frontend status
        let frontendStatus = 'pending';
        if (statusUpdate.status === 'running') {
          frontendStatus = 'running';
        } else if (statusUpdate.status === 'completed') {
          frontendStatus = 'completed';
        } else if (statusUpdate.status === 'failed') {
          frontendStatus = 'failed';
        }
        
        statuses[frontendStage] = frontendStatus;
      }
    }

    return statuses;
  };

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        E2E Testing Pipeline Dashboard
      </Typography>

      <Grid container spacing={3}>
        {/* Left Panel - Input and Configuration */}
        <Grid item xs={12} md={4}>
          <Paper elevation={2} sx={{ p: 3, mb: 3 }}>
            <Typography variant="h6" gutterBottom>
              Requirements Input
            </Typography>
            <FileUpload
              onFileLoaded={setRequirements}
              acceptedFileTypes={['.txt', '.md']}
            />
            <Typography variant="body2" color="text.secondary" gutterBottom>
              Or paste your requirements directly:
            </Typography>
            <textarea
              value={requirements}
              onChange={(e) => setRequirements(e.target.value)}
              placeholder="Enter your application requirements here..."
              style={{
                width: '100%',
                minHeight: '200px',
                padding: '12px',
                border: '1px solid #ccc',
                borderRadius: '4px',
                fontFamily: 'inherit',
                fontSize: '14px',
                resize: 'vertical',
              }}
            />
          </Paper>

          <Card elevation={2}>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Execution Mode
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {executionMode === ExecutionMode.AUTOMATIC
                  ? 'Automatic - Pipeline will run without human intervention'
                  : 'Human-in-the-loop - You will review each stage'}
              </Typography>
            </CardContent>
            <CardActions>
              <Button
                variant="contained"
                startIcon={<PlayArrow />}
                onClick={handleExecutePipeline}
                disabled={!canExecute}
                fullWidth
              >
                {isRunning ? 'Running...' : 'Start Pipeline'}
              </Button>
              {isRunning && (
                <Button
                  variant="outlined"
                  startIcon={<Stop />}
                  onClick={handleCancelPipeline}
                  color="error"
                >
                  Cancel
                </Button>
              )}
            </CardActions>
          </Card>
        </Grid>

        {/* Right Panel - Progress and Results */}
        <Grid item xs={12} md={8}>
          {(statusUpdate || pipelineResult) && (
            <PipelineProgress
              currentStage={statusUpdate?.currentStage ? (() => {
                const stageMapping: Record<string, PipelineStage> = {
                  'requirements-analysis': PipelineStage.REQUIREMENTS_ANALYSIS,
                  'test-cases': PipelineStage.TEST_CASES,
                  'cucumber-files': PipelineStage.CUCUMBER_FILES,
                  'javascript-files': PipelineStage.JAVASCRIPT_FILES,
                  'execution': PipelineStage.EXECUTION,
                };
                return stageMapping[statusUpdate.currentStage] || null;
              })() : null}
              stageStatuses={getStageStatuses()}
              progress={statusUpdate?.progress || 0}
            />
          )}

          {pipelineResult && (
            <Paper elevation={2} sx={{ mb: 3 }}>
              <Tabs value={tabValue} onChange={(_, newValue) => setTabValue(newValue)}>
                <Tab label="Requirements Analysis" />
                <Tab label="Test Cases" />
                <Tab label="Cucumber Features" />
                <Tab label="JavaScript Code" />
                <Tab label="Test Results" />
              </Tabs>

              <TabPanel value={tabValue} index={0}>
                {pipelineResult?.stages?.find(s => s.stage === PipelineStage.REQUIREMENTS_ANALYSIS)?.output && (
                  <CodeViewer
                    code={JSON.stringify(pipelineResult.stages.find(s => s.stage === PipelineStage.REQUIREMENTS_ANALYSIS)?.output, null, 2)}
                    language="json"
                    fileName="requirements_analysis.json"
                  />
                )}
              </TabPanel>

              <TabPanel value={tabValue} index={1}>
                {pipelineResult?.stages?.find(s => s.stage === PipelineStage.TEST_CASES)?.output && (
                  <CodeViewer
                    code={JSON.stringify(pipelineResult.stages.find(s => s.stage === PipelineStage.TEST_CASES)?.output, null, 2)}
                    language="json"
                    fileName="test_cases.json"
                  />
                )}
              </TabPanel>

              <TabPanel value={tabValue} index={2}>
                {pipelineResult?.stages?.find(s => s.stage === PipelineStage.CUCUMBER_FILES)?.output?.map((file: any, index: number) => (
                  <CodeViewer
                    key={index}
                    code={file.content}
                    language="gherkin"
                    fileName={file.filename}
                    onDownload={() => handleDownload('cucumber', file.filename)}
                  />
                ))}
              </TabPanel>

              <TabPanel value={tabValue} index={3}>
                {pipelineResult?.stages?.find(s => s.stage === PipelineStage.JAVASCRIPT_FILES)?.output?.map((file: any, index: number) => (
                  <CodeViewer
                    key={index}
                    code={file.code}
                    language="javascript"
                    fileName={file.filename}
                    onDownload={() => handleDownload('javascript', file.filename)}
                  />
                ))}
              </TabPanel>

              <TabPanel value={tabValue} index={4}>
                {pipelineResult?.stages?.find(s => s.stage === PipelineStage.EXECUTION)?.output && (
                  <TestResults
                    results={pipelineResult.stages.find(s => s.stage === PipelineStage.EXECUTION)?.output}
                  />
                )}
              </TabPanel>
            </Paper>
          )}
        </Grid>
      </Grid>

      {/* Floating Action Buttons */}
      <Box sx={{ position: 'fixed', bottom: 16, right: 16, display: 'flex', flexDirection: 'column', gap: 1 }}>
        <Fab color="primary" onClick={() => setConfigModalOpen(true)}>
          <Settings />
        </Fab>
        {(() => {
          const shouldShow = (pipelineResult?.success || statusUpdate?.status === 'completed' || statusUpdate?.status === 'failed') && Object.keys(availableDownloads).length > 0;
          console.log('Download FAB visibility check:', {
            pipelineSuccess: pipelineResult?.success,
            statusUpdate: statusUpdate?.status,
            availableDownloadsCount: Object.keys(availableDownloads).length,
            availableDownloads,
            shouldShow
          });
          return shouldShow;
        })() && (
          <Fab color="secondary" onClick={() => setDownloadsModalOpen(true)}>
            <Download />
          </Fab>
        )}
      </Box>

      {/* Configuration Modal */}
      <ConfigModal
        open={configModalOpen}
        onClose={() => setConfigModalOpen(false)}
        onSave={handleConfigSave}
        initialValues={pipelineConfig}
      />

      {/* Downloads Modal */}
      <DownloadModal
        open={downloadsModalOpen}
        onClose={() => setDownloadsModalOpen(false)}
        availableDownloads={availableDownloads}
        onDownload={handleDownload}
        onDownloadAll={handleDownloadAll}
      />

      {/* Snackbar for notifications */}
      <Snackbar
        open={snackbar.open}
        autoHideDuration={6000}
        onClose={() => setSnackbar({ ...snackbar, open: false })}
      >
        <Alert severity={snackbar.severity} onClose={() => setSnackbar({ ...snackbar, open: false })}>
          {snackbar.message}
        </Alert>
      </Snackbar>
    </Box>
  );
};

export default Dashboard;