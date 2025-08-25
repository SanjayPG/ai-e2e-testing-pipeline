import React, { useState, useCallback } from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  Box,
  Typography,
  Card,
  CardContent,
  LinearProgress,
  Chip,
  IconButton,
} from '@mui/material';
import {
  Download as DownloadIcon,
  Upload as UploadIcon,
  Close as CloseIcon,
  CheckCircle as ApproveIcon,
  Edit as ModifyIcon,
  Refresh as RegenerateIcon,
} from '@mui/icons-material';
import { useDropzone } from 'react-dropzone';

interface ReviewRequest {
  review_id: string;
  execution_id: string;
  stage: string;
  content: any;
  prompt: string;
  timestamp: string;
}

interface EnhancedReviewModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (decision: 'approve' | 'modify' | 'regenerate', feedback?: string, uploadedFiles?: File[]) => void;
  reviewRequest: ReviewRequest;
  loading?: boolean;
}

const EnhancedReviewModal: React.FC<EnhancedReviewModalProps> = ({
  open,
  onClose,
  onSubmit,
  reviewRequest,
  loading = false,
}) => {
  const [uploadedFiles, setUploadedFiles] = useState<File[]>([]);
  const [feedback, setFeedback] = useState('');
  const [downloadProgress, setDownloadProgress] = useState(false);

  // Stage-specific configuration
  const getStageConfig = (stage: string) => {
    const configs = {
      requirements: {
        title: 'Requirements Analysis Review',
        downloadFileName: 'requirements-analysis.txt',
        acceptedFiles: '.txt',
        description: 'Review the analyzed requirements and provide feedback',
        allowUpload: true,
      },
      user_input: {
        title: 'Requirements Analysis Review',
        downloadFileName: 'requirements-analysis.txt',
        acceptedFiles: '.txt',
        description: 'Review the analyzed requirements and provide feedback',
        allowUpload: true,
      },
      test_cases: {
        title: 'Test Cases Review',
        downloadFileName: 'test-cases.txt',
        acceptedFiles: '.txt',
        description: 'Review the generated test cases for completeness and accuracy',
        allowUpload: true,
      },
      gherkin: {
        title: 'Gherkin Features Review',
        downloadFileName: 'features.feature',
        acceptedFiles: '.feature',
        description: 'Review the Gherkin feature files and scenarios',
        allowUpload: true,
      },
      gherkin_features: {
        title: 'Gherkin Features Review',
        downloadFileName: 'features.feature',
        acceptedFiles: '.feature',
        description: 'Review the Gherkin feature files and scenarios',
        allowUpload: true,
      },
      javascript: {
        title: 'JavaScript Code Review',
        downloadFileName: 'playwright-tests.zip',
        acceptedFiles: '.js,.spec.js,.zip',
        description: 'Review the generated Playwright test code',
        allowUpload: true,
      },
      javascript_code: {
        title: 'JavaScript Code Review',
        downloadFileName: 'playwright-tests.zip',
        acceptedFiles: '.js,.spec.js,.zip',
        description: 'Review the generated Playwright test code',
        allowUpload: true,
      },
      results: {
        title: 'Test Execution Complete',
        downloadFileName: 'test-results.zip',
        acceptedFiles: '',
        description: 'Test execution completed. Download the results for analysis.',
        allowUpload: false,
      },
      test_results: {
        title: 'Test Execution Complete',
        downloadFileName: 'test-results.zip',
        acceptedFiles: '',
        description: 'Test execution completed. Download the results for analysis.',
        allowUpload: false,
      },
    };
    return configs[stage as keyof typeof configs] || configs.requirements;
  };

  const stageConfig = getStageConfig(reviewRequest.stage);

  // File upload handling
  const onDrop = useCallback((acceptedFiles: File[]) => {
    setUploadedFiles(acceptedFiles);
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: stageConfig.acceptedFiles ? {
      'text/plain': ['.txt'],
      'application/javascript': ['.js'],
      'text/gherkin': ['.feature'],
      'application/zip': ['.zip'],
    } : {},
    disabled: !stageConfig.allowUpload,
  });

  // Download handler
  const handleDownload = async () => {
    setDownloadProgress(true);
    try {
      // Map stage names for download endpoints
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
      
      const downloadStage = stageMapping[reviewRequest.stage] || reviewRequest.stage;
      
      const response = await fetch(
        `/api/v1/downloads/stage/${reviewRequest.execution_id}/${downloadStage}`,
        { method: 'GET' }
      );
      
      if (response.ok) {
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = stageConfig.downloadFileName;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
      } else {
        console.error('Download failed:', response.statusText);
      }
    } catch (error) {
      console.error('Download error:', error);
    } finally {
      setDownloadProgress(false);
    }
  };

  // Decision handlers
  const handleApprove = () => {
    onSubmit('approve', feedback);
  };

  const handleModify = () => {
    if (uploadedFiles.length === 0) {
      // This shouldn't happen since button is disabled, but just in case
      alert('Please upload modified files before selecting MODIFY');
      return;
    }
    onSubmit('modify', feedback, uploadedFiles);
  };

  const handleRegenerate = () => {
    onSubmit('regenerate', feedback);
  };

  // Content preview based on stage
  const renderContentPreview = () => {
    const { content } = reviewRequest;
    
    switch (reviewRequest.stage) {
      case 'requirements':
      case 'user_input':
        return (
          <Box>
            <Typography variant="h6" gutterBottom>Requirements Analysis Summary</Typography>
            <Typography variant="body2" color="text.secondary">
              {content.summary || 'Requirements have been analyzed and structured.'}
            </Typography>
          </Box>
        );
      
      case 'test_cases':
        return (
          <Box>
            <Typography variant="h6" gutterBottom>Test Cases Summary</Typography>
            <Box sx={{ display: 'flex', gap: 1, mb: 2 }}>
              <Chip label={`${content.test_cases?.length || 0} Test Cases`} color="primary" />
              <Chip label={`Coverage: ${content.coverage_analysis?.coverage_score || 'N/A'}%`} color="secondary" />
            </Box>
            <Typography variant="body2" color="text.secondary">
              Generated comprehensive test cases covering positive, negative, and edge cases.
            </Typography>
          </Box>
        );
      
      case 'gherkin':
        return (
          <Box>
            <Typography variant="h6" gutterBottom>Gherkin Features Summary</Typography>
            <Box sx={{ display: 'flex', gap: 1, mb: 2 }}>
              <Chip label={`${content.cucumber_files?.length || 0} Feature Files`} color="primary" />
              <Chip label={`${content.total_scenarios || 0} Scenarios`} color="secondary" />
            </Box>
            <Typography variant="body2" color="text.secondary">
              Test cases have been converted to Gherkin format with proper BDD structure.
            </Typography>
          </Box>
        );
      
      case 'javascript':
        return (
          <Box>
            <Typography variant="h6" gutterBottom>JavaScript Code Summary</Typography>
            <Box sx={{ display: 'flex', gap: 1, mb: 2 }}>
              <Chip label={`${content.javascript_files?.length || 0} JS Files`} color="primary" />
              <Chip label="Playwright Framework" color="secondary" />
            </Box>
            <Typography variant="body2" color="text.secondary">
              Executable Playwright test code has been generated from Gherkin features.
            </Typography>
          </Box>
        );
      
      case 'results':
        return (
          <Box>
            <Typography variant="h6" gutterBottom>Test Execution Results</Typography>
            <Box sx={{ display: 'flex', gap: 1, mb: 2 }}>
              <Chip 
                label={`${content.execution_result?.passed_tests || 0} Passed`} 
                color="success" 
              />
              <Chip 
                label={`${content.execution_result?.failed_tests || 0} Failed`} 
                color="error" 
              />
              <Chip 
                label={`${content.execution_result?.execution_time || 0}s`} 
                color="info" 
              />
            </Box>
            <Typography variant="body2" color="text.secondary">
              🎉 Pipeline completed! Test execution finished successfully. Download the results to analyze test outcomes.
            </Typography>
          </Box>
        );
      
      default:
        return (
          <Typography variant="body2" color="text.secondary">
            Content ready for review.
          </Typography>
        );
    }
  };

  return (
    <Dialog 
      open={open} 
      onClose={(event, reason) => {
        // For test results stage, prevent closing on backdrop click
        if ((reviewRequest.stage === 'results' || reviewRequest.stage === 'test_results') && reason === 'backdropClick') {
          return;
        }
        onClose();
      }}
      maxWidth="md" 
      fullWidth
      disableEscapeKeyDown={false}
      PaperProps={{
        sx: { minHeight: '600px' }
      }}
    >
      <DialogTitle sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h5">{stageConfig.title}</Typography>
        <IconButton onClick={onClose} size="small">
          <CloseIcon />
        </IconButton>
      </DialogTitle>

      <DialogContent dividers>
        {loading && <LinearProgress sx={{ mb: 2 }} />}
        
        {/* Content Preview Section */}
        <Card sx={{ mb: 3 }}>
          <CardContent>
            <Typography variant="h6" gutterBottom color="primary">
              📄 Content Preview
            </Typography>
            {renderContentPreview()}
          </CardContent>
        </Card>

        {/* Download Section */}
        <Card sx={{ mb: 3 }}>
          <CardContent>
            <Typography variant="h6" gutterBottom color="primary">
              🔽 Download Files
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
              Download the generated content to review and edit in your preferred editor.
            </Typography>
            <Button
              variant="contained"
              startIcon={<DownloadIcon />}
              onClick={handleDownload}
              disabled={downloadProgress}
              size="large"
            >
              {downloadProgress ? 'Downloading...' : `Download ${stageConfig.downloadFileName}`}
            </Button>
          </CardContent>
        </Card>

        {/* Upload Section */}
        {stageConfig.allowUpload && (
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom color="primary">
                🔼 Upload Modified Files
              </Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
                Upload your modified files if you want to use custom changes.
              </Typography>
              
              <Box
                {...getRootProps()}
                sx={{
                  border: '2px dashed',
                  borderColor: isDragActive ? 'primary.main' : 'grey.300',
                  borderRadius: 2,
                  p: 3,
                  textAlign: 'center',
                  cursor: 'pointer',
                  bgcolor: isDragActive ? 'action.hover' : 'background.paper',
                  '&:hover': {
                    bgcolor: 'action.hover',
                  },
                }}
              >
                <input {...getInputProps()} />
                <UploadIcon sx={{ fontSize: 48, color: 'text.secondary', mb: 1 }} />
                <Typography variant="body1" gutterBottom>
                  {isDragActive
                    ? 'Drop the files here...'
                    : 'Drag & drop files here, or click to select'}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  Accepted formats: {stageConfig.acceptedFiles}
                </Typography>
              </Box>

              {uploadedFiles.length > 0 && (
                <Box sx={{ mt: 2 }}>
                  <Typography variant="subtitle2" gutterBottom>
                    Uploaded Files:
                  </Typography>
                  {uploadedFiles.map((file, index) => (
                    <Chip
                      key={index}
                      label={`${file.name} (${(file.size / 1024).toFixed(1)} KB)`}
                      onDelete={() => {
                        setUploadedFiles(files => files.filter((_, i) => i !== index));
                      }}
                      sx={{ mr: 1, mb: 1 }}
                    />
                  ))}
                </Box>
              )}
            </CardContent>
          </Card>
        )}

        {/* Feedback Section */}
        <Card>
          <CardContent>
            <Typography variant="h6" gutterBottom color="primary">
              💬 Feedback (Optional)
            </Typography>
            <textarea
              value={feedback}
              onChange={(e) => setFeedback(e.target.value)}
              placeholder="Provide any feedback or instructions for regeneration..."
              style={{
                width: '100%',
                minHeight: '100px',
                padding: '12px',
                border: '1px solid #ccc',
                borderRadius: '4px',
                fontFamily: 'inherit',
                fontSize: '14px',
                resize: 'vertical',
              }}
            />
          </CardContent>
        </Card>
      </DialogContent>

      <DialogActions sx={{ p: 3, gap: 1 }}>
        {/* For test results stage, only show close button */}
        {(reviewRequest.stage === 'results' || reviewRequest.stage === 'test_results') ? (
          <Button
            variant="contained"
            color="primary"
            onClick={onClose}
            disabled={loading}
            size="large"
          >
            Close
          </Button>
        ) : (
          <>
            <Button
              variant="contained"
              color="success"
              startIcon={<ApproveIcon />}
              onClick={handleApprove}
              disabled={loading}
              size="large"
            >
              APPROVE
            </Button>
            
            {stageConfig.allowUpload && (
              <Button
                variant="contained"
                color="primary"
                startIcon={<ModifyIcon />}
                onClick={handleModify}
                disabled={loading || uploadedFiles.length === 0}
                size="large"
                title={uploadedFiles.length === 0 ? "Please upload files first" : "Submit modifications"}
              >
                MODIFY {uploadedFiles.length === 0 && "(Upload files first)"}
              </Button>
            )}
            
            <Button
              variant="contained"
              color="warning"
              startIcon={<RegenerateIcon />}
              onClick={handleRegenerate}
              disabled={loading}
              size="large"
            >
              REGENERATE
            </Button>
            
            <Button
              variant="outlined"
              onClick={onClose}
              disabled={loading}
              size="large"
            >
              Cancel
            </Button>
          </>
        )}
      </DialogActions>
    </Dialog>
  );
};

export default EnhancedReviewModal;