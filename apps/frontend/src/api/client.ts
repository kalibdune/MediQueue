import axios, {
    type AxiosError,
    type AxiosRequestConfig,
    type InternalAxiosRequestConfig,
} from 'axios';
import { v4 as uuidv4 } from 'uuid';
import { getRefreshToken, useAuthStore } from '@/store/auth';

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api';

export const apiClient = axios.create({
    baseURL: BASE_URL,
    headers: { 'Content-Type': 'application/json' },
});

// ── Request interceptor ──────────────────────────────────────────────────────

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
    const token = useAuthStore.getState().accessToken;
    if (token) {
        config.headers.Authorization = `Bearer ${token}`;
    }
    // Сквозная трассировка — factor XI / architecture.md §12
    config.headers['X-Request-Id'] = uuidv4();
    return config;
});

// ── Response interceptor — silent token refresh ──────────────────────────────

let refreshing: Promise<string> | null = null;

apiClient.interceptors.response.use(
    (response) => response,
    async (error: AxiosError) => {
        const original = error.config as AxiosRequestConfig & { _retry?: boolean };

        if (error.response?.status !== 401 || original._retry) {
            return Promise.reject(error);
        }

        original._retry = true;

        const refreshToken = getRefreshToken();
        if (!refreshToken) {
            useAuthStore.getState().clearAuth();
            window.location.replace('/login');
            return Promise.reject(error);
        }

        // Одновременно прилетело несколько 401 — делаем один refresh
        if (!refreshing) {
            refreshing = axios
                .post<{ access_token: string; refresh_token: string }>(
                    `${BASE_URL}/auth/refresh`,
                    { refresh_token: refreshToken },
                )
                .then((res) => {
                    const { access_token, refresh_token } = res.data;
                    useAuthStore.getState().setTokens(access_token, refresh_token);
                    return access_token;
                })
                .catch((err) => {
                    useAuthStore.getState().clearAuth();
                    window.location.replace('/login');
                    return Promise.reject(err);
                })
                .finally(() => {
                    refreshing = null;
                });
        }

        const newToken = await refreshing;
        original.headers = {
            ...original.headers,
            Authorization: `Bearer ${newToken}`,
        };
        return apiClient(original);
    },
);
