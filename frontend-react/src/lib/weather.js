// Live Chennai weather from Open-Meteo (public, no key). Weather is context only.
const URL =
  "https://api.open-meteo.com/v1/forecast?latitude=13.0827&longitude=80.2707" +
  "&current=temperature_2m,weather_code&timezone=Asia%2FKolkata";

const CODES = {
  0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Fog",
  51: "Light drizzle", 53: "Drizzle", 55: "Dense drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain",
  66: "Freezing rain", 67: "Freezing rain", 80: "Rain showers", 81: "Rain showers", 82: "Violent showers",
  95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm",
};

export async function fetchChennaiWeather(signal) {
  const response = await fetch(URL, { signal });
  if (!response.ok) throw new Error("Weather unavailable");
  const data = await response.json();
  const temperature = data?.current?.temperature_2m;
  if (!Number.isFinite(temperature)) throw new Error("Weather unavailable");
  return { temperature: Math.round(temperature), label: CODES[data.current.weather_code] || "Current conditions" };
}

// Basic 3-day outlook for the map card (same free Open-Meteo source, no key).
const FORECAST_URL =
  "https://api.open-meteo.com/v1/forecast?latitude=13.0827&longitude=80.2707&timezone=Asia%2FKolkata&forecast_days=3" +
  "&current=temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation,weather_code" +
  "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,wind_speed_10m_max";

// IMD calls 64.5 mm or more in 24 hours "heavy rainfall".
export const HEAVY_RAIN_MM = 64.5;

const round = (value) => (Number.isFinite(value) ? Math.round(value) : null);

export function parseForecast(data) {
  const current = data?.current;
  if (!current || !Number.isFinite(current.temperature_2m)) throw new Error("Weather unavailable");
  const daily = data.daily || {};
  const days = (daily.time || []).map((date, i) => ({
    date,
    label: CODES[daily.weather_code?.[i]] || "n/a",
    min: round(daily.temperature_2m_min?.[i]),
    max: round(daily.temperature_2m_max?.[i]),
    rain: Number.isFinite(daily.precipitation_sum?.[i]) ? Math.round(daily.precipitation_sum[i] * 10) / 10 : null,
    chance: round(daily.precipitation_probability_max?.[i]),
    wind: round(daily.wind_speed_10m_max?.[i]),
  }));
  return {
    now: {
      temperature: round(current.temperature_2m),
      humidity: round(current.relative_humidity_2m),
      wind: round(current.wind_speed_10m),
      rain: current.precipitation ?? null,
      label: CODES[current.weather_code] || "Current conditions",
    },
    days,
    heavyRain: days.some((d) => d.rain !== null && d.rain >= HEAVY_RAIN_MM),
  };
}

export async function fetchChennaiForecast(signal) {
  const response = await fetch(FORECAST_URL, { signal });
  if (!response.ok) throw new Error("Weather unavailable");
  return parseForecast(await response.json());
}

// The map shows weather only when the user asked for it: the agents' answer carries live Chennai
// weather evidence. The card is Chennai-only, so another place's forecast is not drawn as Chennai.
export function weatherRequested(result) {
  return Boolean(result?.media_evidence?.some((m) => m.media_type === "weather" && m.status === "used" && /chennai/i.test(m.name || "")));
}
