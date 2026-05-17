import { apiClient } from './client';
import type { Specialty } from '@/types/user';
import type { AdminUser, AdminUserList, Cabinet, MedicalService } from '@/types/admin';

// ── Specialties ──────────────────────────────────────────────────────────────

export async function updateSpecialty(
    id: string,
    data: { name?: string; description?: string },
): Promise<Specialty> {
    const res = await apiClient.patch<Specialty>(`/admin/specialties/${id}`, data);
    return res.data;
}

export async function deleteSpecialty(id: string): Promise<void> {
    await apiClient.delete(`/admin/specialties/${id}`);
}

// ── Cabinets ─────────────────────────────────────────────────────────────────

export async function updateCabinet(
    id: string,
    data: { number?: string; floor?: number; description?: string },
): Promise<Cabinet> {
    const res = await apiClient.patch<Cabinet>(`/admin/cabinets/${id}`, data);
    return res.data;
}

export async function deleteCabinet(id: string): Promise<void> {
    await apiClient.delete(`/admin/cabinets/${id}`);
}

// ── Medical services ─────────────────────────────────────────────────────────

export async function updateMedicalService(
    id: string,
    data: { name?: string; duration_minutes?: number; price_cents?: number; description?: string },
): Promise<MedicalService> {
    const res = await apiClient.patch<MedicalService>(`/admin/services/${id}`, {
        ...data,
        price_cents: data.price_cents ?? -1,
    });
    return res.data;
}

export async function deleteMedicalService(id: string): Promise<void> {
    await apiClient.delete(`/admin/services/${id}`);
}

// ── Users ────────────────────────────────────────────────────────────────────

export async function listAdminUsers(
    params: { role?: string; q?: string; limit?: number; offset?: number } = {},
): Promise<AdminUserList> {
    const res = await apiClient.get<AdminUserList>('/admin/users', { params });
    return res.data;
}

export async function setUserActive(userId: string, isActive: boolean): Promise<AdminUser> {
    const res = await apiClient.patch<AdminUser>(`/admin/users/${userId}/active`, {
        is_active: isActive,
    });
    return res.data;
}

export async function changeUserRole(userId: string, role: string): Promise<AdminUser> {
    const res = await apiClient.patch<AdminUser>(`/admin/users/${userId}/role`, { role });
    return res.data;
}
