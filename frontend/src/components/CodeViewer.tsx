import React from 'react';
import { Light as SyntaxHighlighter } from 'react-syntax-highlighter';
import { docco, dark } from 'react-syntax-highlighter/dist/cjs/styles/hljs';
import { Box, Paper, Typography, IconButton, Tooltip } from '@mui/material';
import { ContentCopy, Download } from '@mui/icons-material';
import { useTheme } from '../hooks/useTheme';

interface CodeViewerProps {
  code: string;
  language: string;
  fileName?: string;
  onDownload?: () => void;
}

const CodeViewer: React.FC<CodeViewerProps> = ({ code, language, fileName, onDownload }) => {
  const { isDarkMode } = useTheme();

  const copyToClipboard = () => {
    navigator.clipboard.writeText(code);
  };

  return (
    <Paper elevation={2} sx={{ mb: 3, overflow: 'hidden' }}>
      {fileName && (
        <Box
          sx={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            p: 1,
            pl: 2,
            borderBottom: 1,
            borderColor: 'divider',
            backgroundColor: (theme) =>
              theme.palette.mode === 'dark' ? 'rgba(255, 255, 255, 0.05)' : 'rgba(0, 0, 0, 0.03)',
          }}
        >
          <Typography variant="body2" fontFamily="monospace">
            {fileName}
          </Typography>
          <Box>
            <Tooltip title="Copy code">
              <IconButton size="small" onClick={copyToClipboard}>
                <ContentCopy fontSize="small" />
              </IconButton>
            </Tooltip>
            {onDownload && (
              <Tooltip title="Download file">
                <IconButton size="small" onClick={onDownload}>
                  <Download fontSize="small" />
                </IconButton>
              </Tooltip>
            )}
          </Box>
        </Box>
      )}
      <Box sx={{ maxHeight: '500px', overflow: 'auto' }}>
        <SyntaxHighlighter
          language={language}
          style={isDarkMode ? dark : docco}
          customStyle={{
            margin: 0,
            padding: '16px',
            borderRadius: 0,
          }}
          wrapLongLines={true}
        >
          {code}
        </SyntaxHighlighter>
      </Box>
    </Paper>
  );
};

export default CodeViewer;