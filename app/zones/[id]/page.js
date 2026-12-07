import ZoneDetail from '../../../components/ZoneDetail';

export default async function ZonePage({ params }) {
  const { id } = await params;
  return <ZoneDetail zoneId={id} />;
}
