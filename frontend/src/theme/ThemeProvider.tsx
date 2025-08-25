import React, { createContext, useContext, useState, useMemo, ReactNode } from 'react';
import { ThemeProvider as MuiThemeProvider, PaletteMode } from '@mui/material';
import CssBaseline from '@mui/material/CssBaseline';
import { createAppTheme } from './theme';

type ThemeContextType = {
  mode: PaletteMode;
  toggleColorMode: () => void;
};

const ThemeContext = createContext<ThemeContextType>({
  mode: 'light',
  toggleColorMode: () => {},
});

export const useThemeContext = () => useContext(ThemeContext);

type ThemeProviderProps = {
  children: ReactNode;
};

export const ThemeProvider: React.FC<ThemeProviderProps> = ({ children }) => {
  // Get the user's preferred color scheme or use saved preference from localStorage
  const prefersDarkMode = typeof window !== 'undefined' && window.matchMedia 
    ? window.matchMedia('(prefers-color-scheme: dark)').matches 
    : false;
  const savedMode = typeof window !== 'undefined' && window.localStorage
    ? localStorage.getItem('themeMode') as PaletteMode | null
    : null;
  const [mode, setMode] = useState<PaletteMode>(savedMode || (prefersDarkMode ? 'dark' : 'light'));

  // Toggle between light and dark mode
  const toggleColorMode = () => {
    const newMode = mode === 'light' ? 'dark' : 'light';
    setMode(newMode);
    if (typeof window !== 'undefined' && window.localStorage) {
      localStorage.setItem('themeMode', newMode);
    }
  };

  // Create the theme based on the current mode
  const theme = useMemo(() => createAppTheme(mode), [mode]);

  // Context value
  const themeContextValue = useMemo(
    () => ({
      mode,
      toggleColorMode,
    }),
    [mode, toggleColorMode]
  );

  return (
    <ThemeContext.Provider value={themeContextValue}>
      <MuiThemeProvider theme={theme}>
        <CssBaseline /> {/* Normalize CSS */}
        {children}
      </MuiThemeProvider>
    </ThemeContext.Provider>
  );
};