$ErrorActionPreference = 'Stop'
$configPath = Join-Path $PSScriptRoot '.env'
$secret = Read-Host 'Pega tu clave de OpenAI (entrada oculta)' -AsSecureString
$secretPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
    $apiKey = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($secretPointer)
    if ([string]::IsNullOrWhiteSpace($apiKey)) { throw 'La clave no puede estar vacía.' }
    $existingLines = @()
    if (Test-Path -LiteralPath $configPath) {
        $existingLines = @(Get-Content -LiteralPath $configPath | Where-Object { $_ -notmatch '^OPENAI_API_KEY=' })
    }
    @($existingLines + "OPENAI_API_KEY=$apiKey") | Set-Content -LiteralPath $configPath -Encoding UTF8
    Write-Host 'Clave guardada en .env local, excluido de Git. Recarga CanchaBot para usar IA.'
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($secretPointer)
    $apiKey = $null
}
