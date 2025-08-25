import React, { useState, useEffect } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  ListItemSecondaryAction,
  IconButton,
  Chip,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Button,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
} from '@mui/material';
import {
  InsertDriveFile as FileIcon,
  Download as DownloadIcon,
  Visibility as VisibilityIcon,
  ExpandMore as ExpandMoreIcon,
  Assessment as ReportIcon,
  Code as CodeIcon,
  Description as DescriptionIcon,
} from '@mui/icons-material';
import { PipelineResult } from '../../contexts/PipelineContext';

interface ResultsViewerProps {
  type: 'files' | 'reports';
  pipeline: PipelineResult | null;
}

interface GeneratedFile {
  name: string;
  type: string;
  stage: string;
  size: number;
  content?: string;
  downloadUrl?: string;
}

const ResultsViewer: React.FC<ResultsViewerProps> = ({ type, pipeline }) => {
  const [files, setFiles] = useState<GeneratedFile[]>([]);
  const [selectedFile, setSelectedFile] = useState<GeneratedFile | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);

  useEffect(() => {
    if (pipeline) {
      extractFilesFromPipeline();
    }
  }, [pipeline, type]);

  const extractFilesFromPipeline = () => {
    if (!pipeline) return;

    const extractedFiles: GeneratedFile[] = [];

    pipeline.stages.forEach((stage) => {
      if (stage.output) {
        // Extract different types of files based on stage
        switch (stage.stage) {
          case 'test-cases':
            if (Array.isArray(stage.output)) {
              extractedFiles.push({
                name: 'test-cases.json',
                type: 'json',
                stage: stage.stage,
                size: JSON.stringify(stage.output).length,
                content: JSON.stringify(stage.output, null, 2),
              });
            }
            break;
          
          case 'cucumber-files':
            if (Array.isArray(stage.output)) {
              stage.output.forEach((file: any, index: number) => {
                extractedFiles.push({
                  name: `feature-${index + 1}.feature`,
                  type: 'feature',
                  stage: stage.stage,
                  size: file.gherkin_content?.length || 0,
                  content: file.gherkin_content,
                });
              });
            }
            break;
          
          case 'javascript-files':
            if (Array.isArray(stage.output)) {
              stage.output.forEach((file: any, index: number) => {
                extractedFiles.push({
                  name: file.filename || `test-${index + 1}.spec.js`,
                  type: 'javascript',
                  stage: stage.stage,
                  size: file.code?.length || 0,
                  content: file.code,
                });
              });
            }
            break;
          
          case 'execution':
            if (stage.output && stage.output.test_results) {
              extractedFiles.push({
                name: 'test-results.json',
                type: 'json',
                stage: stage.stage,
                size: JSON.stringify(stage.output).length,
                content: JSON.stringify(stage.output, null, 2),
              });
            }
            break;
        }
      }
    });

    // Filter files based on type
    const filteredFiles = type === 'files' 
      ? extractedFiles.filter(f => ['feature', 'javascript'].includes(f.type))
      : extractedFiles.filter(f => ['json'].includes(f.type));

    setFiles(filteredFiles);
  };

  const handleViewFile = (file: GeneratedFile) => {
    setSelectedFile(file);
    setDialogOpen(true);
  };

  const handleDownloadFile = (file: GeneratedFile) => {
    if (!file.content) return;

    const blob = new Blob([file.content], { 
      type: getContentType(file.type) 
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = file.name;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const getContentType = (fileType: string) => {
    switch (fileType) {
      case 'javascript':
        return 'text/javascript';
      case 'feature':
        return 'text/plain';
      case 'json':
        return 'application/json';
      default:
        return 'text/plain';
    }
  };

  const getFileIcon = (fileType: string) => {
    switch (fileType) {
      case 'javascript':
        return <CodeIcon />;
      case 'feature':
        return <DescriptionIcon />;
      case 'json':
        return <ReportIcon />;
      default:
        return <FileIcon />;
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const groupFilesByStage = () => {
    const grouped: { [key: string]: GeneratedFile[] } = {};
    files.forEach(file => {
      if (!grouped[file.stage]) {
        grouped[file.stage] = [];
      }
      grouped[file.stage].push(file);
    });
    return grouped;
  };

  const formatStageTitle = (stage: string) => {
    return stage
      .split('-')
      .map(word => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ');
  };

  if (!pipeline) {
    return (
      <Box sx={{ textAlign: 'center', py: 8 }}>
        <Typography variant="h6" color="text.secondary">
          No pipeline results available
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Run a pipeline to generate {type}
        </Typography>
      </Box>
    );
  }

  if (files.length === 0) {
    return (
      <Box sx={{ textAlign: 'center', py: 8 }}>
        <Typography variant="h6" color="text.secondary">
          No {type} generated
        </Typography>
        <Typography variant="body2" color="text.secondary">
          The pipeline didn't generate any {type}
        </Typography>
      </Box>
    );
  }

  const groupedFiles = groupFilesByStage();

  return (
    <>
      <Box>
        <Typography variant="h6" gutterBottom>
          Generated {type === 'files' ? 'Files' : 'Reports'}
        </Typography>
        
        {Object.entries(groupedFiles).map(([stage, stageFiles]) => (
          <Accordion key={stage} defaultExpanded>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
                <Typography variant="subtitle1">
                  {formatStageTitle(stage)}
                </Typography>
                <Chip
                  label={`${stageFiles.length} ${stageFiles.length === 1 ? 'file' : 'files'}`}
                  size="small"
                  color="primary"
                />
              </Box>
            </AccordionSummary>
            <AccordionDetails>
              <List>
                {stageFiles.map((file, index) => (
                  <ListItem key={index}>
                    <ListItemIcon>
                      {getFileIcon(file.type)}
                    </ListItemIcon>
                    <ListItemText
                      primary={file.name}
                      secondary={`${file.type.toUpperCase()} • ${formatFileSize(file.size)}`}
                    />
                    <ListItemSecondaryAction>
                      <IconButton
                        edge="end"
                        onClick={() => handleViewFile(file)}
                        sx={{ mr: 1 }}
                      >
                        <VisibilityIcon />
                      </IconButton>
                      <IconButton
                        edge="end"
                        onClick={() => handleDownloadFile(file)}
                      >
                        <DownloadIcon />
                      </IconButton>
                    </ListItemSecondaryAction>
                  </ListItem>
                ))}
              </List>
            </AccordionDetails>
          </Accordion>
        ))}
      </Box>

      {/* File Content Dialog */}
      <Dialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        maxWidth="lg"
        fullWidth
      >
        <DialogTitle>
          {selectedFile?.name}
        </DialogTitle>
        <DialogContent>
          <Box
            component="pre"
            sx={{
              bgcolor: 'grey.100',
              p: 2,
              borderRadius: 1,
              overflow: 'auto',
              maxHeight: 500,
              fontSize: '0.875rem',
              fontFamily: 'monospace',
              whiteSpace: 'pre-wrap',
            }}
          >
            {selectedFile?.content}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDialogOpen(false)}>Close</Button>
          <Button
            onClick={() => selectedFile && handleDownloadFile(selectedFile)}
            startIcon={<DownloadIcon />}
          >
            Download
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
};

export default ResultsViewer;