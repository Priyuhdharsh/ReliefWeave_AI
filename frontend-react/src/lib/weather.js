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
