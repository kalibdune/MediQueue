import { Controller, useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Button, Card, Form, Input, Typography } from 'antd';
import { Link } from 'react-router-dom';
import { RegisterFormSchema, type RegisterForm } from '@/types/auth';
import { useRegister } from '@/hooks/useAuth';

export default function RegisterPage() {
    const { mutate: doRegister, isPending } = useRegister();

    const { control, handleSubmit, formState: { errors } } = useForm<RegisterForm>({
        resolver: zodResolver(RegisterFormSchema),
        defaultValues: {
            email: '',
            first_name: '',
            last_name: '',
            password: '',
            confirm_password: '',
        },
    });

    const onSubmit = (data: RegisterForm) => doRegister(data);

    return (
        <Card style={{ width: 420 }}>
            <Typography.Title level={4} style={{ textAlign: 'center', marginBottom: 24 }}>
                Регистрация
            </Typography.Title>

            <Form layout="vertical" onFinish={handleSubmit(onSubmit)} autoComplete="on">
                <Form.Item
                    label="Имя"
                    validateStatus={errors.first_name ? 'error' : ''}
                    help={errors.first_name?.message}
                >
                    <Controller
                        name="first_name"
                        control={control}
                        render={({ field }) => <Input {...field} autoComplete="given-name" />}
                    />
                </Form.Item>

                <Form.Item
                    label="Фамилия"
                    validateStatus={errors.last_name ? 'error' : ''}
                    help={errors.last_name?.message}
                >
                    <Controller
                        name="last_name"
                        control={control}
                        render={({ field }) => <Input {...field} autoComplete="family-name" />}
                    />
                </Form.Item>

                <Form.Item
                    label="Email"
                    validateStatus={errors.email ? 'error' : ''}
                    help={errors.email?.message}
                >
                    <Controller
                        name="email"
                        control={control}
                        render={({ field }) => (
                            <Input {...field} type="email" placeholder="patient@example.com" autoComplete="email" />
                        )}
                    />
                </Form.Item>

                <Form.Item
                    label="Пароль"
                    validateStatus={errors.password ? 'error' : ''}
                    help={errors.password?.message}
                >
                    <Controller
                        name="password"
                        control={control}
                        render={({ field }) => (
                            <Input.Password {...field} autoComplete="new-password" />
                        )}
                    />
                </Form.Item>

                <Form.Item
                    label="Повторите пароль"
                    validateStatus={errors.confirm_password ? 'error' : ''}
                    help={errors.confirm_password?.message}
                >
                    <Controller
                        name="confirm_password"
                        control={control}
                        render={({ field }) => (
                            <Input.Password {...field} autoComplete="new-password" />
                        )}
                    />
                </Form.Item>

                <Form.Item style={{ marginBottom: 8 }}>
                    <Button type="primary" htmlType="submit" loading={isPending} block>
                        Создать аккаунт
                    </Button>
                </Form.Item>
            </Form>

            <Typography.Text type="secondary" style={{ display: 'block', textAlign: 'center' }}>
                Уже есть аккаунт? <Link to="/login">Войти</Link>
            </Typography.Text>
        </Card>
    );
}
