param([ValidateSet('Backend','Frontend','StopDatabase')][string]$Component = 'Backend',
      [ValidateSet('legacy','temporal')][string]$ReaderMode = 'temporal')
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path $PSScriptRoot -Parent
$AppPython = Join-Path $ProjectRoot '.recovery-local\env\Scripts\python.exe'
Push-Location $ProjectRoot
try {
    if ($Component -eq 'StopDatabase') {
        & $AppPython -B -m recovery stop --role primary
        if ($LASTEXITCODE -ne 0) { throw 'Database stop failed; inspect local logs.' }
        return
    }
    if ($Component -eq 'Frontend') {
        $env:VITE_API_URL = 'http://127.0.0.1:5000'
        Push-Location (Join-Path $ProjectRoot 'crime-intelligence-ui')
        try {
            # Windows PowerShell wraps native stderr advisories as errors when redirected.
            # Let the native exit code decide failure; Vite's plugin notice is harmless.
            $ErrorActionPreference = 'Continue'
            & node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort
            if ($LASTEXITCODE -ne 0) { throw 'Frontend exited unsuccessfully; inspect its log.' }
        }
        finally { Pop-Location }
        return
    }
    $env:CIP_ENV = 'development'
    $env:CIP_READER_MODE = $ReaderMode
    $env:CIP_RECOVERY_CONFIG = Join-Path $ProjectRoot '.recovery-local\primary.local.json'
    $env:CIP_ENABLE_EXTERNAL_AI = 'false'
    # Reuse only the frontend's public Supabase URL/key. Never load backend .env.
    $AuthPath = Join-Path $ProjectRoot '.recovery-local\auth.local.json'
    if (!(Test-Path -LiteralPath $AuthPath)) {
        @'
import json,re
from pathlib import Path
root=Path.cwd()
text=(root/'crime-intelligence-ui/.env').read_text(encoding='utf-8')
def public(name):
    match=re.search(r'^'+name+r'\s*=\s*[\"\'\s]*([^\r\n\"\']+)',text,re.M)
    if not match: raise SystemExit('Public Supabase frontend configuration missing')
    return match[1].strip()
url=public('VITE_SUPABASE_URL')
key=public('VITE_SUPABASE_ANON_KEY')
(root/'.recovery-local/auth.local.json').write_text(json.dumps({'url':url,'public_key':key}),encoding='utf-8')
print('Ignored local public-auth configuration prepared; values not printed.')
'@ | & $AppPython -B -
        if ($LASTEXITCODE -ne 0) { throw 'Public authentication configuration unavailable.' }
    }
    $env:CIP_AUTH_CONFIG = $AuthPath
    # Read-only verify first; start only when the enrolled local instance is unavailable.
    & $AppPython -B -m phase4 verify-compatible --config $env:CIP_RECOVERY_CONFIG --reader $ReaderMode *> $null
    if ($LASTEXITCODE -ne 0) {
        & $AppPython -B -m recovery start --role primary
        if ($LASTEXITCODE -ne 0) { throw 'Database startup failed; inspect local logs.' }
        & $AppPython -B -m phase4 verify-compatible --config $env:CIP_RECOVERY_CONFIG --reader $ReaderMode
        if ($LASTEXITCODE -ne 0) { throw 'Historical verification failed; do not start the application.' }
    }
    $ErrorActionPreference = 'Continue'
    & $AppPython -B crime-intelligence-platform/app.py
    if ($LASTEXITCODE -ne 0) { throw 'Backend exited unsuccessfully; inspect its log.' }
}
finally { Pop-Location }
