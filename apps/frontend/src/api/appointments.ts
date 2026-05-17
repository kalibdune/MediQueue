import { apiClient } from './client';
import type { Appointment, AppointmentList, BookPayload } from '@/types/appointment';

export async function bookAppointment(data: BookPayload): Promise<Appointment> {
    const res = await apiClient.post<Appointment>('/appointments', data);
    return res.data;
}

export async function listMyAppointments(
    status = '',
    limit = 50,
    offset = 0,
): Promise<AppointmentList> {
    const res = await apiClient.get<AppointmentList>('/appointments/mine', {
        params: { status, limit, offset },
    });
    return res.data;
}

export async function cancelAppointment(id: string): Promise<Appointment> {
    const res = await apiClient.post<Appointment>(`/appointments/${id}/cancel`);
    return res.data;
}
