'use client';
import { InrConverter } from './inr-converter';

import { useMemo, useState } from 'react';
import type { Article, Edition } from '../lib/editions';

const filters = ['All', 'Top Stories', 'Goa News', 'Environment & Heritage', 'Diaspora', 'Culture & Sports'];
const clean = (value: string) => value.replace(/&nbsp;|&#160;/gi, ' ').replace(/\s+/g, ' ').trim();
function dateLabel(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : new Intl.DateTimeFormat('en', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' }).format(date);
}

export default function EditionView({ edition, previous, next, curator, curatorNote, tipEmail }: { edition: Edition; dates: string[]; previous?: string; next?: string; curator: string; curatorNote: string; tipEmail: string }) {
  const [filter, setFilter] = useState('All');
  const [query, setQuery] = useState('');
  const articles = edition.articles || [];
  const stories = useMemo(() => articles.filter((article, index) => {
    const matchFilter = filter === 'All' || (filter === 'Top Stories' ? index < 5 : filter === 'Environment & Heritage' ? /environment|heritage/i.test(article.category) : filter === 'Culture & Sports' ? /culture|sport/i.test(article.category) : filter === 'Diaspora' ? /diaspora/i.test(article.category) : article.category === filter);
    const text = `${article.title} ${article.source} ${article.category} ${article.summary}`.toLowerCase();
    return matchFilter && text.includes(query.toLowerCase());
  }), [articles, filter, query]);
  const groups = Array.from(new Set(articles.map((a) => a.category)));
  const allFilters = Array.from(new Set(["All", "Top Stories", ...filters.slice(2), ...groups]));
  const anchorFor = (category: string) => `category-${category.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
  const anchorGroups = allFilters;

  return <>
    <header className="relative isolate min-h-[380px] overflow-hidden bg-ink text-white md:min-h-[440px]">
      <div className="absolute inset-0 -z-20 bg-cover bg-center" style={{ backgroundImage: "url('/images/goa-banner.jpg')" }} />
      <div className="absolute inset-0 -z-10 bg-gradient-to-r from-[#102820]/90 via-[#102820]/58 to-[#102820]/25" />
      <div className="mx-auto flex min-h-[380px] max-w-7xl flex-col justify-between px-6 py-7 md:min-h-[440px] md:px-10 md:py-9">
        <div className="flex items-center justify-between"><a href="/" className="text-sm font-semibold uppercase tracking-[.25em]">The Goa Wire</a><span className="rounded-full border border-white/40 px-3 py-1 text-xs tracking-wide">INDEPENDENT · COMMUNITY · DAILY</span></div>
        <div className="max-w-3xl pb-3">
          <p className="mb-4 text-xs font-semibold uppercase tracking-[.28em] text-[#f2c77e]">Goa, in the know</p>
          <h1 className="font-serif text-5xl font-normal leading-[1.03] tracking-tight sm:text-6xl md:text-7xl">The Goa Wire</h1>
          <p className="mt-5 text-lg text-white/90 md:text-xl">Daily News &amp; Diaspora Digest from Goa and the World</p>
          <p className="mt-3 text-sm text-white/75">Curated by {curator}</p>
        </div>
        <div className="flex flex-wrap items-end justify-between gap-4 border-t border-white/25 pt-5">
          <div><div className="text-[11px] uppercase tracking-[.22em] text-white/70">Current edition</div><div className="mt-1 font-serif text-xl">{dateLabel(`${edition.date}T12:00:00Z`)}</div></div>
          <nav aria-label="Edition archive" className="flex items-center gap-2 text-sm">
            {previous ? <a className="rounded-full border border-white/40 px-4 py-2 font-bold transition hover:bg-white/15" href={`/edition/${previous}`}>← Previous day</a> : <span className="rounded-full border border-white/20 px-4 py-2 font-bold text-white/45">← Previous day</span>}
            {next ? <a className="rounded-full border border-white/40 px-4 py-2 font-bold transition hover:bg-white/15" href={`/edition/${next}`}>Next day →</a> : <span className="rounded-full border border-white/20 px-4 py-2 font-bold text-white/45">Next day →</span>}
          </nav>
        </div>
      </div>
    </header>

    <main className="mx-auto grid max-w-7xl gap-8 px-5 py-9 md:px-10 lg:grid-cols-[250px_minmax(0,1fr)] lg:gap-12 lg:py-12">
      <aside className="space-y-7 lg:sticky lg:top-6 lg:self-start">
        <section className="rounded-2xl border border-[#e6e1d6] bg-[#eeece4] p-5"><div className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-[.18em] text-leaf"><span className="h-px w-5 bg-saffron" />A note from the curator</div><p className="font-serif text-[15px] leading-7 text-[#48574f]">{curatorNote}</p></section>
        <InrConverter />
        <section><h2 className="mb-3 text-xs font-bold uppercase tracking-[.18em] text-[#7b837b]">Jump to a section</h2><div className="flex flex-wrap gap-2 lg:flex-col lg:gap-1">{anchorGroups.map((category) => <a key={category} href="#stories-feed" onClick={(e) => { e.preventDefault(); setFilter(filter === category ? 'All' : category); document.getElementById("stories-feed")?.scrollIntoView({ behavior: "smooth" }); }} className={`rounded-full border border-[#dedbd2] px-3 py-2 text-sm transition hover:border-leaf hover:bg-white lg:rounded-lg lg:border-0 lg:px-2 ${filter === category ? "bg-white font-semibold text-leaf" : "text-[#40534a]"}`}>{category}</a>)}</div></section>
        <a href={`mailto:${tipEmail}`} className="inline-flex items-center gap-2 text-sm font-semibold text-leaf underline decoration-[#b5c4ad] underline-offset-4 hover:text-ink">Submit a news tip <span aria-hidden="true">↗</span></a>
      </aside>

      <section id="stories-feed" className="min-w-0 scroll-mt-6" aria-label="Edition stories">
        <div className="mb-5 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"><div><p className="mb-1 text-xs font-semibold uppercase tracking-[.2em] text-saffron">The daily briefing</p><h2 className="font-serif text-3xl text-ink">Stories worth your time</h2></div><p className="text-sm text-[#758078]">{articles.length} stories · {dateLabel(`${edition.date}T12:00:00Z`)}</p></div>
        <label className="relative mb-5 block"><span className="sr-only">Search stories</span><span className="absolute left-4 top-1/2 -translate-y-1/2 text-[#89938b]">⌕</span><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search headlines, topics, sources…" className="w-full rounded-xl border border-[#e1ded5] bg-white py-3.5 pl-11 pr-4 text-sm outline-none transition placeholder:text-[#9a9f98] focus:border-leaf focus:ring-2 focus:ring-leaf/10" /></label>
        <div className="mb-7 flex gap-2 overflow-x-auto pb-1">{allFilters.map((item) => <button key={item} onClick={() => { setFilter(filter === item ? 'All' : item); document.getElementById('stories-feed')?.scrollIntoView({ behavior: 'smooth' }); }} className={`whitespace-nowrap rounded-full px-4 py-2 text-xs font-semibold transition ${filter === item ? 'bg-ink text-white' : 'border border-[#dfddd5] bg-transparent text-[#68756c] hover:bg-white'}`}>{item}</button>)}</div>
        {stories.length ? <div className="space-y-4">{stories.map((article, index) => <StoryCard key={article.id || `${article.title}-${index}`} article={article} query={query} featured={filter === 'Top Stories' || (filter === 'All' && index === 0)} />)}</div> : <div className="rounded-2xl border border-dashed border-[#d5d2c8] px-6 py-14 text-center"><p className="font-serif text-xl text-ink">No stories found</p><p className="mt-2 text-sm text-[#778078]">Try another search or category.</p></div>}
        <p className="mt-8 text-xs leading-5 text-[#8a908a]">Headlines and summaries are provided for news discovery. All reporting belongs to the original publishers; follow the source link to read the full story.</p>
      </section>
    </main>
    <footer className="border-t border-[#e4e0d7] bg-[#efede6]"><div className="mx-auto flex max-w-7xl flex-col gap-2 px-5 py-6 text-xs text-[#747d75] sm:flex-row sm:items-center sm:justify-between md:px-10"><span>© {new Date().getFullYear()} The Goa Wire · An independent community digest</span><span>Curated by {curator}</span></div></footer>
  </>;
}

function HighlightText({ text, query }: { text: string; query: string }) {
  const clean = query.trim();
  if (!clean || !text) return <>{text}</>;
  const escaped = clean.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const parts = text.split(new RegExp(`(${escaped})`, "gi"));
  return (
    <>
      {parts.map((part, idx) =>
        part.toLowerCase() === clean.toLowerCase() ? (
          <mark key={idx} className="rounded bg-yellow-200 px-0.5 text-ink">
            {part}
          </mark>
        ) : (
          part
        )
      )}
    </>
  );
}

function StoryCard({ article, query, featured }: { article: Article; query: string; featured: boolean }) {
  const title = clean(article.title || 'Untitled story');
  const summary = clean(article.summary || 'Visit the publisher for the full report.');
  const category = article.category || 'Goa News';
  return <article className={`group rounded-2xl border border-[#e8e5dd] bg-white p-5 shadow-[0_2px_10px_rgba(24,51,45,.025)] transition hover:-translate-y-0.5 hover:border-[#d4ddcf] hover:shadow-[0_10px_30px_rgba(24,51,45,.07)] sm:p-6 ${featured ? 'md:p-7' : ''}`}>
    <div className="flex items-start gap-4 sm:gap-5">
      <ArticleThumbnail image={article.image} category={category} />
      <div className="min-w-0 flex-1">
        <div className="mb-3 flex flex-wrap items-center gap-2"><span className="rounded-full bg-[#edf2e9] px-3 py-1 text-[10px] font-bold uppercase tracking-[.14em] text-leaf"><HighlightText text={category} query={query} /></span>{featured && <span className="rounded-full bg-[#fbf1df] px-3 py-1 text-[10px] font-bold uppercase tracking-[.14em] text-[#aa6e2d]">Today’s pick</span>}<span className="ml-auto text-xs text-[#929890]">{dateLabel(article.published)}</span></div>
        <p className="mb-2 text-xs font-semibold tracking-wide text-[#738075]"><HighlightText text={article.source} query={query} /></p><h3 className={`font-serif leading-snug text-ink ${featured ? 'text-2xl md:text-[27px]' : 'text-xl'}`}><HighlightText text={title} query={query} /></h3><p className="mt-3 max-w-3xl text-sm leading-6 text-[#69746c]"><HighlightText text={summary} query={query} /></p><a href={article.url} target="_blank" rel="noopener noreferrer" className="mt-5 inline-flex items-center gap-2 text-sm font-bold text-leaf transition group-hover:text-ink">Read full story <span aria-hidden="true">→</span></a>
      </div>
    </div>
  </article>;
}

function ArticleThumbnail({ image, category }: { image?: string; category: string }) {
  const initials = category.split(/\s+/).filter(Boolean).slice(0, 2).map((word) => word[0]).join('').toUpperCase() || 'GW';
  const fallback = <div aria-hidden="true" className="flex h-24 w-24 shrink-0 items-center justify-center rounded-xl border border-[#e4e8df] bg-[#f1f3ec] font-serif text-xl text-[#718371]">{initials}</div>;
  if (!image) return fallback;
  return <div className="relative h-24 w-24 shrink-0 overflow-hidden rounded-xl bg-[#f1f3ec]">
    {fallback}
    <img src={image} alt="" loading="lazy" onError={(event) => { event.currentTarget.style.display = 'none'; }} className="absolute inset-0 h-full w-full object-cover" />
  </div>;
}
