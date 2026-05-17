import { useState } from 'react';
import {
    Typography,
    Table,
    Button,
    Flex,
    Segmented,
    App,
} from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { listMyAppointments, cancelAppointment } from '@/api/appointments';
import AppointmentStatusTag from '@/components/AppointmentStatusTag';
import type { Appointment, AppointmentStatus } from '@/types/appointment';
import { tsToDateTime } from '@/utils/time';

const ACTIVE_STATUSES = ['created', 'confirmed'];
const FILTER_OPTIONS = [
    { label: 'Активные', value: 'active' },
    { label: 'Все', value: 'all' },
];

export default function AppointmentsPage() {
    const { modal, message } = App.useApp();
    const navigate = useNavigate();
    const queryClient = useQueryClient();
    const [filter, setFilter] = useState<'active' | 'all'>('active');

    const { data, isLoading } = useQuery({
        queryKey: ['appointments', filter],
        queryFn: () => listMyAppointments(),
        staleTime: 30_000,
    });

    const { mutate: doCancel, isPending: cancelling } = useMutation({
        mutationFn: (id: string) => cancelAppointment(id),
        onSuccess() {
            queryClient.invalidateQueries({ queryKey: ['appointments'] });
            message.success('Запись отменена');
        },
        onError() {
            message.error('Не удалось отменить запись');
        },
    });

    const handleCancel = (appt: Appointment) => {
        modal.confirm({
            title: 'Отменить запись?',
            content: `Запись на ${tsToDateTime(appt.starts_at_ts)}`,
            okText: 'Отменить',
            okButtonProps: { danger: true },
            cancelText: 'Назад',
            onOk: () => doCancel(appt.id),
        });
    };

    const rows = (data?.items ?? []).filter((a) =>
        filter === 'active' ? ACTIVE_STATUSES.includes(a.status) : true,
    );

    const columns: ColumnsType<Appointment> = [
        {
            title: 'Дата и время',
            key: 'time',
            render: (_, r) => tsToDateTime(r.starts_at_ts),
            sorter: (a, b) => a.starts_at_ts - b.starts_at_ts,
            defaultSortOrder: 'ascend',
        },
        {
            title: 'Статус',
            dataIndex: 'status',
            key: 'status',
            render: (s: AppointmentStatus) => <AppointmentStatusTag status={s} />,
        },
        {
            title: 'Заметки',
            dataIndex: 'notes',
            key: 'notes',
            render: (v: string) => v || '—',
            ellipsis: true,
        },
        {
            title: '',
            key: 'actions',
            width: 120,
            render: (_, r) =>
                ACTIVE_STATUSES.includes(r.status) ? (
                    <Button
                        size="small"
                        danger
                        loading={cancelling}
                        onClick={() => handleCancel(r)}
                    >
                        Отменить
                    </Button>
                ) : null,
        },
    ];

    return (
        <div>
            <Flex justify="space-between" align="center" style={{ marginBottom: 16 }}>
                <Typography.Title level={4} style={{ margin: 0 }}>
                    Мои записи
                </Typography.Title>
                <Flex gap={12} align="center">
                    <Segmented
                        options={FILTER_OPTIONS}
                        value={filter}
                        onChange={(v) => setFilter(v as 'active' | 'all')}
                    />
                    <Button
                        type="primary"
                        icon={<PlusOutlined />}
                        onClick={() => navigate('/book')}
                    >
                        Записаться
                    </Button>
                </Flex>
            </Flex>

            <Table<Appointment>
                rowKey="id"
                columns={columns}
                dataSource={rows}
                loading={isLoading}
                pagination={{ pageSize: 10, hideOnSinglePage: true }}
                locale={{ emptyText: 'Нет записей' }}
            />
        </div>
    );
}
