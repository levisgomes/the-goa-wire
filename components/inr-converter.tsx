'use client';

import { useEffect, useState } from 'react';

const POPULAR_CURRENCIES: Record<string, string> = {
  cad: 'CAD — Canadian Dollar',
  usd: 'USD — US Dollar',
  gbp: 'GBP — British Pound',
  eur: 'EUR — Euro',
  aed: 'AED — UAE Dirham',
  qar: 'QAR — Qatari Riyal',
  kwd: 'KWD — Kuwaiti Dinar',
  omr: 'OMR — Omani Rial',
  bhd: 'BHD — Bahraini Dinar',
  aud: 'AUD — Australian Dollar',
  sgd: 'SGD — Singapore Dollar',
};

export function InrConverter() {
  const [rates, setRates] = useState<Record<string, number>>({});
  const [names, setNames] = useState<Record<string, string>>({});
  const [date, setDate] = useState<string>('');
  const [amount, setAmount] = useState<string>('1000');
  const [currency, setCurrency] = useState<string>('cad');
  const [inrToForeign, setInrToForeign] = useState<boolean>(true);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    const host = ['cdn', 'jsdelivr', 'net'].join('.');
    const base = `https://${host}/npm/@fawazahmed0/currency-api@latest/v1`;
    Promise.all([
      fetch(`${base}/currencies/inr.min.json`).then((r) => r.json()),
      fetch(`${base}/currencies.min.json`).then((r) => r.json()),
    ])
      .then(([inrData, currencyNames]) => {
        setRates(inrData?.inr || {});
        setDate(inrData?.date || '');
        setNames(currencyNames || {});
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const numericAmount = parseFloat(amount) || 0;
  const rate = rates[currency] || 0;
  const converted = rate
    ? inrToForeign
      ? numericAmount * rate
      : numericAmount / rate
    : 0;

  const allCodes = Object.keys(rates)
    .filter((c) => c !== 'inr' && !POPULAR_CURRENCIES[c] && names[c])
    .sort();

  return (
    <section className="rounded-2xl border border-[#e6e1d6] bg-white p-5 shadow-[0_2px_10px_rgba(24,51,45,.025)]">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-[.18em] text-leaf">
          <span className="h-px w-5 bg-saffron" />
          INR Currency Exchange
        </div>
        <button
          type="button"
          onClick={() => setInrToForeign((prev) => !prev)}
          title="Swap conversion direction"
          className="rounded-md border border-[#dedbd2] px-2 py-0.5 text-[11px] font-semibold text-[#40534a] transition hover:border-leaf hover:text-ink"
        >
          ⇄ Swap
        </button>
      </div>

      <div className="space-y-2.5">
        <div>
          <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-[#758078]">
            Amount ({inrToForeign ? 'INR ₹' : currency.toUpperCase()})
          </label>
          <input
            type="number"
            min="0"
            step="any"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            className="w-full rounded-lg border border-[#dedbd2] bg-[#faf9f5] px-3 py-2 text-sm font-semibold text-ink outline-none focus:border-leaf"
          />
        </div>

        <div>
          <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-[#758078]">
            {inrToForeign ? 'Convert INR To' : 'Convert To INR'}
          </label>
          <select
            value={currency}
            onChange={(e) => setCurrency(e.target.value)}
            className="w-full rounded-lg border border-[#dedbd2] bg-[#faf9f5] px-2.5 py-2 text-sm text-ink outline-none focus:border-leaf"
          >
            <optgroup label="Popular Diaspora Currencies">
              {Object.entries(POPULAR_CURRENCIES).map(([code, label]) => (
                <option key={code} value={code}>
                  {label}
                </option>
              ))}
            </optgroup>
            {allCodes.length > 0 && (
              <optgroup label="All World Currencies">
                {allCodes.map((code) => (
                  <option key={code} value={code}>
                    {code.toUpperCase()} — {names[code]}
                  </option>
                ))}
              </optgroup>
            )}
          </select>
        </div>

        <div className="rounded-xl bg-[#f4f2eb] px-3.5 py-3">
          {loading ? (
            <p className="text-xs text-[#758078]">Loading daily exchange rates…</p>
          ) : rate > 0 ? (
            <>
              <p className="font-serif text-xl font-bold text-ink">
                {inrToForeign
                  ? `${converted.toLocaleString(undefined, { maximumFractionDigits: 2 })} ${currency.toUpperCase()}`
                  : `₹ ${converted.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`}
              </p>
              <p className="mt-1 text-[11px] text-[#758078]">
                1 {currency.toUpperCase()} = ₹{(1 / rate).toFixed(2)} INR
                {date ? ` · ${date}` : ''}
              </p>
            </>
          ) : (
            <p className="text-xs text-[#758078]">Rate unavailable right now.</p>
          )}
        </div>
      </div>
    </section>
  );
}
