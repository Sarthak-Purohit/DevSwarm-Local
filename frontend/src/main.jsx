import React from 'react';
import ReactDOM from 'react-dom/client';
// Fonts are bundled locally (no CDN) so the dashboard stays fully air-gapped.
import '@fontsource-variable/inter';
import '@fontsource-variable/jetbrains-mono';
import App from './App';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
