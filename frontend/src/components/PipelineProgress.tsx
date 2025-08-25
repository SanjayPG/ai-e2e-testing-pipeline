import React from 'react';
import {
  Box,
  Stepper,
  Step,
  StepLabel,
  StepContent,
  Typography,
  LinearProgress,
  Paper,
  Chip,
} from '@mui/material';
import {
  CheckCircle,
  Error,
  Pending,
  HourglassEmpty,
  Person,
  Cancel,
} from '@mui/icons-material';
import { PipelineStage, StageStatus } from '../types';

interface PipelineProgressProps {
  currentStage: PipelineStage | null;
  stageStatuses: Record<PipelineStage, StageStatus>;
  progress: number;
}

const stageLabels: Record<PipelineStage, string> = {
  [PipelineStage.REQUIREMENTS_ANALYSIS]: 'Requirements Analysis',
  [PipelineStage.TEST_CASES]: 'Test Case Generation',
  [PipelineStage.CUCUMBER_FILES]: 'Cucumber Feature Generation',
  [PipelineStage.JAVASCRIPT_FILES]: 'JavaScript Code Generation',
  [PipelineStage.EXECUTION]: 'Test Execution',
};

const stageDescriptions: Record<PipelineStage, string> = {
  [PipelineStage.REQUIREMENTS_ANALYSIS]: 'Analyzing requirements and extracting key testing points',
  [PipelineStage.TEST_CASES]: 'Generating test cases based on requirements analysis',
  [PipelineStage.CUCUMBER_FILES]: 'Creating Cucumber feature files from test cases',
  [PipelineStage.JAVASCRIPT_FILES]: 'Generating Playwright JavaScript code from Cucumber features',
  [PipelineStage.EXECUTION]: 'Executing tests and collecting results',
};

const getStepIcon = (status: StageStatus) => {
  switch (status) {
    case StageStatus.COMPLETED:
      return <CheckCircle color="success" />;
    case StageStatus.RUNNING:
      return <Pending color="primary" />;
    case StageStatus.WAITING_FOR_HUMAN:
      return <Person color="info" />;
    case StageStatus.FAILED:
      return <Error color="error" />;
    case StageStatus.SKIPPED:
      return <Cancel color="disabled" />;
    default:
      return <HourglassEmpty color="disabled" />;
  }
};

const getStepColor = (status: StageStatus) => {
  switch (status) {
    case StageStatus.COMPLETED:
      return 'success';
    case StageStatus.RUNNING:
      return 'primary';
    case StageStatus.WAITING_FOR_HUMAN:
      return 'info';
    case StageStatus.FAILED:
      return 'error';
    default:
      return 'default';
  }
};

const PipelineProgress: React.FC<PipelineProgressProps> = ({
  currentStage,
  stageStatuses,
  progress,
}) => {
  // Get active step index
  const getActiveStep = (): number => {
    if (!currentStage) return -1;
    
    const stages = Object.values(PipelineStage);
    return stages.indexOf(currentStage);
  };

  const activeStep = getActiveStep();

  return (
    <Paper elevation={2} sx={{ p: 3, mb: 4 }}>
      <Box sx={{ mb: 2 }}>
        <Typography variant="h6" gutterBottom>
          Pipeline Progress
        </Typography>
        <LinearProgress 
          variant="determinate" 
          value={progress} 
          sx={{ height: 10, borderRadius: 5 }} 
        />
        <Box sx={{ display: 'flex', justifyContent: 'space-between', mt: 1 }}>
          <Typography variant="body2" color="text.secondary">
            {Math.round(progress)}% Complete
          </Typography>
          {currentStage && (
            <Chip 
              label={`Current: ${stageLabels[currentStage]}`} 
              color={getStepColor(stageStatuses[currentStage]) as any} 
              size="small" 
              variant="outlined" 
            />
          )}
        </Box>
      </Box>

      <Stepper activeStep={activeStep} orientation="vertical">
        {Object.values(PipelineStage).map((stage, index) => {
          const status = stageStatuses[stage];
          
          return (
            <Step key={stage}>
              <StepLabel
                StepIconComponent={() => getStepIcon(status)}
                optional={
                  status === StageStatus.WAITING_FOR_HUMAN ? (
                    <Typography variant="caption" color="info.main">
                      Waiting for human input
                    </Typography>
                  ) : null
                }
              >
                {stageLabels[stage]}
              </StepLabel>
              <StepContent>
                <Typography variant="body2" color="text.secondary">
                  {stageDescriptions[stage]}
                </Typography>
                {status === StageStatus.RUNNING && (
                  <LinearProgress sx={{ mt: 1, mb: 1 }} />
                )}
              </StepContent>
            </Step>
          );
        })}
      </Stepper>
    </Paper>
  );
};

export default PipelineProgress;