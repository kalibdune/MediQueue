import { apiClient } from './client';
import type { Specialty, Doctor, DoctorList } from '@/types/user';

export async function listSpecialties(): Promise<Specialty[]> {
    const res = await apiClient.get<Specialty[]>('/users/specialties');
    return res.data;
}

export async function listDoctors(
    specialtyId: string,
    limit = 50,
    offset = 0,
): Promise<DoctorList> {
    const res = await apiClient.get<DoctorList>('/users/doctors', {
        params: { specialty_id: specialtyId, limit, offset },
    });
    return res.data;
}

export async function getDoctorByUserId(userId: string): Promise<Doctor> {
    const res = await apiClient.get<Doctor>(`/users/doctors/${userId}`);
    return res.data;
}

export async function createPatientProfile(): Promise<void> {
    await apiClient.post('/users/me/patient', {});
}
