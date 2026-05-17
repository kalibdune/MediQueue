import { useState } from 'react';
import {
    Table,
    Button,
    Modal,
    Form,
    Input,
    Space,
    App,
    type FormInstance,
} from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';

export interface ResourceColumn<T> {
    key: keyof T & string;
    title: string;
    editable?: boolean;
    inputType?: 'text' | 'number';
    render?: (value: unknown, record: T) => React.ReactNode;
}

interface Props<T extends { id: string }> {
    queryKey: string[];
    fetchFn: () => Promise<T[]>;
    updateFn: (id: string, data: Partial<T>) => Promise<T>;
    deleteFn: (id: string) => Promise<void>;
    columns: ResourceColumn<T>[];
    title: string;
    /** If provided, renders a create button (admin should create resources via seed/API directly;
     *  this is a placeholder for future extension). */
    createDisabled?: boolean;
}

export default function ResourceTable<T extends { id: string; name?: string }>({
    queryKey,
    fetchFn,
    updateFn,
    deleteFn,
    columns,
    title,
}: Props<T>) {
    const { modal, message } = App.useApp();
    const queryClient = useQueryClient();
    const [editRecord, setEditRecord] = useState<T | null>(null);
    const [form] = Form.useForm<Partial<T>>();

    const { data, isLoading } = useQuery({
        queryKey,
        queryFn: fetchFn,
        staleTime: 60_000,
    });

    const { mutate: doUpdate, isPending: updating } = useMutation({
        mutationFn: (values: Partial<T>) => updateFn(editRecord!.id, values),
        onSuccess() {
            queryClient.invalidateQueries({ queryKey });
            message.success('Сохранено');
            setEditRecord(null);
        },
        onError() {
            message.error('Не удалось сохранить');
        },
    });

    const { mutate: doDelete } = useMutation({
        mutationFn: (id: string) => deleteFn(id),
        onSuccess() {
            queryClient.invalidateQueries({ queryKey });
            message.success('Удалено');
        },
        onError() {
            message.error('Не удалось удалить. Возможно, есть связанные записи.');
        },
    });

    const handleEdit = (record: T) => {
        setEditRecord(record);
        form.setFieldsValue(record as Parameters<FormInstance['setFieldsValue']>[0]);
    };

    const handleDelete = (record: T) => {
        modal.confirm({
            title: `Удалить «${record.name ?? record.id}»?`,
            okText: 'Удалить',
            okButtonProps: { danger: true },
            cancelText: 'Отмена',
            onOk: () => doDelete(record.id),
        });
    };

    const tableColumns: ColumnsType<T> = [
        ...columns.map((col) => ({
            title: col.title,
            dataIndex: col.key as string,
            key: col.key as string,
            render: col.render ?? undefined,
            ellipsis: true,
        })),
        {
            title: '',
            key: '_actions',
            width: 100,
            render: (_: unknown, record: T) => (
                <Space size="small">
                    <Button
                        size="small"
                        icon={<EditOutlined />}
                        onClick={() => handleEdit(record)}
                    />
                    <Button
                        size="small"
                        danger
                        icon={<DeleteOutlined />}
                        onClick={() => handleDelete(record)}
                    />
                </Space>
            ),
        },
    ];

    return (
        <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
                <span style={{ fontSize: 18, fontWeight: 600 }}>{title}</span>
                <Button icon={<PlusOutlined />} disabled title="Создание через seed/API">
                    Добавить
                </Button>
            </div>

            <Table<T>
                rowKey="id"
                columns={tableColumns}
                dataSource={data ?? []}
                loading={isLoading}
                pagination={{ pageSize: 10, hideOnSinglePage: true }}
                locale={{ emptyText: 'Нет данных' }}
            />

            <Modal
                open={!!editRecord}
                title="Редактировать"
                onCancel={() => setEditRecord(null)}
                onOk={() => form.submit()}
                okText="Сохранить"
                cancelText="Отмена"
                confirmLoading={updating}
                destroyOnClose
            >
                <Form
                    form={form}
                    layout="vertical"
                    onFinish={(values) => doUpdate(values as Partial<T>)}
                >
                    {columns
                        .filter((c) => c.editable)
                        .map((col) => (
                            <Form.Item
                                key={col.key as string}
                                name={col.key as string}
                                label={col.title}
                            >
                                {col.inputType === 'number' ? (
                                    <Input type="number" />
                                ) : (
                                    <Input />
                                )}
                            </Form.Item>
                        ))}
                </Form>
            </Modal>
        </div>
    );
}
