import { Card, Avatar, Typography, Tag } from 'antd';
import { UserOutlined } from '@ant-design/icons';
import type { Doctor } from '@/types/user';

interface Props {
    doctor: Doctor;
    selected?: boolean;
    onClick?: () => void;
}

export default function DoctorCard({ doctor, selected, onClick }: Props) {
    return (
        <Card
            hoverable
            onClick={onClick}
            style={{
                cursor: 'pointer',
                border: selected ? '2px solid #1677ff' : undefined,
                transition: 'border 0.15s',
            }}
        >
            <Card.Meta
                avatar={<Avatar size={48} icon={<UserOutlined />} />}
                title={
                    <span>
                        Врач <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                            #{doctor.user_id.slice(0, 8)}
                        </Typography.Text>
                    </span>
                }
                description={
                    <>
                        <Tag color="blue" style={{ marginBottom: 6 }}>{doctor.specialty_name}</Tag>
                        {doctor.bio && (
                            <Typography.Paragraph
                                ellipsis={{ rows: 2 }}
                                style={{ margin: 0, fontSize: 12 }}
                            >
                                {doctor.bio}
                            </Typography.Paragraph>
                        )}
                    </>
                }
            />
        </Card>
    );
}
