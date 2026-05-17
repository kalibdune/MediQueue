import { z } from 'zod';

// ── Enums ────────────────────────────────────────────────────────────────────

export const UserRoleSchema = z.enum(['patient', 'doctor', 'admin']);
export type UserRole = z.infer<typeof UserRoleSchema>;

// ── Shared ───────────────────────────────────────────────────────────────────

export const TokensSchema = z.object({
    access_token: z.string(),
    refresh_token: z.string(),
    token_type: z.string(),
    access_expires_at: z.string(),
    refresh_expires_at: z.string(),
});

export const UserSchema = z.object({
    id: z.string(),
    email: z.string().email(),
    first_name: z.string(),
    last_name: z.string(),
    role: UserRoleSchema,
    is_active: z.boolean(),
});

export const AuthResponseSchema = z.object({
    tokens: TokensSchema,
    user: UserSchema,
});

export type AuthResponse = z.infer<typeof AuthResponseSchema>;
export type UserDto = z.infer<typeof UserSchema>;

// ── Request forms ────────────────────────────────────────────────────────────

export const LoginFormSchema = z.object({
    email: z.string().email('Некорректный email'),
    password: z.string().min(1, 'Введите пароль'),
});
export type LoginForm = z.infer<typeof LoginFormSchema>;

export const RegisterFormSchema = z
    .object({
        email: z.string().email('Некорректный email'),
        first_name: z.string().min(1, 'Обязательное поле').max(128),
        last_name: z.string().min(1, 'Обязательное поле').max(128),
        password: z.string().min(8, 'Минимум 8 символов').max(256),
        confirm_password: z.string(),
    })
    .refine((d) => d.password === d.confirm_password, {
        message: 'Пароли не совпадают',
        path: ['confirm_password'],
    });
export type RegisterForm = z.infer<typeof RegisterFormSchema>;
