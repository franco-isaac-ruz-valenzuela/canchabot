$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$gmailRemitente = (Read-Host 'Correo Gmail que enviará los avisos').Trim()
if ($gmailRemitente -notmatch '^[A-Za-z0-9._%+-]+@gmail\.com$') { throw 'Ingresa una dirección Gmail válida.' }
$gmailSeguro = Read-Host 'Contraseña de aplicación de Gmail (entrada oculta)' -AsSecureString
$gmailPuntero = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($gmailSeguro)
try {
    $gmailClave = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($gmailPuntero) -replace '\s', ''
    if ($gmailClave -notmatch '^[A-Za-z]{16}$') { throw 'Usa la contraseña de aplicación de 16 letras, no tu contraseña habitual.' }
    $gmailCli = Join-Path $PSScriptRoot '.tools/vercel/node_modules/vercel/dist/index.js'
    $gmailClave | & 'C:/Program Files/nodejs/node.exe' $gmailCli env add GMAIL_APP_PASSWORD production --yes --force --sensitive
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo guardar la contraseña de aplicación.' }
    $gmailRemitente | & 'C:/Program Files/nodejs/node.exe' $gmailCli env add GMAIL_USER production --yes --force --sensitive
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo guardar el remitente.' }
    'gmail' | & 'C:/Program Files/nodejs/node.exe' $gmailCli env add EMAIL_PROVIDER production --yes --force
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo seleccionar Gmail.' }
    Write-Host 'Gmail guardado en Vercel. Falta publicar y comprobar el envío.'
    Read-Host 'Pulsa Enter para cerrar'
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($gmailPuntero)
    $gmailClave = $null
}
