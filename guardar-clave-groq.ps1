$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$form = New-Object Windows.Forms.Form
$form.Text = 'CanchaBot - Guardar clave Groq'
$form.ClientSize = New-Object Drawing.Size(480, 205)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$label = New-Object Windows.Forms.Label
$label.Text = 'Pega tu nueva clave de Groq. Se guardara solo en este proyecto.'
$label.SetBounds(20, 20, 440, 40)
$inputKey = New-Object Windows.Forms.TextBox
$inputKey.UseSystemPasswordChar = $true
$inputKey.SetBounds(20, 65, 440, 28)
$save = New-Object Windows.Forms.Button
$save.Text = 'Guardar clave'
$save.SetBounds(300, 112, 160, 34)
$status = New-Object Windows.Forms.Label
$status.SetBounds(20, 155, 440, 40)
$save.Add_Click({
    $key = $inputKey.Text.Trim()
    if ($key -notmatch '^gsk_[A-Za-z0-9_-]+$') {
        $status.Text = 'Revisa la clave: debe comenzar con gsk_ y no tener espacios.'
        return
    }
    try {
        $configPath = Join-Path $PSScriptRoot '.env.local'
        $lines = @()
        if (Test-Path -LiteralPath $configPath) {
            $lines = @(Get-Content -LiteralPath $configPath | Where-Object { $_ -notmatch '^\s*(GROQ_API_KEY|LLM_PROVIDER)\s*=' })
        }
        $lines += 'LLM_PROVIDER=groq'
        $lines += "GROQ_API_KEY=$key"
        [IO.File]::WriteAllLines($configPath, [string[]]$lines, (New-Object Text.UTF8Encoding($false)))
        $inputKey.Clear()
        [Windows.Forms.MessageBox]::Show('Clave guardada localmente. Vuelve al chat y escribe listo para actualizar la web.', 'CanchaBot') | Out-Null
        $form.Close()
    } catch {
        $status.Text = 'No se pudo guardar el archivo. Cierra e intenta nuevamente.'
    } finally {
        $key = $null
    }
})
$form.Controls.AddRange(@($label, $inputKey, $save, $status))
$form.AcceptButton = $save
$form.Add_Shown({$inputKey.Focus()})
[void]$form.ShowDialog()
$inputKey.Clear()
$form.Dispose()
