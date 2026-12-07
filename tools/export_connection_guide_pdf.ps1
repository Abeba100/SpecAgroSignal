$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$docxPath = Join-Path $projectRoot 'Инструкция_подключения_СпецАгроСигнал_v1.1.docx'
$renderDir = Join-Path $projectRoot 'rendered_connection_guide_v11'
$pdfPath = Join-Path $renderDir 'Инструкция_подключения_СпецАгроСигнал_v1.1.pdf'
New-Item -ItemType Directory -Path $renderDir -Force | Out-Null
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$word.Options.PrintDrawingObjects = $true
$word.Options.PrintBackgrounds = $true
try {
    $doc = $word.Documents.Open($docxPath, $false, $true)
    $doc.ActiveWindow.View.ShowPicturePlaceHolders = $false
    $doc.ExportAsFixedFormat($pdfPath, 17)
    $doc.Close($false)
    Write-Output $pdfPath
}
finally {
    if ($doc) { try { [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc) } catch {} }
    $word.Quit()
    [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($word)
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
