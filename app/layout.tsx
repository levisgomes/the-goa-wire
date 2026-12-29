import { Analytics } from '@vercel/analytics/next';
import type { Metadata } from 'next';
import './globals.css';
import site from '../config/site';

const description = 'Read the latest breaking news, heritage stories, and community updates from Goa curated daily for Goans around the world. Fast, clean, and totally ad-free.';
export const metadata: Metadata = {
  metadataBase: new URL(site.url),
  title: 'The Goa Wire | Daily Goa News, Headlines & Diaspora Briefing',
  description,
  alternates: { canonical: '/' },
  openGraph: { title: 'The Goa Wire | Daily Goa News, Headlines & Diaspora Briefing', description, url: site.url, siteName: site.name, type: 'website', images: [{ url: '/images/goa-banner.jpg', width: 1600, height: 600, alt: 'A view of Goa' }] },
  twitter: { card: 'summary_large_image', title: 'The Goa Wire | Daily Goa News, Headlines & Diaspora Briefing', description, images: ['/images/goa-banner.jpg'] },
};
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}        <Analytics />
      </body></html>;
}
