import { Tag } from 'antd';
import type { AppointmentStatus } from '@/types/appointment';

const CONFIG: Record<AppointmentStatus, { color: string; label: string }> = {
    created: { color: 'blue', label: 'Ожидает' },
    confirmed: { color: 'green', label: 'Подтверждена' },
    completed: { color: 'default', label: 'Завершена' },
    cancelled_by_patient: { color: 'red', label: 'Отменена вами' },
    cancelled_by_clinic: { color: 'orange', label: 'Отменена клиникой' },
};

interface Props {
    status: AppointmentStatus;
}

export default function AppointmentStatusTag({ status }: Props) {
    const { color, label } = CONFIG[status] ?? { color: 'default', label: status };
    return <Tag color={color}>{label}</Tag>;
}
