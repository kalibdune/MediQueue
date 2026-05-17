import { useState } from 'react';
import { Outlet, useNavigate, useLocation } from 'react-router-dom';
import { Layout, Menu, Typography, Avatar, Dropdown, type MenuProps } from 'antd';
import {
    CalendarOutlined,
    TeamOutlined,
    ScheduleOutlined,
    UserOutlined,
    MedicineBoxOutlined,
    HomeOutlined,
    LogoutOutlined,
    SettingOutlined,
} from '@ant-design/icons';
import { useAuthStore, type UserRole } from '@/store/auth';
import { useLogout } from '@/hooks/useAuth';
import NotificationBell from '@/components/NotificationBell';

const { Header, Sider, Content } = Layout;

function buildMenuItems(role: UserRole): MenuProps['items'] {
    const common = [
        { key: '/dashboard', icon: <HomeOutlined />, label: 'Главная' },
    ];

    if (role === 'patient') {
        return [
            ...common,
            { key: '/book', icon: <CalendarOutlined />, label: 'Записаться' },
            { key: '/appointments', icon: <ScheduleOutlined />, label: 'Мои записи' },
        ];
    }

    if (role === 'doctor') {
        return [
            ...common,
            { key: '/schedule', icon: <CalendarOutlined />, label: 'Моё расписание' },
            { key: '/doctor/appointments', icon: <ScheduleOutlined />, label: 'Записи пациентов' },
        ];
    }

    // admin
    return [
        ...common,
        {
            key: 'admin',
            icon: <SettingOutlined />,
            label: 'Администрирование',
            children: [
                { key: '/admin/users', icon: <TeamOutlined />, label: 'Пользователи' },
                { key: '/admin/specialties', icon: <MedicineBoxOutlined />, label: 'Специальности' },
                { key: '/admin/cabinets', icon: <HomeOutlined />, label: 'Кабинеты' },
                { key: '/admin/services', icon: <UserOutlined />, label: 'Услуги' },
            ],
        },
    ];
}

export default function AppLayout() {
    const [collapsed, setCollapsed] = useState(false);
    const navigate = useNavigate();
    const location = useLocation();
    const user = useAuthStore((s) => s.user);
    const { mutate: doLogout } = useLogout();

    const role = user?.role ?? 'patient';
    const menuItems = buildMenuItems(role);

    const userMenuItems: MenuProps['items'] = [
        {
            key: 'logout',
            icon: <LogoutOutlined />,
            label: 'Выйти',
            danger: true,
        },
    ];

    const handleUserMenu: MenuProps['onClick'] = ({ key }) => {
        if (key === 'logout') {
            doLogout();
        }
    };

    return (
        <Layout style={{ minHeight: '100vh' }}>
            <Sider collapsible collapsed={collapsed} onCollapse={setCollapsed}>
                <div style={{ height: 56, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                    <Typography.Text strong style={{ color: '#fff', fontSize: collapsed ? 12 : 16 }}>
                        {collapsed ? 'MQ' : 'MediQueue'}
                    </Typography.Text>
                </div>
                <Menu
                    theme="dark"
                    mode="inline"
                    selectedKeys={[location.pathname]}
                    defaultOpenKeys={['admin']}
                    items={menuItems}
                    onClick={({ key }) => navigate(key)}
                />
            </Sider>

            <Layout>
                <Header
                    style={{
                        background: '#fff',
                        padding: '0 24px',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'flex-end',
                        boxShadow: '0 1px 4px rgba(0,0,0,.08)',
                    }}
                >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                        <NotificationBell />
                        <Dropdown menu={{ items: userMenuItems, onClick: handleUserMenu }} placement="bottomRight">
                            <div style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 8 }}>
                                <Avatar icon={<UserOutlined />} />
                                {user && (
                                    <Typography.Text>
                                        {user.firstName} {user.lastName}
                                    </Typography.Text>
                                )}
                            </div>
                        </Dropdown>
                    </div>
                </Header>

                <Content style={{ margin: 24 }}>
                    <Outlet />
                </Content>
            </Layout>
        </Layout>
    );
}
