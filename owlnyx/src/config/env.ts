const defaultApiUrl = `${window.location.protocol}//${window.location.hostname}:8000/api`;
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? defaultApiUrl).replace(/\/+$/, '');
export const RECOGNITION_WS_URL = `${API_BASE_URL.replace(/^http/, 'ws')}/ws/recognition`;
export const APP_VERSION = '0.2.0';
