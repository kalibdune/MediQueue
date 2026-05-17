import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { App } from 'antd';
import { useNavigate, useLocation } from 'react-router-dom';
import { login, register, logout, getMe } from '@/api/auth';
import { createPatientProfile } from '@/api/users';
import { useAuthStore, getRefreshToken } from '@/store/auth';
import type { LoginForm, RegisterForm } from '@/types/auth';

export const ME_KEY = ['me'] as const;

// ── Current user ─────────────────────────────────────────────────────────────

export function useCurrentUser() {
    const accessToken = useAuthStore((s) => s.accessToken);
    return useQuery({
        queryKey: ME_KEY,
        queryFn: getMe,
        enabled: !!accessToken,
        staleTime: 5 * 60_000,
    });
}

// ── Login ────────────────────────────────────────────────────────────────────

export function useLogin() {
    const { message } = App.useApp();
    const navigate = useNavigate();
    const location = useLocation();
    const { setTokens, setUser } = useAuthStore();
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: async (data: LoginForm) => {
            const response = await login(data);
            // Кладём токен до ensurePatientProfile — он нужен для авторизованного запроса
            setTokens(response.tokens.access_token, response.tokens.refresh_token);
            // Гарантируем наличие профиля пациента (idempotent: ConflictError → return existing)
            if (response.user.role === 'patient') {
                await createPatientProfile();
            }
            return response;
        },
        onSuccess(response) {
            setUser({
                id: response.user.id,
                email: response.user.email,
                firstName: response.user.first_name,
                lastName: response.user.last_name,
                role: response.user.role,
                isActive: response.user.is_active,
            });
            queryClient.setQueryData(ME_KEY, response.user);
            const from = (location.state as { from?: Location })?.from?.pathname ?? '/dashboard';
            navigate(from, { replace: true });
        },
        onError() {
            message.error('Неверный email или пароль');
        },
    });
}

// ── Register ─────────────────────────────────────────────────────────────────

export function useRegister() {
    const { message } = App.useApp();
    const navigate = useNavigate();
    const { setTokens, setUser } = useAuthStore();
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: async (data: RegisterForm) => {
            const response = await register(data);
            // Токены нужны для следующего запроса — кладём в стор до POST /users/me/patient
            setTokens(response.tokens.access_token, response.tokens.refresh_token);
            // Создаём профиль пациента сразу после регистрации — бронирование требует его наличия
            await createPatientProfile();
            return response;
        },
        onSuccess(response) {
            setUser({
                id: response.user.id,
                email: response.user.email,
                firstName: response.user.first_name,
                lastName: response.user.last_name,
                role: response.user.role,
                isActive: response.user.is_active,
            });
            queryClient.setQueryData(ME_KEY, response.user);
            message.success('Регистрация успешна');
            navigate('/dashboard', { replace: true });
        },
        onError() {
            message.error('Не удалось зарегистрироваться. Возможно, email уже занят.');
        },
    });
}

// ── Logout ───────────────────────────────────────────────────────────────────

export function useLogout() {
    const { clearAuth } = useAuthStore();
    const navigate = useNavigate();
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: () => {
            const rt = getRefreshToken();
            return rt ? logout(rt) : Promise.resolve();
        },
        onSettled() {
            clearAuth();
            queryClient.clear();
            navigate('/login', { replace: true });
        },
    });
}
