// Resolve a static file path returned by the backend to a URL the browser can fetch.
//
// The backend returns paths like "/static/products/abc.webp" (relative to the backend origin).
// In production the frontend and backend share an origin (nginx proxies /static), so a
// relative path is correct. In dev, VITE_API_BASE_URL typically points at an absolute
// backend URL (http://localhost:8000/api/v1), so we strip the /api/vN suffix to get the
// origin and prepend it.

const apiBase = import.meta.env.VITE_API_BASE_URL || '';
const staticOrigin = apiBase.replace(/\/api\/v\d+\/?$/, '');

export const resolveStaticUrl = (path) => {
    if (!path) return null;
    if (/^https?:\/\//i.test(path)) return path;
    if (!staticOrigin) return path; // same-origin in production
    const normalized = path.startsWith('/') ? path : `/${path}`;
    return `${staticOrigin}${normalized}`;
};
