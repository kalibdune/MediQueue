import { useState } from 'react';
import {
    Steps,
    Card,
    Row,
    Col,
    Typography,
    Button,
    Spin,
    Alert,
    Modal,
    Flex,
} from 'antd';
import { CheckCircleOutlined } from '@ant-design/icons';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { App } from 'antd';
import { v4 as uuidv4 } from 'uuid';
import { listSpecialties } from '@/api/users';
import { listDoctors } from '@/api/users';
import { listAvailableSlots } from '@/api/schedule';
import { bookAppointment } from '@/api/appointments';
import DoctorCard from '@/components/DoctorCard';
import SlotPicker from '@/components/SlotPicker';
import type { Specialty } from '@/types/user';
import type { Doctor } from '@/types/user';
import type { Slot } from '@/types/schedule';
import { tsToDateTime } from '@/utils/time';

const STEPS = ['Специальность', 'Врач', 'Время'];

export default function BookPage() {
    const { message } = App.useApp();
    const navigate = useNavigate();
    const queryClient = useQueryClient();

    const [step, setStep] = useState(0);
    const [specialty, setSpecialty] = useState<Specialty | null>(null);
    const [doctor, setDoctor] = useState<Doctor | null>(null);
    const [slot, setSlot] = useState<Slot | null>(null);
    const [confirmOpen, setConfirmOpen] = useState(false);

    // ── Data fetching ───────────────────────────────────────────────────────

    const { data: specialties, isLoading: loadingSpec } = useQuery({
        queryKey: ['specialties'],
        queryFn: listSpecialties,
        staleTime: 5 * 60_000,
    });

    const { data: doctorList, isLoading: loadingDocs } = useQuery({
        queryKey: ['doctors', specialty?.id],
        queryFn: () => listDoctors(specialty!.id),
        enabled: !!specialty,
    });

    const { data: slots, isLoading: loadingSlots } = useQuery({
        queryKey: ['slots', doctor?.id],
        queryFn: () => listAvailableSlots(doctor!.id),
        enabled: !!doctor,
    });

    // ── Book mutation ───────────────────────────────────────────────────────

    const { mutate: doBook, isPending: booking } = useMutation({
        mutationFn: () =>
            bookAppointment({
                slot_id: slot!.id,
                doctor_user_id: doctor!.user_id,
                idempotency_key: uuidv4(),
            }),
        onSuccess() {
            queryClient.invalidateQueries({ queryKey: ['appointments'] });
            message.success('Запись создана');
            navigate('/appointments');
        },
        onError() {
            message.error('Не удалось записаться. Слот уже занят или недоступен.');
            setConfirmOpen(false);
        },
    });

    // ── Handlers ────────────────────────────────────────────────────────────

    const handleSelectSpecialty = (s: Specialty) => {
        setSpecialty(s);
        setDoctor(null);
        setSlot(null);
        setStep(1);
    };

    const handleSelectDoctor = (d: Doctor) => {
        setDoctor(d);
        setSlot(null);
        setStep(2);
    };

    const handleSelectSlot = (s: Slot) => setSlot(s);

    const handleBack = () => setStep((p) => Math.max(0, p - 1));

    // ── Render ───────────────────────────────────────────────────────────────

    return (
        <div>
            <Typography.Title level={4} style={{ marginBottom: 24 }}>
                Записаться к врачу
            </Typography.Title>

            <Steps
                current={step}
                items={STEPS.map((t) => ({ title: t }))}
                style={{ marginBottom: 32 }}
            />

            {/* Step 0 — специальность */}
            {step === 0 && (
                <>
                    {loadingSpec ? (
                        <Spin />
                    ) : (
                        <Row gutter={[16, 16]}>
                            {(specialties ?? []).map((s) => (
                                <Col key={s.id} xs={24} sm={12} md={8} lg={6}>
                                    <Card
                                        hoverable
                                        onClick={() => handleSelectSpecialty(s)}
                                        style={{ height: '100%' }}
                                    >
                                        <Typography.Text strong>{s.name}</Typography.Text>
                                        {s.description && (
                                            <Typography.Paragraph
                                                type="secondary"
                                                ellipsis={{ rows: 2 }}
                                                style={{ margin: '8px 0 0', fontSize: 12 }}
                                            >
                                                {s.description}
                                            </Typography.Paragraph>
                                        )}
                                    </Card>
                                </Col>
                            ))}
                        </Row>
                    )}
                </>
            )}

            {/* Step 1 — врач */}
            {step === 1 && (
                <>
                    {specialty && (
                        <Alert
                            message={`Специальность: ${specialty.name}`}
                            type="info"
                            showIcon
                            style={{ marginBottom: 16 }}
                        />
                    )}
                    {loadingDocs ? (
                        <Spin />
                    ) : (
                        <Row gutter={[16, 16]}>
                            {(doctorList?.items ?? []).map((d) => (
                                <Col key={d.id} xs={24} sm={12} md={8}>
                                    <DoctorCard
                                        doctor={d}
                                        selected={doctor?.id === d.id}
                                        onClick={() => handleSelectDoctor(d)}
                                    />
                                </Col>
                            ))}
                            {!loadingDocs && !doctorList?.items.length && (
                                <Col span={24}>
                                    <Typography.Text type="secondary">
                                        Нет доступных врачей по данной специальности.
                                    </Typography.Text>
                                </Col>
                            )}
                        </Row>
                    )}
                    <Button style={{ marginTop: 24 }} onClick={handleBack}>
                        Назад
                    </Button>
                </>
            )}

            {/* Step 2 — слот */}
            {step === 2 && (
                <>
                    {doctor && (
                        <Alert
                            message={`Врач: специальность «${doctor.specialty_name}»`}
                            type="info"
                            showIcon
                            style={{ marginBottom: 16 }}
                        />
                    )}
                    {loadingSlots ? (
                        <Spin />
                    ) : (
                        <SlotPicker
                            slots={slots ?? []}
                            selectedSlotId={slot?.id}
                            onSelect={handleSelectSlot}
                        />
                    )}

                    <Flex gap={12} style={{ marginTop: 24 }}>
                        <Button onClick={handleBack}>Назад</Button>
                        <Button
                            type="primary"
                            disabled={!slot}
                            icon={<CheckCircleOutlined />}
                            onClick={() => setConfirmOpen(true)}
                        >
                            Подтвердить запись
                        </Button>
                    </Flex>
                </>
            )}

            {/* Confirmation modal */}
            <Modal
                open={confirmOpen}
                title="Подтвердить запись"
                onCancel={() => setConfirmOpen(false)}
                onOk={() => doBook()}
                okText="Записаться"
                cancelText="Отмена"
                confirmLoading={booking}
            >
                {slot && doctor && (
                    <div>
                        <p><strong>Специальность:</strong> {doctor.specialty_name}</p>
                        <p><strong>Время:</strong> {tsToDateTime(slot.starts_at_ts)} — {tsToDateTime(slot.ends_at_ts)}</p>
                    </div>
                )}
            </Modal>
        </div>
    );
}
