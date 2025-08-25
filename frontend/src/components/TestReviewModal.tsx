import React from 'react';
import { Dialog, DialogTitle, DialogContent, DialogActions, Button } from '@mui/material';

interface TestReviewModalProps {
  open: boolean;
  onClose: () => void;
}

const TestReviewModal: React.FC<TestReviewModalProps> = ({ open, onClose }) => {
  return (
    <Dialog open={open} onClose={onClose}>
      <DialogTitle>Test</DialogTitle>
      <DialogContent>Test content</DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Close</Button>
      </DialogActions>
    </Dialog>
  );
};

export default TestReviewModal;