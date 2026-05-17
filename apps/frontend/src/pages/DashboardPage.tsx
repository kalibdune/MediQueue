import { Typography } from 'antd';
import { useAuthStore } from '@/store/auth';

export default function DashboardPage() {
    const user = useAuthStore((s) => s.user);
    return (
        <Typography.Title level={4}>
            Добро пожаловать{user ? `, ${user.firstName}` : ''}!
        </Typography.Title>
    );
}
