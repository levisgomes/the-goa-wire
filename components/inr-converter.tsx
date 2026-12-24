'use client';

import { useEffect, useState } from 'react';

const POPULAR_CURRENCIES: Record<string, string> = {
  inr: 'Indian Rupee',
  cad: 'Canadian Dollar',
  usd: 'United States Dollar',
  gbp: 'British Pound',
  eur: 'Euro',
  aed: 'UAE Dirham',
  qar: 'Qatari Riyal',
  kwd: 'Kuwaiti Dinar',
  omr: 'Omani Rial',
  bhd: 'Bahraini Dinar',
  aud: 'Australian Dollar',
  sgd: 'Singapore Dollar',
};

export function InrConverter() {
  const [inrRates, setInrRates] = useState<Record<string, number>>({});
  const [names, setNames] = useState<Record<string, string>>({});
  const [date, setDate] = useState<string>('');
  const [fromCur, setFromCur] = useState<string>('usd');
  const [toCur, setToCur] = useState<string>('inr');
  const [fromAmt, setFromAmt] = useState<string>('1');
  const [toAmt, setToAmt] = useState<string>('');
  const [lastEdited, setLastEdited] = useState<'from' | 'to'>('from');
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    const host = ['cdn', 'jsdelivr', 'net'].join('.');
    const base = `https://${host}/npm/@fawazahmed0/currency-api@latest/v1`;
    Promise.all([
      fetch(`${base}/currencies/inr.min.json`).then((r) => r.json()),
      fetch(`${base}/currencies.min.json`).then((r) => r.json()),
    ])
      .then(([inrData, currencyNames]) => {
        const rates = { ...(inrData?.inr || {}), inr: 1 };
        setInrRates(rates);
        setDate(inrData?.date || '');
        setNames({ ...currencyNames, inr: 'Indian Rupee' });
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  // Cross-rate: 1 fromCur = (inrRates[toCur] / inrRates[fromCur]) toCur
  const rate =
    inrRates[fromCur] && inrRates[toCur]
      ? inrRates[toCur] / inrRates[fromCur]
      : 0;

  const computedTo =
    lastEdited === 'from'
      ? rate
        ? ((parseFloat(fromAmt) || 0) * rate).toFixed(2)
        : ''
      : toAmt;

  const computedFrom =
    lastEdited === 'to'
      ? rate
        ? ((parseFloat(toAmt) || 0) / rate).toFixed(2)
        : ''
      : fromAmt;

  const handleSwap = () => {
    setFromCur(toCur);
    setToCur(fromCur);
    setFromAmt(computedTo || '1');
    setLastEdited('from');
  };

  const labelFor = (code: string) =>
    POPULAR_CURRENCIES[code] || names[code] || code.toUpperCase();

  const otherCodes = Object.keys(inrRates)
    .filter((c) => !POPULAR_CURRENCIES[c] && names[c])
    .sort();

  const renderOptions = () => (
    <>
      <optgroup label="Popular Currencies">
        {Object.entries(POPULAR_CURRENCIES).map(([code, label]) => (
          <option key={code} value={code}>
            {label} ({code.toUpperCase()})
          </option>
        ))}
      </optgroup>
      {otherCodes.length > 0 && (
        <optgroup label="All World Currencies">
          {otherCodes.map((code) => (
            <option key={code} value={code}>
              {names[code]} ({code.toUpperCase()})
            </option>
          ))}
        </optgroup>
      )}
    </>
  );

  return (
    <section className="rounded-2xl border border-[#e6e1d6] bg-white p-5 shadow-[0_2px_10px_rgba(24,51,45,.025)]">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-[.18em] text-leaf">
          <span className="h-px w-5 bg-saffron" />
          Currency Exchange
        </div>
        <button
          type="button"
          onClick={handleSwap}
          title="Swap currencies"
          aria-label="Swap currencies"
          className="flex h-8 w-8 items-center justify-center rounded-full border border-[#dedbd2] text-sm font-semibold text-leaf transition hover:border-leaf hover:bg-[#faf9f5]"
        >
          ⇅
        </button>
      </div>

      {loading ? (
        <p className="text-xs text-[#758078]">Loading daily exchange rates…</p>
      ) : rate > 0 ? (
        <>
          <p className="text-xs text-[#69746c]">
            1 {labelFor(fromCur)} equals
          </p>
          <p className="mt-0.5 font-serif text-2xl font-bold leading-tight text-ink">
            {rate.toLocaleString(undefined, { maximumFractionDigits: 4 })}{' '}
            {labelFor(toCur)}
          </p>
          {date && (
            <p className="mt-1 mb-4 text-[11px] text-[#8a908a]">
              Updated {date} · Mid-market rate
            </p>
          )}

          <div className="space-y-2.5">
            {/* Top Currency Row */}
            <div className="flex items-center overflow-hidden rounded-lg border border-[#dedbd2] bg-[#faf9f5] focus-within:border-leaf">
              <input
                type="number"
                min="0"
                step="any"
                aria-label="From amount"
                value={computedFrom}
                onChange={(e) => {
                  setFromAmt(e.target.value);
                  setLastEdited('from');
                }}
                className="w-24 shrink-0 border-r border-[#dedbd2] bg-transparent px-3 py-2 text-sm font-semibold text-ink outline-none"
              />
              <select
                aria-label="From currency"
                value={fromCur}
                onChange={(e) => {
                  setFromCur(e.target.value);
                  setLastEdited('from');
                }}
                className="min-w-0 flex-1 bg-transparent px-2.5 py-2 text-xs font-medium text-ink outline-none"
              >
                {renderOptions()}
              </select>
            </div>

            {/* Bottom Currency Row */}
            <div className="flex items-center overflow-hidden rounded-lg border border-[#dedbd2] bg-[#faf9f5] focus-within:border-leaf">
              <input
                type="number"
                min="0"
                step="any"
                aria-label="To amount"
                value={computedTo}
                onChange={(e) => {
                  setToAmt(e.target.value);
                  setLastEdited('to');
                }}
                className="w-24 shrink-0 border-r border-[#dedbd2] bg-transparent px-3 py-2 text-sm font-semibold text-ink outline-none"
              />
              <select
                aria-label="To currency"
                value={toCur}
                onChange={(e) => {
                  setToCur(e.target.value);
                  setLastEdited('from');
                }}
                className="min-w-0 flex-1 bg-transparent px-2.5 py-2 text-xs font-medium text-ink outline-none"
              >
                {renderOptions()}
              </select>
            </div>
          </div>
        </>
      ) : (
        <p className="text-xs text-[#758078]">Rates unavailable right now.</p>
      )}
    </section>
  );
}
