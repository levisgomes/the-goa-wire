import EditionView from '../components/edition-view';
import { editionDates, getEdition, latestDate } from '../lib/editions';
import site from '../config/site';

export const dynamic = 'force-static';
export default function HomePage() {
  const dates = editionDates();
  const current = latestDate();
  const index = dates.indexOf(current);
  return <EditionView edition={getEdition()} dates={dates} previous={dates[index + 1]} next={dates[index - 1]} curator={site.curator} curatorNote={site.curatorNote} tipEmail={site.tipEmail} />;
}
