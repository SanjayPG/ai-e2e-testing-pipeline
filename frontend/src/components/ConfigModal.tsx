import React, { useState } from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  TextField,
  FormControl,
  FormControlLabel,
  FormLabel,
  Radio,
  RadioGroup,
  Switch,
  Typography,
  Box,
  Divider,
  Slider,
  InputAdornment,
} from '@mui/material';
import { ExecutionMode } from '../types';

interface ConfigModalProps {
  open: boolean;
  onClose: () => void;
  onSave: (config: ConfigValues) => void;
  initialValues?: Partial<ConfigValues>;
}

export interface ConfigValues {
  executionMode: ExecutionMode;
  maxRetries: number;
  timeoutSeconds: number;
  enableScreenshots: boolean;
  browserType: 'chromium' | 'firefox' | 'webkit';
  headless: boolean;
  apiKey?: string;
}

const defaultValues: ConfigValues = {
  executionMode: ExecutionMode.AUTOMATIC,
  maxRetries: 3,
  timeoutSeconds: 30,
  enableScreenshots: true,
  browserType: 'chromium',
  headless: true,
  apiKey: '',
};

const ConfigModal: React.FC<ConfigModalProps> = ({
  open,
  onClose,
  onSave,
  initialValues = {},
}) => {
  const [values, setValues] = useState<ConfigValues>({
    ...defaultValues,
    ...initialValues,
  });

  const handleChange = (field: keyof ConfigValues, value: any) => {
    setValues((prev) => ({
      ...prev,
      [field]: value,
    }));
  };

  const handleSave = () => {
    onSave(values);
    onClose();
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Pipeline Configuration</DialogTitle>
      <DialogContent>
        <Box sx={{ mt: 1 }}>
          <Typography variant="subtitle1" gutterBottom>
            Execution Mode
          </Typography>
          <FormControl component="fieldset">
            <RadioGroup
              value={values.executionMode}
              onChange={(e) => handleChange('executionMode', e.target.value)}
            >
              <FormControlLabel
                value={ExecutionMode.AUTOMATIC}
                control={<Radio />}
                label="Automatic - Run pipeline without human intervention"
              />
              <FormControlLabel
                value={ExecutionMode.HUMAN_IN_LOOP}
                control={<Radio />}
                label="Human-in-the-loop - Review and approve each stage"
              />
            </RadioGroup>
          </FormControl>

          <Divider sx={{ my: 3 }} />

          <Typography variant="subtitle1" gutterBottom>
            Test Execution Settings
          </Typography>

          <Box sx={{ mb: 3 }}>
            <Typography gutterBottom>Max Retries</Typography>
            <Slider
              value={values.maxRetries}
              onChange={(_, value) => handleChange('maxRetries', value)}
              min={1}
              max={10}
              step={1}
              marks
              valueLabelDisplay="auto"
            />
          </Box>

          <TextField
            fullWidth
            label="Timeout (seconds)"
            type="number"
            value={values.timeoutSeconds}
            onChange={(e) => handleChange('timeoutSeconds', parseInt(e.target.value) || 30)}
            sx={{ mb: 3 }}
            InputProps={{
              endAdornment: <InputAdornment position="end">seconds</InputAdornment>,
            }}
          />

          <FormControl fullWidth sx={{ mb: 3 }}>
            <FormLabel>Browser Type</FormLabel>
            <RadioGroup
              value={values.browserType}
              onChange={(e) => handleChange('browserType', e.target.value)}
              row
            >
              <FormControlLabel value="chromium" control={<Radio />} label="Chromium" />
              <FormControlLabel value="firefox" control={<Radio />} label="Firefox" />
              <FormControlLabel value="webkit" control={<Radio />} label="WebKit" />
            </RadioGroup>
          </FormControl>

          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, mb: 3 }}>
            <FormControlLabel
              control={
                <Switch
                  checked={values.headless}
                  onChange={(e) => handleChange('headless', e.target.checked)}
                />
              }
              label="Headless mode (run browser in background)"
            />
            <FormControlLabel
              control={
                <Switch
                  checked={values.enableScreenshots}
                  onChange={(e) => handleChange('enableScreenshots', e.target.checked)}
                />
              }
              label="Enable screenshots on test failures"
            />
          </Box>

          <TextField
            fullWidth
            label="API Key (optional)"
            type="password"
            value={values.apiKey}
            onChange={(e) => handleChange('apiKey', e.target.value)}
            helperText="Optional API key for enhanced features"
          />
        </Box>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button onClick={handleSave} variant="contained">
          Save Configuration
        </Button>
      </DialogActions>
    </Dialog>
  );
};

export default ConfigModal;