import React from 'react';
import FileUploadZone from './FileUpload/FileUploadZone';

interface FileUploadProps {
  onFileLoaded: (content: string) => void;
  acceptedFileTypes?: string[];
  maxSize?: number;
}

const FileUpload: React.FC<FileUploadProps> = ({
  onFileLoaded,
  acceptedFileTypes = ['.txt', '.md'],
  maxSize = 5 * 1024 * 1024, // 5MB default
}) => {
  const handleFileUpload = (file: File, content: string) => {
    onFileLoaded(content);
  };

  return (
    <FileUploadZone
      onFileUpload={handleFileUpload}
      acceptedFileTypes={acceptedFileTypes}
      maxFileSize={maxSize}
      multiple={false}
    />
  );
};

export default FileUpload;