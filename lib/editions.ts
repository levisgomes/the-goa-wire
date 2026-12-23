import fs from 'node:fs';
import path from 'node:path';

export type Article = { id: string; title: string; source: string; published: string; category: string; summary: string; url: string; image?: string };
export type Edition = { date: string; generated_at?: string; count?: number; articles: Article[] };
const dir = path.join(process.cwd(), 'data', 'editions');
export function editionDates(): string[] {
  return fs.readdirSync(dir).filter((name) => /^\d{4}-\d{2}-\d{2}\.json$/.test(name)).map((name) => name.slice(0, 10)).sort().reverse();
}
export function getEdition(date?: string): Edition {
  const file = date ? path.join(dir, `${date}.json`) : path.join(dir, 'latest.json');
  if (date && !/^\d{4}-\d{2}-\d{2}$/.test(date)) throw new Error('Invalid edition date');
  return JSON.parse(fs.readFileSync(file, 'utf8')) as Edition;
}
export function latestDate(): string { return getEdition().date; }
