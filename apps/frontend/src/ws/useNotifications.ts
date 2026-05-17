import { useEffect, useRef, useCallback } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { App } from 'antd';
import { useAuthStore } from '@/store/auth';

export interface WsNotification {
    event_type: string;
    aggregate_id: string;
    payload: Record<string, unknown>;
}

const EVENT_LABELS: Record<string, string> = {
    'appointment.booked': 'Запись подтверждена',
    'appointment.cancelled': 'Запись отменена',
    'appointment.confirmed': 'Запись подтверждена врачом',
    'appointment.completed': 'Приём завершён',
};

function buildWsUrl(token: string): string {
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    return `${proto}://${window.location.host}/ws/notifications?token=${token}`;
}

const BACKOFF = [1_000, 2_000, 5_000, 10_000, 30_000];

export function useNotifications(
    onMessage?: (n: WsNotification) => void,
) {
    const { notification } = App.useApp();
    const accessToken = useAuthStore((s) => s.accessToken);
    const queryClient = useQueryClient();
    const wsRef = useRef<WebSocket | null>(null);
    const attemptRef = useRef(0);
    const unmountedRef = useRef(false);

    const connect = useCallback(() => {
        if (!accessToken || unmountedRef.current) return;

        const ws = new WebSocket(buildWsUrl(accessToken));
        wsRef.current = ws;

        ws.onopen = () => {
            attemptRef.current = 0;
        };

        ws.onmessage = (e: MessageEvent<string>) => {
            let msg: WsNotification;
            try {
                msg = JSON.parse(e.data) as WsNotification;
            } catch {
                return;
            }

            // Инвалидировать список записей при любом событии
            queryClient.invalidateQueries({ queryKey: ['appointments'] });

            const label = EVENT_LABELS[msg.event_type] ?? msg.event_type;
            notification.info({ message: label, placement: 'topRight', duration: 5 });

            onMessage?.(msg);
        };

        ws.onclose = (e) => {
            if (unmountedRef.current) return;
            // 4001 = invalid token — не переподключаться
            if (e.code === 4001) return;

            const delay = BACKOFF[Math.min(attemptRef.current, BACKOFF.length - 1)];
            attemptRef.current += 1;
            setTimeout(connect, delay);
        };

        ws.onerror = () => {
            ws.close();
        };
    }, [accessToken, queryClient, notification, onMessage]);

    useEffect(() => {
        unmountedRef.current = false;
        connect();
        return () => {
            unmountedRef.current = true;
            wsRef.current?.close();
        };
    }, [connect]);
}
