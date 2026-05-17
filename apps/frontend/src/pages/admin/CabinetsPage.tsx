import { Result } from 'antd';

export default function CabinetsPage() {
    return (
        <Result
            status="info"
            title="Кабинеты"
            subTitle="Список кабинетов доступен только через gRPC. REST-эндпоинт GET /admin/cabinets не реализован в бэкенде. Обновление и удаление по известному ID доступны через PATCH/DELETE /admin/cabinets/{id}."
        />
    );
}
