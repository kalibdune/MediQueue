import { z } from 'zod';
import { UserRoleSchema } from './auth';

export const AdminUserSchema = z.object({
    id: z.string(),
    email: z.string(),
    first_name: z.string(),
    last_name: z.string(),
    role: UserRoleSchema,
    is_active: z.boolean(),
    created_at: z.string(),
});
export type AdminUser = z.infer<typeof AdminUserSchema>;

export const AdminUserListSchema = z.object({
    total: z.number(),
    items: z.array(AdminUserSchema),
});
export type AdminUserList = z.infer<typeof AdminUserListSchema>;

export interface Cabinet {
    id: string;
    number: string;
    floor: number;
    description: string;
}

export interface MedicalService {
    id: string;
    name: string;
    duration_minutes: number;
    price_cents: number;
    currency: string;
    description: string;
}
