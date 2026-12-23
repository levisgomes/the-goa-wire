import { notFound } from 'next/navigation';
import EditionView from '../../../components/edition-view';
import { editionDates, getEdition } from '../../../lib/editions';
import site from '../../../config/site';

export const dynamicParams = false;
export function generateStaticParams() { return editionDates().map((date) => ({ date })); }
export default async function EditionPage({ params }: { params: Promise<{ date: string }> }) {
  const { date } = await params;
  const dates = editionDates();
  const index = dates.indexOf(date);
  if (index < 0) notFound();
  try { return <EditionView edition={getEdition(date)} dates={dates} previous={dates[index + 1]} next={dates[index - 1]} curator={site.curator} curatorNote={site.curatorNote} tipEmail={site.tipEmail} />; } catch { notFound(); }
}
