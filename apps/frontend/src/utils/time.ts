import dayjs from 'dayjs';
import 'dayjs/locale/ru';
import utc from 'dayjs/plugin/utc';
import timezone from 'dayjs/plugin/timezone';

dayjs.extend(utc);
dayjs.extend(timezone);
dayjs.locale('ru');

/** Unix-seconds → «ЧЧ:ММ» */
export function tsToTime(ts: number): string {
    return dayjs.unix(ts).utc().format('HH:mm');
}

/** Unix-seconds → «Пн, 19 мая» */
export function tsToDate(ts: number): string {
    return dayjs.unix(ts).utc().locale('ru').format('dd, D MMMM');
}

/** Unix-seconds → «19.05.2026 09:30» */
export function tsToDateTime(ts: number): string {
    return dayjs.unix(ts).utc().format('DD.MM.YYYY HH:mm');
}

/** «YYYY-MM-DD» → unix-seconds начала дня UTC */
export function dateStrToTs(dateStr: string): number {
    return dayjs.utc(dateStr).startOf('day').unix();
}

/** dayjs объект → unix-seconds */
export function dayjsToTs(d: dayjs.Dayjs): number {
    return d.utc().startOf('day').unix();
}

/** Сгруппировать слоты по дате «YYYY-MM-DD» (UTC) */
export function groupSlotsByDate<T extends { starts_at_ts: number }>(
    slots: T[],
): Map<string, T[]> {
    const map = new Map<string, T[]>();
    for (const slot of slots) {
        const key = dayjs.unix(slot.starts_at_ts).utc().format('YYYY-MM-DD');
        const bucket = map.get(key) ?? [];
        bucket.push(slot);
        map.set(key, bucket);
    }
    return map;
}
