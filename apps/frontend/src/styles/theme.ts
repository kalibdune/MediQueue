import type { ThemeConfig } from 'antd';

const theme: ThemeConfig = {
    token: {
        colorPrimary: '#1677ff',
        colorBgLayout: '#f0f2f5',
        borderRadius: 8,
        fontFamily:
            "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
    },
    components: {
        Layout: {
            headerBg: '#ffffff',
            headerHeight: 56,
            siderBg: '#001529',
        },
    },
};

export default theme;
