import { useState, useCallback } from 'react';
import { Badge, Popover, List, Button, Typography, Empty } from 'antd';
import { BellOutlined, DeleteOutlined } from '@ant-design/icons';
import { useNotifications, type WsNotification } from '@/ws/useNotifications';

const EVENT_LABELS: Record<string, string> = {
    'appointment.booked': 'Запись создана',
    'appointment.cancelled': 'Запись отменена',
    'appointment.confirmed': 'Подтверждена врачом',
    'appointment.completed': 'Приём завершён',
};

export default function NotificationBell() {
    const [items, setItems] = useState<WsNotification[]>([]);
    const [open, setOpen] = useState(false);

    const handleMessage = useCallback((n: WsNotification) => {
        setItems((prev) => [n, ...prev].slice(0, 20));
    }, []);

    useNotifications(handleMessage);

    const unread = items.length;

    const content = (
        <div style={{ width: 280 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <Typography.Text strong>Уведомления</Typography.Text>
                {unread > 0 && (
                    <Button
                        size="small"
                        type="text"
                        icon={<DeleteOutlined />}
                        onClick={() => setItems([])}
                    >
                        Очистить
                    </Button>
                )}
            </div>

            {items.length === 0 ? (
                <Empty description="Нет уведомлений" image={Empty.PRESENTED_IMAGE_SIMPLE} />
            ) : (
                <List
                    size="small"
                    dataSource={items}
                    renderItem={(item, idx) => (
                        <List.Item key={idx} style={{ padding: '6px 0' }}>
                            <Typography.Text style={{ fontSize: 13 }}>
                                {EVENT_LABELS[item.event_type] ?? item.event_type}
                            </Typography.Text>
                        </List.Item>
                    )}
                />
            )}
        </div>
    );

    return (
        <Popover
            content={content}
            trigger="click"
            open={open}
            onOpenChange={setOpen}
            placement="bottomRight"
        >
            <Badge count={unread} size="small" offset={[-2, 2]}>
                <Button
                    type="text"
                    shape="circle"
                    icon={<BellOutlined style={{ fontSize: 18 }} />}
                />
            </Badge>
        </Popover>
    );
}
