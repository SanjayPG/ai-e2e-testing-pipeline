import { useThemeContext } from '../theme/ThemeProvider';

export const useTheme = () => {
  const themeContext = useThemeContext();
  
  return {
    isDarkMode: themeContext.mode === 'dark',
    mode: themeContext.mode,
    toggleTheme: themeContext.toggleColorMode,
  };
};