$ErrorActionPreference = 'Stop'
$configPath = Join-Path $PSScriptRoot '.env'
$secret = Read-Host 'Pega tu clave de Groq (entrada oculta)' -AsSecureString
$secretPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
    $apiKey = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($secretPointer).Trim()
    if (-not $apiKey.StartsWith('gsk_')) { throw 'Ingresa una clave de Groq que comience con gsk_.' }
    $existingLines = @()
    if (Test-Path -LiteralPath $configPath) {
        $existingLines = @(Get-Content -LiteralPath $configPath | Where-Object { $_ -notmatch '^(GROQ_API_KEY|LLM_PROVIDER|GROQ_MODEL)=' })
    }
    @($existingLines + 'LLM_PROVIDER=groq' + 'GROQ_MODEL=openai/gpt-oss-20b' + "GROQ_API_KEY=$apiKey") | Set-Content -LiteralPath $configPath -Encoding UTF8
    Write-Host 'Clave Groq guardada en .env local. Recarga CanchaBot para probar la IA.'
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($secretPointer)
    $apiKey = $null
}
