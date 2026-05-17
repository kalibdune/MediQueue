import { z } from 'zod';

export const SpecialtySchema = z.object({
    id: z.string(),
    name: z.string(),
    description: z.string(),
});
export type Specialty = z.infer<typeof SpecialtySchema>;

export const DoctorSchema = z.object({
    id: z.string(),
    user_id: z.string(),
    specialty_id: z.string(),
    specialty_name: z.string(),
    bio: z.string(),
    created_at: z.string(),
});
export type Doctor = z.infer<typeof DoctorSchema>;

export const DoctorListSchema = z.object({
    total: z.number(),
    items: z.array(DoctorSchema),
});
export type DoctorList = z.infer<typeof DoctorListSchema>;
