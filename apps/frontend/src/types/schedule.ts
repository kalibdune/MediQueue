import { z } from 'zod';

export const SlotSchema = z.object({
    id: z.string(),
    schedule_id: z.string(),
    starts_at_ts: z.number(),
    ends_at_ts: z.number(),
    is_reserved: z.boolean(),
});
export type Slot = z.infer<typeof SlotSchema>;
