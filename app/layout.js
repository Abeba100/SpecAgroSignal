import './globals.css';
import './feeding.css';
import PwaRegistration from '../components/PwaRegistration';

export const metadata = {
  title: 'СпецАгроСигнал — интеллектуальная система фермы',
  description: 'Интеллектуальная система мониторинга фермы',
  manifest: '/manifest.webmanifest',
  appleWebApp: { capable: true, statusBarStyle: 'default', title: 'СпецАгроСигнал' },
  icons: { apple: '/icons/apple-touch-icon.png' }
};

export default function RootLayout({ children }) {
  return (
    <html lang="ru">
      <body><PwaRegistration/>{children}</body>
    </html>
  );
}
