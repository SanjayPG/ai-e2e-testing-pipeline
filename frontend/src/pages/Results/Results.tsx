import React, { useState } from 'react';
import {
  Box,
  Typography,
  Tabs,
  Tab,
  Card,
  CardContent,
  Grid,
  Button,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
} from '@mui/material';
import {
  Download as DownloadIcon,
  Visibility as VisibilityIcon,
} from '@mui/icons-material';
import { usePipeline } from '../../contexts/PipelineContext';
import ExecutionHistoryCard from '../../components/Pipeline/ExecutionHistoryCard';
import PipelineStagesCard from '../../components/Pipeline/PipelineStagesCard';
import ResultsViewer from '../../components/Results/ResultsViewer';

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
      id={`results-tabpanel-${index}`}
      aria-labelledby={`results-tab-${index}`}
      {...other}
    >
      {value === index && <Box sx={{ py: 3 }}>{children}</Box>}
    </div>
  );
}

const Results: React.FC = () => {
  const [tabValue, setTabValue] = useState(0);
  const [selectedExecution, setSelectedExecution] = useState<any>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const { executionHistory, currentPipeline } = usePipeline();

  const handleTabChange = (event: React.SyntheticEvent, newValue: number) => {
    setTabValue(newValue);
  };

  const handleViewExecution = (execution: any) => {
    setSelectedExecution(execution);
    setDialogOpen(true);
  };

  const handleDownloadAll = async () => {
    if (!currentPipeline) return;

    try {
      const response = await fetch(`/api/pipeline/${currentPipeline.execution_id}/download`, {
        method: 'GET',
      });

      if (response.ok) {
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `pipeline-results-${currentPipeline.execution_id}.zip`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      }
    } catch (error) {
      console.error('Error downloading results:', error);
    }
  };

  return (
    <Box sx={{ flexGrow: 1 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h4">
          Results
        </Typography>
        {currentPipeline && (
          <Button
            variant="contained"
            startIcon={<DownloadIcon />}
            onClick={handleDownloadAll}
          >
            Download All Results
          </Button>
        )}
      </Box>

      <Card>
        <Box sx={{ borderBottom: 1, borderColor: 'divider' }}>
          <Tabs value={tabValue} onChange={handleTabChange} aria-label="results tabs">
            <Tab label="Current Results" />
            <Tab label="Execution History" />
            <Tab label="Generated Files" />
            <Tab label="Test Reports" />
          </Tabs>
        </Box>

        <TabPanel value={tabValue} index={0}>
          {currentPipeline ? (
            <Grid container spacing={3}>
              <Grid item xs={12}>
                <Card>
                  <CardContent>
                    <Typography variant="h6" gutterBottom>
                      Latest Pipeline Execution
                    </Typography>
                    <Typography variant="body2" color="text.secondary" gutterBottom>
                      Execution ID: {currentPipeline.execution_id}
                    </Typography>
                    <Typography variant="body2" color="text.secondary" gutterBottom>
                      Started: {new Date(currentPipeline.started_at).toLocaleString()}
                    </Typography>
                    {currentPipeline.completed_at && (
                      <Typography variant="body2" color="text.secondary" gutterBottom>
                        Completed: {new Date(currentPipeline.completed_at).toLocaleString()}
                      </Typography>
                    )}
                    <Typography variant="body2" color="text.secondary">
                      Duration: {Math.round(currentPipeline.execution_time_seconds)}s
                    </Typography>
                  </CardContent>
                </Card>
              </Grid>
              <Grid item xs={12}>
                <PipelineStagesCard pipeline={currentPipeline} />
              </Grid>
            </Grid>
          ) : (
            <Box sx={{ textAlign: 'center', py: 8 }}>
              <Typography variant="h6" color="text.secondary">
                No current pipeline results
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Run a pipeline to see results here
              </Typography>
            </Box>
          )}
        </TabPanel>

        <TabPanel value={tabValue} index={1}>
          <ExecutionHistoryCard
            history={executionHistory}
            onViewExecution={handleViewExecution}
          />
        </TabPanel>

        <TabPanel value={tabValue} index={2}>
          <ResultsViewer
            type="files"
            pipeline={currentPipeline}
          />
        </TabPanel>

        <TabPanel value={tabValue} index={3}>
          <ResultsViewer
            type="reports"
            pipeline={currentPipeline}
          />
        </TabPanel>
      </Card>

      {/* Execution Details Dialog */}
      <Dialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        maxWidth="lg"
        fullWidth
      >
        <DialogTitle>
          Pipeline Execution Details
        </DialogTitle>
        <DialogContent>
          {selectedExecution && (
            <PipelineStagesCard pipeline={selectedExecution} />
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDialogOpen(false)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default Results;