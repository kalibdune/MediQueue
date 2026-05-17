import { Navigate, Outlet } from 'react-router-dom';
import { useAuthStore, type UserRole } from '@/store/auth';

interface Props {
    role: UserRole;
}

export default function RequireRole({ role }: Props) {
    const user = useAuthStore((s) => s.user);

    if (!user || user.role !== role) {
        return <Navigate to="/dashboard" replace />;
    }

    return <Outlet />;
}
