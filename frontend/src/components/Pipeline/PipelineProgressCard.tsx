import React from 'react';
import {
  Card,
  CardContent,
  Typography,
  LinearProgress,
  Box,
  Chip,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
} from '@mui/material';
import {
  CheckCircle as CheckCircleIcon,
  RadioButtonUnchecked as PendingIcon,
  PlayArrow as RunningIcon,
  Error as ErrorIcon,
  Person as PersonIcon,
} from '@mui/icons-material';
import { PipelineStatus } from '../../contexts/PipelineContext';
import { PipelineProgress } from '../../contexts/WebSocketContext';

interface PipelineProgressCardProps {
  status: PipelineStatus | null;
  progress: PipelineProgress | null;
  isExecuting: boolean;
}

const stages = [
  { key: 'requirements-analysis', label: 'Requirements Analysis' },
  { key: 'test-cases', label: 'Test Case Generation' },
  { key: 'cucumber-files', label: 'Cucumber Features' },
  { key: 'javascript-files', label: 'JavaScript Tests' },
  { key: 'execution', label: 'Test Execution' },
];

const PipelineProgressCard: React.FC<PipelineProgressCardProps> = ({
  status,
  progress,
  isExecuting,
}) => {
  const getStageStatus = (stageKey: string) => {
    if (!status) return 'pending';
    
    const currentStageIndex = stages.findIndex(s => s.key === status.current_stage);
    const stageIndex = stages.findIndex(s => s.key === stageKey);
    
    if (stageIndex < status.stages_completed) {
      return 'completed';
    } else if (stageIndex === currentStageIndex) {
      if (status.status === 'waiting_for_human') {
        return 'waiting';
      }
      return 'running';
    } else if (status.status === 'failed' && stageIndex === currentStageIndex) {
      return 'error';
    }
    
    return 'pending';
  };

  const getStageIcon = (stageStatus: string) => {
    switch (stageStatus) {
      case 'completed':
        return <CheckCircleIcon color="success" />;
      case 'running':
        return <RunningIcon color="primary" />;
      case 'waiting':
        return <PersonIcon color="warning" />;
      case 'error':
        return <ErrorIcon color="error" />;
      default:
        return <PendingIcon color="disabled" />;
    }
  };

  const getStatusColor = (status: string) => {
    switch (status?.toLowerCase()) {
      case 'completed':
        return 'success';
      case 'failed':
        return 'error';
      case 'running':
        return 'primary';
      case 'waiting_for_human':
        return 'warning';
      default:
        return 'default';
    }
  };

  const progressValue = progress?.progress || status?.progress || 0;

  return (
    <Card>
      <CardContent>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
          <Typography variant="h6">
            Pipeline Progress
          </Typography>
          {status && (
            <Chip
              label={status.status.replace('_', ' ').toUpperCase()}
              color={getStatusColor(status.status) as any}
              size="small"
            />
          )}
        </Box>

        {(status || isExecuting) && (
          <>
            <Box sx={{ mb: 3 }}>
              <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 1 }}>
                <Typography variant="body2" color="text.secondary">
                  Overall Progress
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {Math.round(progressValue)}%
                </Typography>
              </Box>
              <LinearProgress 
                variant="determinate" 
                value={progressValue} 
                sx={{ height: 8, borderRadius: 4 }}
              />
            </Box>

            <Typography variant="subtitle2" gutterBottom>
              Stages
            </Typography>
            <List dense>
              {stages.map((stage) => {
                const stageStatus = getStageStatus(stage.key);
                return (
                  <ListItem key={stage.key} sx={{ px: 0 }}>
                    <ListItemIcon sx={{ minWidth: 36 }}>
                      {getStageIcon(stageStatus)}
                    </ListItemIcon>
                    <ListItemText
                      primary={stage.label}
                      secondary={
                        stageStatus === 'waiting' 
                          ? 'Waiting for human input'
                          : stageStatus === 'running'
                          ? 'In progress...'
                          : stageStatus === 'completed'
                          ? 'Completed'
                          : stageStatus === 'error'
                          ? 'Failed'
                          : 'Pending'
                      }
                    />
                  </ListItem>
                );
              })}
            </List>

            {status?.error && (
              <Box sx={{ mt: 2, p: 2, bgcolor: 'error.light', borderRadius: 1 }}>
                <Typography variant="body2" color="error.contrastText">
                  Error: {status.error}
                </Typography>
              </Box>
            )}
          </>
        )}

        {!status && !isExecuting && (
          <Typography variant="body2" color="text.secondary" textAlign="center">
            No active pipeline execution
          </Typography>
        )}
      </CardContent>
    </Card>
  );
};

export default PipelineProgressCard;