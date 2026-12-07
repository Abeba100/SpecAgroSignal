import DeviceDetail from '../../../components/DeviceDetail';

export default async function DevicePage({ params }) {
  const { id } = await params;
  return <DeviceDetail deviceId={id} />;
}
