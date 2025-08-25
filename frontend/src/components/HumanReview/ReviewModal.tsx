import React, { useState, useCallback } from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  Typography,
  Box,
  Tabs,
  Tab,
  TextField,
  Paper,
  Chip,
  Alert,
  Divider,
  LinearProgress,
} from '@mui/material';
import {
  CheckCircle as ApproveIcon,
  Cancel as RejectIcon,
  Edit as ModifyIcon,
  Download as DownloadIcon,
  Upload as UploadIcon,
  CloudUpload as CloudUploadIcon,
} from '@mui/icons-material';
import { useDropzone } from 'react-dropzone';

interface ReviewModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (decision: 'approve' | 'reject' | 'modify', feedback?: string, modifications?: any) => void;
  reviewRequest: {
    review_id: string;
    execution_id: string;
    stage: string;
    content: any;
    prompt: string;
    timestamp: string;
  };
  loading?: boolean;
}

interface TabPanelProps {
  children?: React.ReactNode;
  index: number;
  value: number;
}

function TabPanel(props: TabPanelProps) {
  const { children, value, index, ...other } = props;

  return (
    <div
      role="tabpanel"
      hidden={value !== index}
      id={`review-tabpanel-${index}`}
      aria-labelledby={`review-tab-${index}`}
      {...other}
    >
      {value === index && <Box sx={{ p: 3 }}>{children}</Box>}
    </div>
  );
}

const ReviewModal: React.FC<ReviewModalProps> = ({
  open,
  onClose,
  onSubmit,
  reviewRequest,
  loading = false,
}) => {
  const [tabValue, setTabValue] = useState(0);
  const [feedback, setFeedback] = useState('');
  const [modifications, setModifications] = useState('');

  const handleTabChange = (event: React.SyntheticEvent, newValue: number) => {
    setTabValue(newValue);
  };

  const handleSubmit = (decision: 'approve' | 'reject' | 'modify') => {
    const submitData: any = {
      decision,
      feedback: feedback.trim() || undefined,
    };

    if (decision === 'modify' && modifications.trim()) {
      try {
        submitData.modifications = JSON.parse(modifications);
      } catch (error) {
        // If JSON parsing fails, send as plain text
        submitData.modifications = modifications.trim();
      }
    }

    onSubmit(decision, submitData.feedback, submitData.modifications);
    
    // Reset form
    setFeedback('');
    setModifications('');
    setTabValue(0);
  };

  const formatContent = (content: any) => {
    if (typeof content === 'string') {
      return content;
    }
    return JSON.stringify(content, null, 2);
  };

  const getStageDisplayName = (stage: string) => {
    const stageNames: Record<string, string> = {
      'requirements': 'Requirements Analysis',
      'test-cases': 'Test Cases',
      'gherkin': 'Gherkin Scenarios',
      'javascript': 'JavaScript Tests',
      'results': 'Test Results',
    };
    return stageNames[stage] || stage.charAt(0).toUpperCase() + stage.slice(1);
  };

  if (!reviewRequest) {
    return null;
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      maxWidth="lg"
      fullWidth
      PaperProps={{
        sx: { height: '80vh' }
      }}
    >
      <DialogTitle>
        <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <Typography variant="h6">
            Review Required: {getStageDisplayName(reviewRequest.stage)}
          </Typography>
          <Chip
            label={reviewRequest.stage}
            color="primary"
            variant="outlined"
            size="small"
          />
        </Box>
      </DialogTitle>

      <DialogContent dividers>
        <Box sx={{ borderBottom: 1, borderColor: 'divider' }}>
          <Tabs value={tabValue} onChange={handleTabChange}>
            <Tab label="Content" />
            <Tab label="Prompt" />
            <Tab label="Feedback" />
          </Tabs>
        </Box>

        <TabPanel value={tabValue} index={0}>
          <Typography variant="h6" gutterBottom>
            Generated Content
          </Typography>
          <Paper
            sx={{
              p: 2,
              bgcolor: 'grey.50',
              maxHeight: '400px',
              overflow: 'auto',
              fontFamily: 'monospace',
              fontSize: '0.875rem',
              whiteSpace: 'pre-wrap',
            }}
          >
            {formatContent(reviewRequest.content)}
          </Paper>
        </TabPanel>

        <TabPanel value={tabValue} index={1}>
          <Typography variant="h6" gutterBottom>
            Agent Prompt
          </Typography>
          <Paper
            sx={{
              p: 2,
              bgcolor: 'grey.50',
              maxHeight: '400px',
              overflow: 'auto',
              whiteSpace: 'pre-wrap',
            }}
          >
            {reviewRequest.prompt}
          </Paper>
        </TabPanel>

        <TabPanel value={tabValue} index={2}>
          <Typography variant="h6" gutterBottom>
            Your Feedback
          </Typography>
          <TextField
            fullWidth
            multiline
            rows={6}
            label="Feedback (optional)"
            value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
            placeholder="Provide feedback about the generated content..."
            sx={{ mb: 2 }}
          />

          <Typography variant="h6" gutterBottom>
            Modifications (for modify decision)
          </Typography>
          <TextField
            fullWidth
            multiline
            rows={8}
            label="Modified Content (JSON or text)"
            value={modifications}
            onChange={(e) => setModifications(e.target.value)}
            placeholder="Enter modified content here (JSON format preferred)..."
            helperText="If you choose 'Modify', provide the corrected content here"
          />
        </TabPanel>
      </DialogContent>

      <DialogActions sx={{ p: 2, gap: 1 }}>
        <Button
          onClick={onClose}
          disabled={loading}
        >
          Cancel
        </Button>
        
        <Button
          variant="contained"
          color="error"
          startIcon={<RejectIcon />}
          onClick={() => handleSubmit('reject')}
          disabled={loading}
        >
          Reject
        </Button>

        <Button
          variant="contained"
          color="warning"
          startIcon={<ModifyIcon />}
          onClick={() => handleSubmit('modify')}
          disabled={loading}
        >
          Modify
        </Button>

        <Button
          variant="contained"
          color="success"
          startIcon={<ApproveIcon />}
          onClick={() => handleSubmit('approve')}
          disabled={loading}
        >
          Approve
        </Button>
      </DialogActions>
    </Dialog>
  );
};

export default ReviewModal;