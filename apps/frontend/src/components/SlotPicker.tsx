import { Button, Flex, Typography, Empty } from 'antd';
import type { Slot } from '@/types/schedule';
import { tsToDate, tsToTime, groupSlotsByDate } from '@/utils/time';

interface Props {
    slots: Slot[];
    selectedSlotId?: string;
    onSelect: (slot: Slot) => void;
}

export default function SlotPicker({ slots, selectedSlotId, onSelect }: Props) {
    const free = slots.filter((s) => !s.is_reserved);

    if (free.length === 0) {
        return <Empty description="Свободных слотов нет" />;
    }

    const byDate = groupSlotsByDate(free);

    return (
        <div>
            {Array.from(byDate.entries()).map(([dateKey, daySlots]) => (
                <div key={dateKey} style={{ marginBottom: 20 }}>
                    <Typography.Text strong style={{ display: 'block', marginBottom: 8 }}>
                        {tsToDate(daySlots[0].starts_at_ts)}
                    </Typography.Text>
                    <Flex wrap gap={8}>
                        {daySlots.map((slot) => (
                            <Button
                                key={slot.id}
                                type={selectedSlotId === slot.id ? 'primary' : 'default'}
                                onClick={() => onSelect(slot)}
                                style={{ minWidth: 72 }}
                            >
                                {tsToTime(slot.starts_at_ts)}
                            </Button>
                        ))}
                    </Flex>
                </div>
            ))}
        </div>
    );
}
