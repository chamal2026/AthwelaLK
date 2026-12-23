// Where the FastAPI backend lives. To point the app somewhere else without rebuilding,
// add  <script>window.ATHWELA_API = 'https://your-server/api/v1'</script>  to index.html.
declare global {
  interface Window {
    ATHWELA_API?: string;
  }
}

export const API_BASE: string =
  (typeof window !== 'undefined' && window.ATHWELA_API) || 'http://127.0.0.1:8000/api/v1';

/** Turns a backend path such as /api/v1/documents/3/download into a full address. */
export function absoluteUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  if (/^https?:/i.test(path)) return path;
  const origin = API_BASE.replace(/\/api\/v1\/?$/, '');
  return origin + path;
}
