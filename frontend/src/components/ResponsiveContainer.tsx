import React, { ReactNode } from 'react';
import { Container, ContainerProps } from '@mui/material';
import { useTheme, useMediaQuery } from '@mui/material';

interface ResponsiveContainerProps extends Omit<ContainerProps, 'maxWidth'> {
  children: ReactNode;
}

const ResponsiveContainer: React.FC<ResponsiveContainerProps> = ({ 
  children, 
  ...props 
}) => {
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down('md'));
  const isTablet = useMediaQuery(theme.breakpoints.down('lg'));

  const getMaxWidth = () => {
    if (isMobile) return 'sm';
    if (isTablet) return 'md';
    return 'lg';
  };

  return (
    <Container maxWidth={getMaxWidth()} {...props}>
      {children}
    </Container>
  );
};

export default ResponsiveContainer;