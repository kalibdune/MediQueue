import { Typography, Table, Spin, Alert, Tag } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useQuery } from '@tanstack/react-query';
import { getDoctorByUserId } from '@/api/users';
import { listDoctorSchedules, type Schedule } from '@/api/schedule';
import { listAvailableSlots } from '@/api/schedule';
import { useAuthStore } from '@/store/auth';
import { tsToDate, tsToTime } from '@/utils/time';

function ScheduleRow({ schedule }: { schedule: Schedule }) {
    const { data: slots, isLoading } = useQuery({
        queryKey: ['slots', schedule.doctor_id, schedule.work_date_ts],
        queryFn: () =>
            listAvailableSlots(
                schedule.doctor_id,
                schedule.starts_at_ts,
                schedule.ends_at_ts,
            ),
        staleTime: 2 * 60_000,
    });

    const free = slots?.filter((s) => !s.is_reserved).length ?? 0;
    const total = slots?.length ?? 0;

    if (isLoading) return <Spin size="small" />;
    return (
        <span>
            {free}/{total} свободно
        </span>
    );
}

export default function SchedulePage() {
    const user = useAuthStore((s) => s.user);

    const { data: doctor, isLoading: loadingDoctor, error } = useQuery({
        queryKey: ['doctor-profile', user?.id],
        queryFn: () => getDoctorByUserId(user!.id),
        enabled: !!user,
        staleTime: 10 * 60_000,
    });

    const { data: scheduleList, isLoading: loadingSchedules } = useQuery({
        queryKey: ['doctor-schedules', doctor?.id],
        queryFn: () => listDoctorSchedules(doctor!.id),
        enabled: !!doctor,
        staleTime: 60_000,
    });

    if (loadingDoctor) return <Spin />;
    if (error) {
        return (
            <Alert
                type="warning"
                message="Профиль врача не найден"
                description="Убедитесь, что у вашего аккаунта создан профиль врача."
            />
        );
    }

    const columns: ColumnsType<Schedule> = [
        {
            title: 'Дата',
            key: 'date',
            render: (_, r) => tsToDate(r.work_date_ts),
            sorter: (a, b) => a.work_date_ts - b.work_date_ts,
            defaultSortOrder: 'ascend',
        },
        {
            title: 'Время работы',
            key: 'time',
            render: (_, r) =>
                `${tsToTime(r.starts_at_ts)} – ${tsToTime(r.ends_at_ts)}`,
        },
        {
            title: 'Слоты',
            key: 'slots',
            render: (_, r) => <ScheduleRow schedule={r} />,
        },
        {
            title: 'Статус',
            key: 'status',
            render: (_, r) => {
                const now = Math.floor(Date.now() / 1000);
                if (r.ends_at_ts < now) return <Tag>Завершён</Tag>;
                if (r.starts_at_ts <= now) return <Tag color="green">Идёт сейчас</Tag>;
                return <Tag color="blue">Предстоит</Tag>;
            },
        },
    ];

    return (
        <div>
            <Typography.Title level={4} style={{ marginBottom: 16 }}>
                Моё расписание
                {doctor && (
                    <Typography.Text type="secondary" style={{ fontSize: 14, marginLeft: 12 }}>
                        {doctor.specialty_name}
                    </Typography.Text>
                )}
            </Typography.Title>

            <Table<Schedule>
                rowKey="id"
                columns={columns}
                dataSource={scheduleList?.items ?? []}
                loading={loadingSchedules}
                pagination={{ pageSize: 14, hideOnSinglePage: true }}
                locale={{ emptyText: 'Расписание не задано' }}
            />
        </div>
    );
}
