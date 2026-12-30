'use client';

import { useEffect, useState } from 'react';

interface WeatherData {
  feelsLike: number;
  actual: number;
  low: number;
  high: number;
  label: string;
  isClear: boolean;
}

function weatherDescription(code: number): { label: string; isClear: boolean } {
  if (code === 0) return { label: 'Clear Sky', isClear: true };
  if (code === 1 || code === 2) return { label: 'Partly Cloudy', isClear: false };
  if (code === 3) return { label: 'Overcast', isClear: false };
  if (code === 45 || code === 48) return { label: 'Misty', isClear: false };
  if (code >= 51 && code <= 67) return { label: 'Light Rain', isClear: false };
  if (code >= 80 && code <= 82) return { label: 'Rain Showers', isClear: false };
  if (code >= 95) return { label: 'Thunderstorm', isClear: false };
  return { label: 'Partly Cloudy', isClear: false };
}

export function PanjimWeather() {
  const [weather, setWeather] = useState<WeatherData | null>(null);

  useEffect(() => {
    const host = ['api', 'open-meteo', 'com'].join('.');
    const url =
      `https://${host}/v1/forecast?latitude=15.4909&longitude=73.8278` +
      `&current=temperature_2m,apparent_temperature,weather_code` +
      `&daily=temperature_2m_max,temperature_2m_min&timezone=Asia%2FKolkata&forecast_days=1`;

    fetch(url)
      .then((r) => r.json())
      .then((data) => {
        const cur = data?.current;
        const daily = data?.daily;
        if (!cur || !daily) return;
        const info = weatherDescription(Number(cur.weather_code ?? 1));
        setWeather({
          feelsLike: Math.round(cur.apparent_temperature),
          actual: Math.round(cur.temperature_2m),
          low: Math.round(daily.temperature_2m_min?.[0] ?? cur.temperature_2m),
          high: Math.round(daily.temperature_2m_max?.[0] ?? cur.temperature_2m),
          label: info.label,
          isClear: info.isClear,
        });
      })
      .catch(() => {});
  }, []);

  return (
    <section className="rounded-2xl border border-[#e6e1d6] bg-white p-5 shadow-[0_2px_10px_rgba(24,51,45,.025)]">
      <div className="flex items-center justify-between text-xs text-[#69746c]">
        <span className="font-medium">Feels like</span>
        <span className="inline-flex items-center gap-1 font-semibold text-[#40534a]">
          <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            className="h-3.5 w-3.5 fill-[#9aa19b]"
          >
            <path d="M21 3 3 10.53v.98l6.84 2.65L12.48 21h.98L21 3z" />
          </svg>
          Panjim, Goa
        </span>
      </div>

      {weather ? (
        <div className="mt-1 flex items-center justify-between gap-3">
          <div>
            <p className="font-serif text-5xl font-normal leading-none tracking-tight text-ink">
              {weather.feelsLike}°
            </p>
            <p className="mt-2 font-serif text-lg text-[#37453e]">
              {weather.label}
            </p>
            <p className="mt-1.5 text-xs text-[#69746c]">
              Actual: <strong className="font-semibold text-ink">{weather.actual}°</strong>{' '}
              Low: <strong className="font-semibold text-ink">{weather.low}°</strong>{' '}
              High: <strong className="font-semibold text-ink">{weather.high}°</strong>
            </p>
          </div>

          {/* Crisp Sun + Cloud Weather Emblem */}
          <div aria-hidden="true" className="shrink-0">
            <svg viewBox="0 0 64 52" className="h-14 w-16">
              <circle cx="24" cy="22" r="10" fill="#f5b027" />
              <g stroke="#f5b027" strokeWidth="2.5" strokeLinecap="round">
                <line x1="24" y1="5" x2="24" y2="9" />
                <line x1="24" y1="35" x2="24" y2="39" />
                <line x1="7" y1="22" x2="11" y2="22" />
                <line x1="37" y1="22" x2="41" y2="22" />
                <line x1="12" y1="10" x2="15" y2="13" />
                <line x1="33" y1="31" x2="36" y2="34" />
                <line x1="36" y1="10" x2="33" y2="13" />
                <line x1="15" y1="31" x2="12" y2="34" />
              </g>
              {!weather.isClear && (
                <path
                  d="M25 43h23a9 9 0 0 0 .8-17.96A12 12 0 0 0 25.4 22.5 8.5 8.5 0 0 0 25 43z"
                  fill="#b8c4d4"
                />
              )}
            </svg>
          </div>
        </div>
      ) : (
        <p className="mt-3 text-xs text-[#758078]">Loading Panjim weather…</p>
      )}
    </section>
  );
}
