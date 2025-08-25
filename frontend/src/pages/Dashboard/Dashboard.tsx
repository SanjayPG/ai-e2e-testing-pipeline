import React, { useEffect, useState } from 'react';
import {
  Box,
  Grid,
  Card,
  CardContent,
  Typography,
  Button,
  LinearProgress,
  Chip,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  Divider,
} from '@mui/material';
import {
  PlayArrow as PlayArrowIcon,
  CheckCircle as CheckCircleIcon,
  Error as ErrorIcon,
  Schedule as ScheduleIcon,
  Assessment as AssessmentIcon,
} from '@mui/icons-material';
import { useNavigate } from 'react-router-dom';
import { usePipeline } from '../../contexts/PipelineContext';
import { useWebSocket } from '../../contexts/WebSocketContext';
import PipelineProgressCard from '../../components/Pipeline/PipelineProgressCard';
import ExecutionHistoryCard from '../../components/Pipeline/ExecutionHistoryCard';
import QuickStatsCard from '../../components/Dashboard/QuickStatsCard';

const Dashboard: React.FC = () => {
  const navigate = useNavigate();
  const { pipelineStatus, isExecuting, executionHistory } = usePipeline();
  const { isConnected, pipelineProgress } = useWebSocket();
  const [stats, setStats] = useState({
    totalExecutions: 0,
    successfulExecutions: 0,
    failedExecutions: 0,
    averageExecutionTime: 0,
  });

  useEffect(() => {
    // Calculate stats from execution history
    const total = executionHistory.length;
    const successful = executionHistory.filter(exec => exec.success).length;
    const failed = total - successful;
    const avgTime = total > 0 
      ? executionHistory.reduce((sum, exec) => sum + exec.execution_time_seconds, 0) / total 
      : 0;

    setStats({
      totalExecutions: total,
      successfulExecutions: successful,
      failedExecutions: failed,
      averageExecutionTime: avgTime,
    });
  }, [executionHistory]);

  const handleStartPipeline = () => {
    navigate('/pipeline-execution');
  };

  const getStatusColor = (status: string) => {
    switch (status.toLowerCase()) {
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

  const getStatusIcon = (status: string) => {
    switch (status.toLowerCase()) {
      case 'completed':
        return <CheckCircleIcon />;
      case 'failed':
        return <ErrorIcon />;
      case 'running':
        return <ScheduleIcon />;
      default:
        return <ScheduleIcon />;
    }
  };

  return (
    <Box sx={{ flexGrow: 1 }}>
      <Typography variant="h4" gutterBottom>
        Dashboard
      </Typography>
      
      <Grid container spacing={3}>
        {/* Quick Stats */}
        <Grid item xs={12} sm={6} md={3}>
          <QuickStatsCard
            title="Total Executions"
            value={stats.totalExecutions}
            icon={<AssessmentIcon />}
            color="primary"
          />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <QuickStatsCard
            title="Successful"
            value={stats.successfulExecutions}
            icon={<CheckCircleIcon />}
            color="success"
          />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <QuickStatsCard
            title="Failed"
            value={stats.failedExecutions}
            icon={<ErrorIcon />}
            color="error"
          />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <QuickStatsCard
            title="Avg Time (s)"
            value={Math.round(stats.averageExecutionTime)}
            icon={<ScheduleIcon />}
            color="info"
          />
        </Grid>

        {/* Current Pipeline Status */}
        {(isExecuting || pipelineStatus) && (
          <Grid item xs={12} md={8}>
            <PipelineProgressCard
              status={pipelineStatus}
              progress={pipelineProgress}
              isExecuting={isExecuting}
            />
          </Grid>
        )}

        {/* Quick Actions */}
        <Grid item xs={12} md={isExecuting || pipelineStatus ? 4 : 6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Quick Actions
              </Typography>
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                <Button
                  variant="contained"
                  startIcon={<PlayArrowIcon />}
                  onClick={handleStartPipeline}
                  disabled={isExecuting}
                  fullWidth
                >
                  Start New Pipeline
                </Button>
                <Button
                  variant="outlined"
                  onClick={() => navigate('/results')}
                  fullWidth
                >
                  View Results
                </Button>
                <Button
                  variant="outlined"
                  onClick={() => navigate('/settings')}
                  fullWidth
                >
                  Settings
                </Button>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Connection Status */}
        {!(isExecuting || pipelineStatus) && (
          <Grid item xs={12} md={6}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  System Status
                </Typography>
                <List>
                  <ListItem>
                    <ListItemIcon>
                      {isConnected ? (
                        <CheckCircleIcon color="success" />
                      ) : (
                        <ErrorIcon color="error" />
                      )}
                    </ListItemIcon>
                    <ListItemText
                      primary="WebSocket Connection"
                      secondary={isConnected ? 'Connected' : 'Disconnected'}
                    />
                  </ListItem>
                  <Divider />
                  <ListItem>
                    <ListItemIcon>
                      <CheckCircleIcon color="success" />
                    </ListItemIcon>
                    <ListItemText
                      primary="Backend API"
                      secondary="Available"
                    />
                  </ListItem>
                </List>
              </CardContent>
            </Card>
          </Grid>
        )}

        {/* Execution History */}
        <Grid item xs={12}>
          <ExecutionHistoryCard history={executionHistory} />
        </Grid>
      </Grid>
    </Box>
  );
};

export default Dashboard;