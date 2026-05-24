# NOVA Desktop Shell

Phase 29 adds a Tauri 2 desktop client for NOVA. It is a UI-only shell over the existing local runtime API and does not store provider secrets or execute privileged actions in the frontend.

## Stack

- Tauri 2
- React
- TypeScript
- Vite
- Tailwind CSS

## Prerequisites

- Node.js
- Rust and Cargo
- Tauri desktop system dependencies for your OS

Mobile targets are not required for this desktop MVP.

## Local Development

```powershell
cd apps/desktop_shell
npm install
npm run tauri dev
```

The shell expects the NOVA local API at:

```text
http://127.0.0.1:8000
```

The Settings page can override the API base URL in `localStorage`. To override it for frontend development before opening the app:

```powershell
$env:VITE_NOVA_API_BASE_URL="http://127.0.0.1:8000"
npm run dev
```

## Build

```powershell
cd apps/desktop_shell
npm install
npm run build
npm run tauri build
```

Rust checks can be run from the Tauri crate:

```powershell
cd apps/desktop_shell/src-tauri
cargo check
```

## Security Notes

- The desktop shell is a local UI client only.
- API calls are constrained to `127.0.0.1:8000` by the Tauri content security policy.
- No OpenAI keys or other provider secrets belong in this app.
- Future privileged actions should continue to go through the backend PermissionEngine.

## Runtime Integration

Phase 30 connects the shell to real local endpoints:

- `GET /health`
- `GET /runtime/status`
- `GET /control/overview`
- `GET /control/health/full`
- `GET /control/capabilities`
- `GET /control/audit/recent`
- `GET /voice/session/status`
- `POST /voice/push-to-talk`
- `POST /chat`

When the backend is unavailable, pages render a stable offline state instead of throwing.
