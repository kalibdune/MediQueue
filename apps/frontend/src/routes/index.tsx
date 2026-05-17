import { lazy, Suspense } from 'react';
import { createBrowserRouter, Navigate } from 'react-router-dom';
import { Spin } from 'antd';
import RequireAuth from './RequireAuth';
import RequireRole from './RequireRole';
import AuthLayout from '@/components/layouts/AuthLayout';
import AppLayout from '@/components/layouts/AppLayout';

const LoginPage = lazy(() => import('@/pages/auth/LoginPage'));
const RegisterPage = lazy(() => import('@/pages/auth/RegisterPage'));
const NotFoundPage = lazy(() => import('@/pages/NotFoundPage'));

const fallback = (
    <div style={{ display: 'flex', justifyContent: 'center', padding: 64 }}>
        <Spin size="large" />
    </div>
);

const router = createBrowserRouter([
    // ── Public ──────────────────────────────────────────────────────────────
    {
        element: <AuthLayout />,
        children: [
            { path: '/login', element: <Suspense fallback={fallback}><LoginPage /></Suspense> },
            { path: '/register', element: <Suspense fallback={fallback}><RegisterPage /></Suspense> },
        ],
    },

    // ── Protected ───────────────────────────────────────────────────────────
    {
        element: <RequireAuth />,
        children: [
            {
                element: <AppLayout />,
                children: [
                    { index: true, path: '/', element: <Navigate to="/dashboard" replace /> },
                    {
                        path: '/dashboard',
                        lazy: () => import('@/pages/DashboardPage').then((m) => ({ Component: m.default })),
                    },

                    // ── Patient ─────────────────────────────────────────────
                    {
                        path: '/book',
                        lazy: () => import('@/pages/patient/BookPage').then((m) => ({ Component: m.default })),
                    },
                    {
                        path: '/appointments',
                        lazy: () => import('@/pages/patient/AppointmentsPage').then((m) => ({ Component: m.default })),
                    },

                    // ── Doctor ──────────────────────────────────────────────
                    {
                        element: <RequireRole role="doctor" />,
                        children: [
                            {
                                path: '/schedule',
                                lazy: () => import('@/pages/doctor/SchedulePage').then((m) => ({ Component: m.default })),
                            },
                            {
                                path: '/doctor/appointments',
                                lazy: () => import('@/pages/doctor/DoctorAppointmentsPage').then((m) => ({ Component: m.default })),
                            },
                        ],
                    },

                    // ── Admin ───────────────────────────────────────────────
                    {
                        element: <RequireRole role="admin" />,
                        children: [
                            {
                                path: '/admin/users',
                                lazy: () => import('@/pages/admin/UsersPage').then((m) => ({ Component: m.default })),
                            },
                            {
                                path: '/admin/specialties',
                                lazy: () => import('@/pages/admin/SpecialtiesPage').then((m) => ({ Component: m.default })),
                            },
                            {
                                path: '/admin/cabinets',
                                lazy: () => import('@/pages/admin/CabinetsPage').then((m) => ({ Component: m.default })),
                            },
                            {
                                path: '/admin/services',
                                lazy: () => import('@/pages/admin/ServicesPage').then((m) => ({ Component: m.default })),
                            },
                        ],
                    },
                ],
            },
        ],
    },

    // ── 404 ─────────────────────────────────────────────────────────────────
    {
        path: '*',
        element: <Suspense fallback={fallback}><NotFoundPage /></Suspense>,
    },
]);

export default router;
