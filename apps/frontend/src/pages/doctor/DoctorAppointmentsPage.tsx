import { Result, Button } from 'antd';
import { useNavigate } from 'react-router-dom';

export default function DoctorAppointmentsPage() {
    const navigate = useNavigate();
    return (
        <Result
            status="info"
            title="Записи пациентов"
            subTitle="Список записей к конкретному врачу будет доступен после добавления соответствующего эндпоинта в backend (GET /api/appointments?doctor_id=)."
            extra={
                <Button type="primary" onClick={() => navigate('/schedule')}>
                    Перейти к расписанию
                </Button>
            }
        />
    );
}
