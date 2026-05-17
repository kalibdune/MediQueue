import { useState } from 'react';
import {
    Typography,
    Table,
    Switch,
    Select,
    Input,
    Flex,
    App,
    Tag,
} from 'antd';
import { SearchOutlined } from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { listAdminUsers, setUserActive, changeUserRole } from '@/api/admin';
import type { AdminUser } from '@/types/admin';
import type { UserRole } from '@/types/auth';

const ROLE_LABELS: Record<UserRole, string> = {
    patient: 'Пациент',
    doctor: 'Врач',
    admin: 'Администратор',
};

const ROLE_COLORS: Record<UserRole, string> = {
    patient: 'blue',
    doctor: 'green',
    admin: 'red',
};

export default function UsersPage() {
    const { message } = App.useApp();
    const queryClient = useQueryClient();
    const [search, setSearch] = useState('');
    const [roleFilter, setRoleFilter] = useState<string>('');

    const { data, isLoading } = useQuery({
        queryKey: ['admin-users', roleFilter, search],
        queryFn: () => listAdminUsers({ role: roleFilter, q: search, limit: 100 }),
        staleTime: 30_000,
    });

    const { mutate: doSetActive } = useMutation({
        mutationFn: ({ id, active }: { id: string; active: boolean }) =>
            setUserActive(id, active),
        onSuccess() {
            queryClient.invalidateQueries({ queryKey: ['admin-users'] });
        },
        onError() {
            message.error('Не удалось изменить статус');
        },
    });

    const { mutate: doChangeRole } = useMutation({
        mutationFn: ({ id, role }: { id: string; role: string }) =>
            changeUserRole(id, role),
        onSuccess() {
            queryClient.invalidateQueries({ queryKey: ['admin-users'] });
            message.success('Роль обновлена');
        },
        onError() {
            message.error('Не удалось изменить роль');
        },
    });

    const columns: ColumnsType<AdminUser> = [
        {
            title: 'Email',
            dataIndex: 'email',
            key: 'email',
            ellipsis: true,
        },
        {
            title: 'Имя',
            key: 'name',
            render: (_, r) => `${r.first_name} ${r.last_name}`,
        },
        {
            title: 'Роль',
            dataIndex: 'role',
            key: 'role',
            render: (role: UserRole, r) => (
                <Select
                    size="small"
                    value={role}
                    style={{ width: 140 }}
                    onChange={(v) => doChangeRole({ id: r.id, role: v })}
                    options={Object.entries(ROLE_LABELS).map(([k, v]) => ({
                        value: k,
                        label: <Tag color={ROLE_COLORS[k as UserRole]}>{v}</Tag>,
                    }))}
                />
            ),
        },
        {
            title: 'Активен',
            dataIndex: 'is_active',
            key: 'is_active',
            render: (active: boolean, r) => (
                <Switch
                    size="small"
                    checked={active}
                    onChange={(v) => doSetActive({ id: r.id, active: v })}
                />
            ),
        },
    ];

    return (
        <div>
            <Flex justify="space-between" align="center" style={{ marginBottom: 16 }}>
                <Typography.Title level={4} style={{ margin: 0 }}>
                    Пользователи
                </Typography.Title>
                <Flex gap={8}>
                    <Select
                        placeholder="Роль"
                        allowClear
                        style={{ width: 140 }}
                        value={roleFilter || undefined}
                        onChange={(v) => setRoleFilter(v ?? '')}
                        options={Object.entries(ROLE_LABELS).map(([k, v]) => ({
                            value: k,
                            label: v,
                        }))}
                    />
                    <Input
                        placeholder="Поиск по email / имени"
                        prefix={<SearchOutlined />}
                        style={{ width: 220 }}
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        allowClear
                    />
                </Flex>
            </Flex>

            <Table<AdminUser>
                rowKey="id"
                columns={columns}
                dataSource={data?.items ?? []}
                loading={isLoading}
                pagination={{ pageSize: 20, hideOnSinglePage: true }}
                locale={{ emptyText: 'Нет пользователей' }}
            />
        </div>
    );
}
