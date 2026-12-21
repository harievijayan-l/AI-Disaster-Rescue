const rawBaseUrl = import.meta.env.VITE_API_BASE_URL;

export const env = {
  apiBaseUrl: typeof rawBaseUrl === "string" ? rawBaseUrl.trim().replace(/\/+$/, "") : "",
};
