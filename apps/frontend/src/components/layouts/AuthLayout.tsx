import { Outlet } from 'react-router-dom';
import { Flex, Typography } from 'antd';

export default function AuthLayout() {
    return (
        <Flex
            vertical
            align="center"
            justify="center"
            style={{ minHeight: '100vh', background: '#f0f2f5', padding: 24 }}
        >
            <Typography.Title level={3} style={{ marginBottom: 24 }}>
                MediQueue
            </Typography.Title>
            <Outlet />
        </Flex>
    );
}
