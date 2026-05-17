import { Controller, useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Button, Card, Form, Input, Typography } from 'antd';
import { Link } from 'react-router-dom';
import { LoginFormSchema, type LoginForm } from '@/types/auth';
import { useLogin } from '@/hooks/useAuth';

export default function LoginPage() {
    const { mutate: doLogin, isPending } = useLogin();

    const { control, handleSubmit, formState: { errors } } = useForm<LoginForm>({
        resolver: zodResolver(LoginFormSchema),
        defaultValues: { email: '', password: '' },
    });

    const onSubmit = (data: LoginForm) => doLogin(data);

    return (
        <Card style={{ width: 380 }}>
            <Typography.Title level={4} style={{ textAlign: 'center', marginBottom: 24 }}>
                Вход
            </Typography.Title>

            <Form layout="vertical" onFinish={handleSubmit(onSubmit)} autoComplete="on">
                <Form.Item
                    label="Email"
                    validateStatus={errors.email ? 'error' : ''}
                    help={errors.email?.message}
                >
                    <Controller
                        name="email"
                        control={control}
                        render={({ field }) => (
                            <Input {...field} type="email" placeholder="doctor@clinic.ru" autoComplete="email" />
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
                            <Input.Password {...field} autoComplete="current-password" />
                        )}
                    />
                </Form.Item>

                <Form.Item style={{ marginBottom: 8 }}>
                    <Button type="primary" htmlType="submit" loading={isPending} block>
                        Войти
                    </Button>
                </Form.Item>
            </Form>

            <Typography.Text type="secondary" style={{ display: 'block', textAlign: 'center' }}>
                Нет аккаунта? <Link to="/register">Зарегистрироваться</Link>
            </Typography.Text>
        </Card>
    );
}
