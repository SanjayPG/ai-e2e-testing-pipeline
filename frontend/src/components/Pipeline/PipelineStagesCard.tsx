import React, { useState } from 'react';
import {
  Card,
  CardContent,
  Typography,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Box,
  Chip,
  Button,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
} from '@mui/material';
import {
  ExpandMore as ExpandMoreIcon,
  CheckCircle as CheckCircleIcon,
  Error as ErrorIcon,
  Download as DownloadIcon,
  Visibility as VisibilityIcon,
} from '@mui/icons-material';
import { PipelineResult } from '../../contexts/PipelineContext';

interface PipelineStagesCardProps {
  pipeline: PipelineResult;
}

const PipelineStagesCard: React.FC<PipelineStagesCardProps> = ({ pipeline }) => {
  const [selectedStage, setSelectedStage] = useState<any>(null);
  const [dialogOpen, setDialogOpen] = useState(false);

  const handleViewStageOutput = (stage: any) => {
    setSelectedStage(stage);
    setDialogOpen(true);
  };

  const handleDownloadOutput = (stage: any) => {
    const content = JSON.stringify(stage.output, null, 2);
    const blob = new Blob([content], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${stage.stage}-output.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const formatStageTitle = (stage: string) => {
    return stage
      .split('-')
      .map(word => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ');
  };

  const getStageIcon = (success: boolean) => {
    return success ? (
      <CheckCircleIcon color="success" />
    ) : (
      <ErrorIcon color="error" />
    );
  };

  return (
    <>
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            Pipeline Stages
          </Typography>
          
          {pipeline.stages.map((stage, index) => (
            <Accordion key={index} sx={{ mb: 1 }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, width: '100%' }}>
                  {getStageIcon(stage.success)}
                  <Typography variant="subtitle2" sx={{ flexGrow: 1 }}>
                    {formatStageTitle(stage.stage)}
                  </Typography>
                  <Chip
                    label={stage.success ? 'Success' : 'Failed'}
                    color={stage.success ? 'success' : 'error'}
                    size="small"
                  />
                </Box>
              </AccordionSummary>
              <AccordionDetails>
                <Box>
                  <Typography variant="body2" color="text.secondary" gutterBottom>
                    Started: {new Date(stage.started_at).toLocaleString()}
                  </Typography>
                  {stage.completed_at && (
                    <Typography variant="body2" color="text.secondary" gutterBottom>
                      Completed: {new Date(stage.completed_at).toLocaleString()}
                    </Typography>
                  )}
                  
                  {stage.error && (
                    <Box sx={{ mt: 1, p: 1, bgcolor: 'error.light', borderRadius: 1 }}>
                      <Typography variant="body2" color="error.contrastText">
                        Error: {stage.error}
                      </Typography>
                    </Box>
                  )}
                  
                  {stage.output && (
                    <Box sx={{ mt: 2, display: 'flex', gap: 1 }}>
                      <Button
                        size="small"
                        startIcon={<VisibilityIcon />}
                        onClick={() => handleViewStageOutput(stage)}
                      >
                        View Output
                      </Button>
                      <Button
                        size="small"
                        startIcon={<DownloadIcon />}
                        onClick={() => handleDownloadOutput(stage)}
                      >
                        Download
                      </Button>
                    </Box>
                  )}
                </Box>
              </AccordionDetails>
            </Accordion>
          ))}
        </CardContent>
      </Card>

      {/* Stage Output Dialog */}
      <Dialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        maxWidth="md"
        fullWidth
      >
        <DialogTitle>
          {selectedStage && formatStageTitle(selectedStage.stage)} Output
        </DialogTitle>
        <DialogContent>
          <Box
            component="pre"
            sx={{
              bgcolor: 'grey.100',
              p: 2,
              borderRadius: 1,
              overflow: 'auto',
              maxHeight: 400,
              fontSize: '0.875rem',
              fontFamily: 'monospace',
            }}
          >
            {selectedStage && JSON.stringify(selectedStage.output, null, 2)}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDialogOpen(false)}>Close</Button>
          <Button
            onClick={() => selectedStage && handleDownloadOutput(selectedStage)}
            startIcon={<DownloadIcon />}
          >
            Download
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
};

export default PipelineStagesCard;