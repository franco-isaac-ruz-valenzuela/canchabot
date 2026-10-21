$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$secretCorreo = Read-Host 'Pega tu clave de Resend (entrada oculta)' -AsSecureString
$punteroCorreo = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secretCorreo)
try {
    $claveCorreo = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($punteroCorreo).Trim()
    if ($claveCorreo -notmatch '^re_[A-Za-z0-9_-]+$') { throw 'La clave debe comenzar con re_.' }
    $vercelCorreo = Join-Path $PSScriptRoot '.tools/vercel/node_modules/vercel/dist/index.js'
    $claveCorreo | & 'C:/Program Files/nodejs/node.exe' $vercelCorreo env add RESEND_API_KEY production --yes --force --sensitive
    if ($LASTEXITCODE -ne 0) { throw 'No fue posible guardar la clave en Vercel.' }
    Write-Host 'Clave de correo guardada en Vercel. Puedes cerrar esta ventana.'
    Read-Host 'Pulsa Enter para cerrar'
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($punteroCorreo)
    $claveCorreo = $null
}
