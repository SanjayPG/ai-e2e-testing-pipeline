import React from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  IconButton,
  Typography,
  Box,
} from '@mui/material';
import {
  Download,
  GetApp,
  Description,
  Code,
  BugReport,
} from '@mui/icons-material';

interface DownloadModalProps {
  open: boolean;
  onClose: () => void;
  availableDownloads: Record<string, string[]>;
  onDownload: (fileType: string, filename: string) => void;
  onDownloadAll: () => void;
}

const getFileIcon = (fileType: string) => {
  switch (fileType) {
    case 'cucumber':
      return <Description />;
    case 'javascript':
      return <Code />;
    case 'results':
      return <BugReport />;
    default:
      return <Description />;
  }
};

const DownloadModal: React.FC<DownloadModalProps> = ({
  open,
  onClose,
  availableDownloads,
  onDownload,
  onDownloadAll,
}) => {
  const hasFiles = Object.values(availableDownloads).some(files => files.length > 0);

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Available Downloads</DialogTitle>
      <DialogContent>
        {hasFiles ? (
          <List>
            {Object.entries(availableDownloads).map(([fileType, files]) =>
              files.map((filename) => (
                <ListItem key={`${fileType}-${filename}`}>
                  <ListItemIcon>
                    {getFileIcon(fileType)}
                  </ListItemIcon>
                  <ListItemText 
                    primary={filename} 
                    secondary={fileType.charAt(0).toUpperCase() + fileType.slice(1)} 
                  />
                  <IconButton onClick={() => onDownload(fileType, filename)}>
                    <GetApp />
                  </IconButton>
                </ListItem>
              ))
            )}
          </List>
        ) : (
          <Box sx={{ textAlign: 'center', py: 4 }}>
            <Typography variant="body1" color="text.secondary">
              No files available for download
            </Typography>
          </Box>
        )}
      </DialogContent>
      <DialogActions>
        {hasFiles && (
          <Button onClick={onDownloadAll} startIcon={<Download />}>
            Download All (ZIP)
          </Button>
        )}
        <Button onClick={onClose}>Close</Button>
      </DialogActions>
    </Dialog>
  );
};

export default DownloadModal;