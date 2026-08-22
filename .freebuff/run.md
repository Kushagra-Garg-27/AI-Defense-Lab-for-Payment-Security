# Preview Server Run Doc — AEGIS LOOP Frontend

## Reproduce Uncommitted Artifacts

No COPY steps needed — this thread's workspace IS the main checkout (`C:\Users\kusha\OneDrive\Desktop\mastercard`). `frontend/node_modules` is already populated.

## How to Run the Vite Dev Server

The frontend is a React 19 + Vite 8 + TypeScript app. Default port 5173 may be occupied.

### Start (detached, PowerShell)

Use `node.exe` directly (not `npm.cmd`) so `Start-Process` doesn't hang on stdout/stderr redirect:

```powershell
Start-Process -FilePath 'cmd.exe' `
  -ArgumentList "/c start `"`" /B `"C:\Program Files\nodejs\node.exe`" `"frontend\node_modules\vite\bin\vite.js`" --port 5180 --host > `".freebuff\preview-ef95e974-5772-4de4-af46-81633fce8e4a.log`" 2> `".freebuff\preview-ef95e974-5772-4de4-af46-81633fce8e4a.log.err`"" `
  -WorkingDirectory 'C:\Users\kusha\OneDrive\Desktop\mastercard' `
  -WindowStyle Hidden -PassThru | ForEach-Object { $_.Id }
```

- stdout → `.freebuff\preview-ef95e974-5772-4de4-af46-81633fce8e4a.log`
- stderr → `.freebuff\preview-ef95e974-5772-4de4-af46-81633fce8e4a.log.err` (separate file required)
- Port: **5180** (5173 was occupied)

### Verify

```powershell
# Check process survived
Get-Process -Id <PID>

# Check port responds
Test-NetConnection -ComputerName localhost -Port 5180 -WarningAction SilentlyContinue
```

### URL

http://localhost:5180/

### Notes

- The frontend polls a FastAPI backend at `localhost:8000`. "Failed to fetch" errors are expected unless the backend is also running (`uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`).
- Default port 5173 was occupied; port 5180 was used instead.
