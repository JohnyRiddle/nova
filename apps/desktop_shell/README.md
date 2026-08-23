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
- NSIS-capable Tauri bundling environment for Windows installer output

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

From the repository root, the Windows production build can also be run with:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/windows/build_desktop.ps1
```

Build outputs are written under:

```text
apps/desktop_shell/src-tauri/target/release/
apps/desktop_shell/src-tauri/target/release/bundle/
```

The direct executable is expected at:

```text
apps/desktop_shell/src-tauri/target/release/NOVA.exe
```

The Windows installer output is expected under:

```text
apps/desktop_shell/src-tauri/target/release/bundle/nsis/
```

Rust checks can be run from the Tauri crate:

```powershell
cd apps/desktop_shell/src-tauri
cargo check
```

Rust and Cargo are required for `npm run tauri dev`, `npm run tauri build`, and `cargo check`.

## Backend Offline

The desktop shell does not start the NOVA backend automatically. If the UI says `Local runtime not detected`, start the local API from the repository root:

```powershell
python -m apps.local_server.main
```

Then use the retry button in the top bar, the Settings connection test, or the tray menu's `Restart connection` action.

## Native App Behavior

Phase 31 adds a Windows-friendly native shell:

- system tray menu: `Open NOVA`, `Hide NOVA`, `Restart connection`, `Quit`
- close-to-tray and minimize-to-tray settings
- best-effort window size and position restore through Tauri window APIs
- configurable API refresh interval: 5, 10, or 30 seconds

The tray and window controls do not execute shell commands or touch the filesystem directly.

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
