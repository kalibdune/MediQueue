import ResourceTable from '@/components/admin/ResourceTable';
import { listMedicalServices } from '@/api/schedule';
import { updateMedicalService, deleteMedicalService } from '@/api/admin';
import type { MedicalService } from '@/types/admin';

const COLUMNS = [
    { key: 'name' as const, title: 'Название', editable: true },
    {
        key: 'duration_minutes' as const,
        title: 'Длительность (мин)',
        editable: true,
        inputType: 'number' as const,
    },
    {
        key: 'price_cents' as const,
        title: 'Цена',
        editable: true,
        inputType: 'number' as const,
        render: (v: unknown, r: MedicalService) =>
            v ? `${(v as number) / 100} ${r.currency}` : '—',
    },
    { key: 'description' as const, title: 'Описание', editable: true },
];

export default function ServicesPage() {
    return (
        <ResourceTable<MedicalService>
            title="Медицинские услуги"
            queryKey={['medical-services']}
            fetchFn={listMedicalServices}
            updateFn={updateMedicalService}
            deleteFn={deleteMedicalService}
            columns={COLUMNS}
        />
    );
}
