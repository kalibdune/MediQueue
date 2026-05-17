import ResourceTable from '@/components/admin/ResourceTable';
import { listSpecialties } from '@/api/users';
import { updateSpecialty, deleteSpecialty } from '@/api/admin';
import type { Specialty } from '@/types/user';

const COLUMNS = [
    { key: 'name' as const, title: 'Название', editable: true },
    { key: 'description' as const, title: 'Описание', editable: true },
];

export default function SpecialtiesPage() {
    return (
        <ResourceTable<Specialty>
            title="Специальности"
            queryKey={['specialties']}
            fetchFn={listSpecialties}
            updateFn={updateSpecialty}
            deleteFn={deleteSpecialty}
            columns={COLUMNS}
        />
    );
}
