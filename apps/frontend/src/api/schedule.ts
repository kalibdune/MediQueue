import { apiClient } from './client';
import type { Slot } from '@/types/schedule';
import type { MedicalService } from '@/types/admin';

export interface Schedule {
    id: string;
    doctor_id: string;
    work_date_ts: number;
    starts_at_ts: number;
    ends_at_ts: number;
    cabinet_id: string;
    slot_count: number;
}

export interface ScheduleList {
    total: number;
    items: Schedule[];
}

export async function listAvailableSlots(
    doctorId: string,
    dateFromTs?: number,
    dateToTs?: number,
): Promise<Slot[]> {
    const res = await apiClient.get<Slot[]>(`/schedule/doctors/${doctorId}/slots`, {
        params: {
            ...(dateFromTs ? { date_from_ts: dateFromTs } : {}),
            ...(dateToTs ? { date_to_ts: dateToTs } : {}),
        },
    });
    return res.data;
}

export async function listMedicalServices(): Promise<MedicalService[]> {
    const res = await apiClient.get<MedicalService[]>('/schedule/services');
    return res.data;
}

export async function listDoctorSchedules(
    doctorId: string,
    dateFromTs?: number,
    dateToTs?: number,
): Promise<ScheduleList> {
    const res = await apiClient.get<ScheduleList>(`/schedule/doctors/${doctorId}/schedules`, {
        params: {
            ...(dateFromTs ? { date_from_ts: dateFromTs } : {}),
            ...(dateToTs ? { date_to_ts: dateToTs } : {}),
            limit: 30,
        },
    });
    return res.data;
}
