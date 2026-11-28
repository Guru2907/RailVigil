# RailVigil frontend

React 19 + Vite + Tailwind CSS 4 app for RailVigil. See the root [README](../README.md) for the whole project.

## Pages
- **Public:** landing page (live figures and one featured site), log-in, sign-up.
- **After log-in:** dashboard, GIS map, photo analysis, sites register and case files, reports register and printable report sheets, video analysis, incidents register and details, profile.

## Run
```bash
npm ci
copy .env.example .env.local      # VITE_API_BASE_URL, e.g. http://localhost:8000/api
npm run dev                       # http://localhost:5173
```

## Check and build
```bash
npm run lint
npm run build                     # output in dist/
```

`VITE_API_BASE_URL` is read at build time. Requests send the session cookie (`withCredentials`), so the built app and the API must be served from the same site; see Deployment in the root README.
