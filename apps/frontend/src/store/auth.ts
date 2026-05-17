import { create } from 'zustand';

export type UserRole = 'patient' | 'doctor' | 'admin';

export interface CurrentUser {
    id: string;
    email: string;
    firstName: string;
    lastName: string;
    role: UserRole;
    isActive: boolean;
}

interface AuthState {
    /** Short-lived token — kept in memory only (never localStorage). */
    accessToken: string | null;
    user: CurrentUser | null;
    setTokens: (accessToken: string, refreshToken: string) => void;
    setUser: (user: CurrentUser) => void;
    clearAuth: () => void;
}

const REFRESH_KEY = 'mq_refresh';

export const useAuthStore = create<AuthState>((set) => ({
    accessToken: null,
    user: null,

    setTokens(accessToken, refreshToken) {
        localStorage.setItem(REFRESH_KEY, refreshToken);
        set({ accessToken });
    },

    setUser(user) {
        set({ user });
    },

    clearAuth() {
        localStorage.removeItem(REFRESH_KEY);
        set({ accessToken: null, user: null });
    },
}));

export const getRefreshToken = () => localStorage.getItem(REFRESH_KEY);
