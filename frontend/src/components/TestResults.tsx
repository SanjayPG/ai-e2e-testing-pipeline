import React from 'react';
import {
  Box,
  Paper,
  Typography,
  Divider,
  Chip,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  CircularProgress,
} from '@mui/material';
import {
  CheckCircle,
  Error,
  Warning,
  ExpandMore,
  AccessTime,
} from '@mui/icons-material';
import { TestExecutionResult } from '../types';
import CodeViewer from './CodeViewer';

interface TestResultsProps {
  results: TestExecutionResult;
  loading?: boolean;
}

const TestResults: React.FC<TestResultsProps> = ({ results, loading = false }) => {
  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', p: 4 }}>
        <CircularProgress />
      </Box>
    );
  }

  const { success, total_tests, passed_tests, failed_tests, skipped_tests, execution_time, results: testResults, logs } = results;

  return (
    <Paper elevation={2} sx={{ mb: 3, overflow: 'hidden' }}>
      <Box sx={{ p: 3 }}>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
          <Typography variant="h6">Test Execution Results</Typography>
          <Chip
            label={success ? 'Success' : 'Failed'}
            color={success ? 'success' : 'error'}
            icon={success ? <CheckCircle /> : <Error />}
          />
        </Box>

        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 2, mb: 3 }}>
          <Chip
            label={`Total: ${total_tests}`}
            variant="outlined"
            color="primary"
          />
          <Chip
            label={`Passed: ${passed_tests}`}
            variant="outlined"
            color="success"
            icon={<CheckCircle fontSize="small" />}
          />
          <Chip
            label={`Failed: ${failed_tests}`}
            variant="outlined"
            color="error"
            icon={<Error fontSize="small" />}
          />
          <Chip
            label={`Skipped: ${skipped_tests}`}
            variant="outlined"
            color="warning"
            icon={<Warning fontSize="small" />}
          />
          <Chip
            label={`Time: ${execution_time.toFixed(2)}s`}
            variant="outlined"
            icon={<AccessTime fontSize="small" />}
          />
        </Box>

        <Divider sx={{ mb: 3 }} />

        <Typography variant="subtitle1" gutterBottom>
          Test Details
        </Typography>

        <List>
          {testResults.map((test, index) => (
            <ListItem
              key={index}
              sx={{
                mb: 1,
                borderRadius: 1,
                border: 1,
                borderColor: 'divider',
              }}
            >
              <ListItemIcon>
                {test.status === 'passed' ? (
                  <CheckCircle color="success" />
                ) : test.status === 'failed' ? (
                  <Error color="error" />
                ) : (
                  <Warning color="warning" />
                )}
              </ListItemIcon>
              <ListItemText
                primary={test.name}
                secondary={
                  <>
                    <Typography component="span" variant="body2" color="text.secondary">
                      Duration: {test.duration.toFixed(2)}s
                    </Typography>
                    {test.error && (
                      <Accordion sx={{ mt: 1 }}>
                        <AccordionSummary expandIcon={<ExpandMore />}>
                          <Typography color="error">Error Details</Typography>
                        </AccordionSummary>
                        <AccordionDetails>
                          <Typography
                            variant="body2"
                            component="pre"
                            sx={{
                              whiteSpace: 'pre-wrap',
                              wordBreak: 'break-word',
                              color: 'error.main',
                              p: 1,
                              borderRadius: 1,
                              backgroundColor: (theme) =>
                                theme.palette.mode === 'dark'
                                  ? 'rgba(255, 0, 0, 0.1)'
                                  : 'rgba(255, 0, 0, 0.05)',
                            }}
                          >
                            {test.error}
                          </Typography>
                        </AccordionDetails>
                      </Accordion>
                    )}
                  </>
                }
              />
            </ListItem>
          ))}
        </List>

        {logs && (
          <Box sx={{ mt: 3 }}>
            <Typography variant="subtitle1" gutterBottom>
              Execution Logs
            </Typography>
            <CodeViewer code={logs} language="plaintext" />
          </Box>
        )}
      </Box>
    </Paper>
  );
};

export default TestResults;