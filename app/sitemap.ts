import type { MetadataRoute } from 'next';
import site from '../config/site';
import { editionDates } from '../lib/editions';

export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: site.url, lastModified: new Date(), changeFrequency: 'daily', priority: 1 },
    ...editionDates().map((date) => ({ url: `${site.url}/edition/${date}`, lastModified: new Date(`${date}T12:00:00Z`), changeFrequency: 'yearly' as const, priority: 0.7 })),
  ];
}
