import React from 'react';
import { createRoot } from 'react-dom/client';
import '@uipath/apollo-core/tokens/css/theme-variables.css';
import '@uipath/apollo-wind/fonts/font.css';
import '@uipath/apollo-wind/styles.css';
import './app.css';
import { App } from './App';
import { applyTheme, readTheme } from './themePreference.mjs';

applyTheme(document.documentElement, readTheme(), document.body);
createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>);
