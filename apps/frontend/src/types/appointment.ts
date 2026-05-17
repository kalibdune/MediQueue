import { z } from 'zod';

export const AppointmentStatusSchema = z.enum([
    'created',
    'confirmed',
    'completed',
    'cancelled_by_patient',
    'cancelled_by_clinic',
]);
export type AppointmentStatus = z.infer<typeof AppointmentStatusSchema>;

export const AppointmentSchema = z.object({
    id: z.string(),
    patient_id: z.string(),
    doctor_id: z.string(),
    slot_id: z.string(),
    service_id: z.string(),
    starts_at_ts: z.number(),
    ends_at_ts: z.number(),
    status: AppointmentStatusSchema,
    notes: z.string(),
    idempotency_key: z.string(),
    created_at: z.string(),
    updated_at: z.string(),
});
export type Appointment = z.infer<typeof AppointmentSchema>;

export const AppointmentListSchema = z.object({
    total: z.number(),
    items: z.array(AppointmentSchema),
});
export type AppointmentList = z.infer<typeof AppointmentListSchema>;

export interface BookPayload {
    slot_id: string;
    doctor_user_id: string;
    service_id?: string;
    notes?: string;
    idempotency_key: string;
}
