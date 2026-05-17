import { apiClient } from './client';
import type { AuthResponse, UserDto, LoginForm, RegisterForm } from '@/types/auth';

export async function login(data: LoginForm): Promise<AuthResponse> {
    const res = await apiClient.post<AuthResponse>('/auth/login', {
        email: data.email,
        password: data.password,
    });
    return res.data;
}

export async function register(data: RegisterForm): Promise<AuthResponse> {
    const res = await apiClient.post<AuthResponse>('/auth/register', {
        email: data.email,
        first_name: data.first_name,
        last_name: data.last_name,
        password: data.password,
        role: 'patient',
    });
    return res.data;
}

export async function refreshTokens(refreshToken: string): Promise<AuthResponse> {
    const res = await apiClient.post<AuthResponse>('/auth/refresh', {
        refresh_token: refreshToken,
    });
    return res.data;
}

export async function logout(refreshToken: string): Promise<void> {
    await apiClient.post('/auth/logout', { refresh_token: refreshToken });
}

export async function getMe(): Promise<UserDto> {
    const res = await apiClient.get<UserDto>('/auth/me');
    return res.data;
}
