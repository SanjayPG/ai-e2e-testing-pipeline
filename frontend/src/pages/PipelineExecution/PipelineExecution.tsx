import React, { useState, useEffect } from 'react';
import {
  Box,
  Grid,
  Card,
  CardContent,
  Typography,
  Button,
  TextField,
  Alert,
  Stepper,
  Step,
  StepLabel,
  StepContent,
  Chip,
  LinearProgress,
} from '@mui/material';
import { ExecutionMode } from '../../types';
import {
  PlayArrow as PlayArrowIcon,
  Stop as StopIcon,
  Download as DownloadIcon,
  GetApp as GetAppIcon,
} from '@mui/icons-material';
import { usePipeline } from '../../contexts/PipelineContext';
import { useWebSocket } from '../../contexts/WebSocketContext';
import EnhancedReviewModal from '../../components/HumanReview/EnhancedReviewModal';
import { apiService } from '../../services/api';
import FileUploadZone from '../../components/FileUpload/FileUploadZone';
import PipelineProgressCard from '../../components/Pipeline/PipelineProgressCard';
import PipelineStagesCard from '../../components/Pipeline/PipelineStagesCard';
import DownloadModal from '../../components/DownloadModal';

const PipelineExecution: React.FC = () => {
  const [activeStep, setActiveStep] = useState(0);
  const [requirements, setRequirements] = useState('');
  const [executionMode] = useState(ExecutionMode.HUMAN_IN_LOOP);
  const [error, setError] = useState<string | null>(null);
  const [pipelineConfig, setPipelineConfig] = useState({
    headless: true,
    timeoutSeconds: 30,
    enableScreenshots: true,
    browserType: 'chromium' as 'chromium' | 'firefox' | 'webkit',
  });

  const [downloadModalOpen, setDownloadModalOpen] = useState(false);
  const [availableDownloads, setAvailableDownloads] = useState<Record<string, string[]>>({});

  // Review modal state
  const [reviewModalOpen, setReviewModalOpen] = useState(false);
  const [currentReview, setCurrentReview] = useState<any>(null);
  const [, setReviewStage] = useState<'requirements' | 'test-cases' | 'gherkin' | 'javascript' | 'results'>('requirements');
  const [isSubmittingReview, setIsSubmittingReview] = useState(false);

  const { startPipeline, cancelPipeline, isExecuting, pipelineStatus, currentPipeline } = usePipeline();
  const { pipelineProgress, currentReviewRequest, connect } = useWebSocket();

  const handleFileUpload = (file: File, content: string) => {
    setRequirements(content);
    setError(null);
    setActiveStep(1);
  };

  const handleNext = () => {
    setActiveStep((prevActiveStep) => prevActiveStep + 1);
  };

  const handleBack = () => {
    setActiveStep((prevActiveStep) => prevActiveStep - 1);
  };

  // Load saved configuration on component mount
  useEffect(() => {
    const savedConfig = localStorage.getItem('pipelineConfig');
    if (savedConfig) {
      try {
        const config = JSON.parse(savedConfig);
        setPipelineConfig({
          headless: config.headless ?? true,
          timeoutSeconds: config.timeoutSeconds ?? 30,
          enableScreenshots: config.enableScreenshots ?? true,
          browserType: config.browserType ?? 'chromium',
        });
      } catch (e) {
        console.warn('Failed to parse saved pipeline config, using defaults');
      }
    }
  }, []);

  const handleStartPipeline = async () => {
    if (!requirements.trim()) {
      setError('Please provide requirements before starting the pipeline.');
      return;
    }

    try {
      setError(null);
      
      const config = {
        headless: pipelineConfig.headless,
        timeout: pipelineConfig.timeoutSeconds * 1000, // Convert to milliseconds
        screenshot: pipelineConfig.enableScreenshots ? "only-on-failure" : "off",
        browser: pipelineConfig.browserType,
      };
      
      console.log('Executing pipeline with config:', config);
      await startPipeline(requirements, executionMode, config);
      handleNext();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start pipeline');
    }
  };

  const handleCancelPipeline = async () => {
    try {
      await cancelPipeline();
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to cancel pipeline');
    }
  };

  const handleReset = () => {
    setActiveStep(0);
    setRequirements('');
    setError(null);
    setAvailableDownloads({});
  };

  // Load available downloads when pipeline completes
  useEffect(() => {
    const loadAvailableDownloads = async () => {
      if (currentPipeline?.execution_id && !isExecuting) {
        try {
          const response = await apiService.getAvailableDownloads(currentPipeline.execution_id);
          if (response.success && response.data) {
            setAvailableDownloads(response.data);
          }
        } catch (err) {
          console.error('Failed to load available downloads:', err);
        }
      }
    };

    loadAvailableDownloads();
  }, [currentPipeline?.execution_id, isExecuting]);

  // Handle review requests from WebSocket
  useEffect(() => {
    if (currentReviewRequest) {
      setCurrentReview(currentReviewRequest);

      // Map backend stage names to frontend stage names
      const stageMapping: Record<string, 'requirements' | 'test-cases' | 'gherkin' | 'javascript' | 'results'> = {
        'user_input': 'requirements',
        'requirements': 'requirements',
        'test_cases': 'test-cases',
        'test-cases': 'test-cases',
        'gherkin': 'gherkin',
        'cucumber': 'gherkin',
        'javascript': 'javascript',
        'results': 'results',
        'execution': 'results'
      };

      const mappedStage = stageMapping[currentReviewRequest.stage] || 'requirements';
      setReviewStage(mappedStage);
      setReviewModalOpen(true);
    }
  }, [currentReviewRequest]);

  // Connect to execution-specific WebSocket when pipeline starts
  useEffect(() => {
    if (currentPipeline?.execution_id) {
      console.log('Connecting to execution-specific WebSocket:', currentPipeline.execution_id);
      connect(currentPipeline.execution_id);
    }
  }, [currentPipeline?.execution_id, connect]);

  // Auto-advance to execution step when Human-in-the-Loop mode is selected
  useEffect(() => {
    if (executionMode === ExecutionMode.HUMAN_IN_LOOP && activeStep === 1 && requirements.trim()) {
      // Small delay to let user see the selection, then auto-advance
      const timer = setTimeout(() => {
        setActiveStep(2); // Go directly to execution step
      }, 500);
      return () => clearTimeout(timer);
    }
  }, [executionMode, activeStep, requirements]);

  const handleDownload = (fileType: string, filename: string) => {
    if (currentPipeline?.execution_id) {
      const downloadUrl = apiService.getDownloadUrl(fileType, currentPipeline.execution_id, filename);
      window.open(downloadUrl, '_blank');
    }
  };

  const handleDownloadAll = () => {
    if (currentPipeline?.execution_id) {
      const zipUrl = apiService.getZipDownloadUrl(currentPipeline.execution_id);
      window.open(zipUrl, '_blank');
    }
  };

  const handleOpenDownloadModal = () => {
    setDownloadModalOpen(true);
  };

  const handleCloseDownloadModal = () => {
    setDownloadModalOpen(false);
  };

  const getDownloadCount = () => {
    return Object.values(availableDownloads).reduce((total, files) => total + files.length, 0);
  };

  const handleReviewSubmit = async (decision: 'approve' | 'modify' | 'regenerate', feedback?: string, uploadedFiles?: File[]) => {
    if (!currentReview) return;
    
    setIsSubmittingReview(true);
    try {
      let modified_content = null;

      // If user uploaded files, process them
      if (decision === 'modify' && uploadedFiles && uploadedFiles.length > 0) {
        // First upload the files
        const formData = new FormData();
        uploadedFiles.forEach(file => {
          formData.append('files', file);
        });
        formData.append('review_id', currentReview.review_id);

        // Map stage names for upload endpoints (same as download mapping)
        const stageMapping: Record<string, string> = {
          'user_input': 'requirements',
          'test_cases': 'test_cases',
          'gherkin': 'gherkin',
          'gherkin_features': 'gherkin',
          'javascript': 'javascript',
          'javascript_code': 'javascript',
          'results': 'results',
          'test_results': 'results'
        };
        
        const uploadStage = stageMapping[currentReview.stage] || currentReview.stage;
        
        const uploadResponse = await fetch(`/api/v1/downloads/upload/${currentReview.execution_id}/${uploadStage}`, {
          method: 'POST',
          body: formData,
        });

        if (!uploadResponse.ok) {
          const errorText = await uploadResponse.text();
          console.error('Failed to upload files:', uploadResponse.status, errorText);
          alert(`Failed to upload files: ${uploadResponse.status} - ${errorText}`);
          return;
        }

        const uploadResult = await uploadResponse.json();
        modified_content = uploadResult;
      }

      // Submit the review decision
      const response = await fetch('/api/v1/review/submit-review', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          review_id: currentReview.review_id,
          decision,
          feedback: feedback || '',
          modified_content,
        }),
      });

      if (response.ok) {
        setReviewModalOpen(false);
        setCurrentReview(null);
      } else {
        const errorText = await response.text();
        console.error('Failed to submit review:', response.status, errorText);
        alert(`Failed to submit review: ${response.status} - ${errorText}`);
        // Don't close the modal on error - let user try again
      }
    } catch (error) {
      console.error('Error submitting review:', error);
      alert(`Error submitting review: ${error instanceof Error ? error.message : 'Unknown error'}`);
      // Don't close the modal on error - let user try again
    } finally {
      setIsSubmittingReview(false);
    }
  };

  return (
    <Box sx={{ flexGrow: 1 }}>
      <Typography variant="h4" gutterBottom>
        Pipeline Execution
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      <Grid container spacing={3}>
        <Grid item xs={12} md={8}>
          <Card>
            <CardContent>
              <Stepper activeStep={activeStep} orientation="vertical">
                <Step>
                  <StepLabel>Upload Requirements</StepLabel>
                  <StepContent>
                    <Typography variant="body2" color="text.secondary" gutterBottom>
                      Upload a requirements file or enter requirements manually.
                    </Typography>

                    <Box sx={{ mb: 2 }}>
                      <FileUploadZone
                        onFileUpload={handleFileUpload}
                        acceptedFileTypes={['.txt', '.md', '.doc', '.docx']}
                        maxFileSize={10 * 1024 * 1024} // 10MB
                      />
                    </Box>

                    <TextField
                      fullWidth
                      multiline
                      rows={8}
                      label="Requirements"
                      value={requirements}
                      onChange={(e) => setRequirements(e.target.value)}
                      placeholder="Enter your requirements here..."
                      sx={{ mb: 2 }}
                    />

                    <Box sx={{ mb: 1 }}>
                      <Button
                        variant="contained"
                        onClick={handleNext}
                        disabled={!requirements.trim()}
                        sx={{ mt: 1, mr: 1 }}
                      >
                        Continue
                      </Button>
                    </Box>
                  </StepContent>
                </Step>

                <Step>
                  <StepLabel>Configure Pipeline</StepLabel>
                  <StepContent>
                    <Typography variant="body2" color="text.secondary" gutterBottom>
                      Configure pipeline execution settings.
                    </Typography>

                    <Alert severity="info" sx={{ mb: 2 }}>
                      <Typography variant="body2">
                        <strong>Human-in-the-Loop Mode:</strong> You will be prompted to review and approve each stage of the pipeline.
                      </Typography>
                    </Alert>

                    <Box sx={{ mb: 2, p: 2, bgcolor: 'background.paper', borderRadius: 1, border: '1px solid', borderColor: 'divider' }}>
                      <Typography variant="subtitle2" gutterBottom>
                        Configuration Settings:
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        • Browser: {pipelineConfig.browserType}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        • Headless Mode: {pipelineConfig.headless ? 'Yes' : 'No'}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        • Screenshots: {pipelineConfig.enableScreenshots ? 'Enabled' : 'Disabled'}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        • Timeout: {pipelineConfig.timeoutSeconds}s
                      </Typography>
                    </Box>

                    <Box sx={{ mb: 1 }}>
                      {executionMode === ExecutionMode.HUMAN_IN_LOOP && requirements.trim() ? (
                        <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
                          <Typography variant="body2" color="primary">
                            Auto-advancing to execution...
                          </Typography>
                          <LinearProgress sx={{ flexGrow: 1, maxWidth: 200 }} />
                        </Box>
                      ) : (
                        <>
                          <Button
                            variant="contained"
                            onClick={handleNext}
                            sx={{ mt: 1, mr: 1 }}
                          >
                            Continue
                          </Button>
                          <Button
                            onClick={handleBack}
                            sx={{ mt: 1, mr: 1 }}
                          >
                            Back
                          </Button>
                        </>
                      )}
                    </Box>
                  </StepContent>
                </Step>

                <Step>
                  <StepLabel>Execute Pipeline</StepLabel>
                  <StepContent>
                    <Typography variant="body2" color="text.secondary" gutterBottom>
                      Start the pipeline execution with your configured settings.
                    </Typography>

                    <Box sx={{ mb: 2 }}>
                      {!isExecuting ? (
                        <Button
                          variant="contained"
                          startIcon={<PlayArrowIcon />}
                          onClick={handleStartPipeline}
                          color="primary"
                          size="large"
                        >
                          Start Pipeline
                        </Button>
                      ) : (
                        <Button
                          variant="contained"
                          startIcon={<StopIcon />}
                          onClick={handleCancelPipeline}
                          color="error"
                          size="large"
                        >
                          Cancel Pipeline
                        </Button>
                      )}
                    </Box>

                    <Box sx={{ mb: 1 }}>
                      <Button
                        onClick={handleBack}
                        disabled={isExecuting}
                        sx={{ mt: 1, mr: 1 }}
                      >
                        Back
                      </Button>
                    </Box>
                  </StepContent>
                </Step>

                <Step>
                  <StepLabel>Review Results</StepLabel>
                  <StepContent>
                    <Typography variant="body2" color="text.secondary" gutterBottom>
                      Review the pipeline execution results and download generated files.
                    </Typography>

                    {/* Only show success message, hide failure messages */}
                    {currentPipeline && currentPipeline.success && (
                      <Alert
                        severity="success"
                        sx={{ mb: 2 }}
                      >
                        Pipeline completed successfully
                      </Alert>
                    )}

                    {/* Download Section */}
                    {currentPipeline && getDownloadCount() > 0 && (
                      <Card sx={{ mb: 2, bgcolor: 'background.paper' }}>
                        <CardContent>
                          <Typography variant="h6" gutterBottom>
                            Generated Files
                          </Typography>
                          <Typography variant="body2" color="text.secondary" gutterBottom>
                            {getDownloadCount()} file(s) available for download
                          </Typography>

                          {/* Quick download chips for each file type */}
                          <Box sx={{ mb: 2 }}>
                            {Object.entries(availableDownloads).map(([fileType, files]) =>
                              files.length > 0 && (
                                <Chip
                                  key={fileType}
                                  label={`${fileType.charAt(0).toUpperCase() + fileType.slice(1)} (${files.length})`}
                                  variant="outlined"
                                  sx={{ mr: 1, mb: 1 }}
                                />
                              )
                            )}
                          </Box>

                          <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                            <Button
                              variant="contained"
                              startIcon={<DownloadIcon />}
                              onClick={handleOpenDownloadModal}
                              color="primary"
                            >
                              View All Downloads
                            </Button>
                            <Button
                              variant="outlined"
                              startIcon={<GetAppIcon />}
                              onClick={handleDownloadAll}
                              color="primary"
                            >
                              Download All (ZIP)
                            </Button>
                          </Box>
                        </CardContent>
                      </Card>
                    )}

                    {/* Removed "No files available" message */}

                    <Box sx={{ mb: 1 }}>
                      <Button
                        variant="contained"
                        onClick={handleReset}
                        sx={{ mt: 1, mr: 1 }}
                      >
                        Start New Pipeline
                      </Button>
                    </Box>
                  </StepContent>
                </Step>
              </Stepper>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={4}>
          {/* Pipeline Progress */}
          {(isExecuting || pipelineStatus) && (
            <Box sx={{ mb: 3 }}>
              <PipelineProgressCard
                status={pipelineStatus}
                progress={pipelineProgress}
                isExecuting={isExecuting}
              />
            </Box>
          )}

          {/* Pipeline Stages */}
          {currentPipeline && (
            <PipelineStagesCard pipeline={currentPipeline} />
          )}
        </Grid>
      </Grid>

      {/* Download Modal */}
      <DownloadModal
        open={downloadModalOpen}
        onClose={handleCloseDownloadModal}
        availableDownloads={availableDownloads}
        onDownload={handleDownload}
        onDownloadAll={handleDownloadAll}
      />

      {/* Enhanced Review Modal */}
      {reviewModalOpen && currentReview && (
        <EnhancedReviewModal
          open={reviewModalOpen}
          onClose={() => {
            if (isSubmittingReview) {
              console.log('Preventing modal close during review submission');
              return;
            }
            console.log('Review modal closing');
            setReviewModalOpen(false);
          }}
          onSubmit={handleReviewSubmit}
          reviewRequest={currentReview}
          loading={isSubmittingReview}
        />
      )}
    </Box>
  );
};

export default PipelineExecution;