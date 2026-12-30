# Dauerläufer: liest "x y w h" von stdin, gibt die erkannten Textzeilen als JSON-Zeile aus.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
Add-Type -AssemblyName System.Drawing, System.Runtime.WindowsRuntime
Add-Type 'using System.Runtime.InteropServices; public class Dpi { [DllImport("shcore.dll")] public static extern int SetProcessDpiAwareness(int v); }'
[void][Dpi]::SetProcessDpiAwareness(2)
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Storage.Streams.IRandomAccessStream, Windows.Foundation, ContentType = WindowsRuntime]
$asTask = [WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
function Wait-Op($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(); $t.Result }
$en = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | Where-Object { $_.LanguageTag -like 'en*' } | Select-Object -First 1
$engine = if ($en) { [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($en) } else { [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if (-not $engine) { [Console]::WriteLine('{"error":"Windows-Texterkennung ist nicht installiert."}'); exit 1 }
while ($null -ne ($line = [Console]::In.ReadLine())) {
    try {
        $x, $y, $w, $h = $line.Split(' ') | ForEach-Object { [int]$_ }
        $f = [Math]::Min(1.6, [Windows.Media.Ocr.OcrEngine]::MaxImageDimension / [Math]::Max($w, $h))
        $shot = New-Object System.Drawing.Bitmap $w, $h
        $g = [System.Drawing.Graphics]::FromImage($shot); $g.CopyFromScreen($x, $y, 0, 0, $shot.Size); $g.Dispose()
        $big = New-Object System.Drawing.Bitmap ([int]($w * $f)), ([int]($h * $f))
        $g = [System.Drawing.Graphics]::FromImage($big); $g.InterpolationMode = 'HighQualityBicubic'
        $g.DrawImage($shot, 0, 0, $big.Width, $big.Height); $g.Dispose(); $shot.Dispose()
        $ms = New-Object System.IO.MemoryStream; $big.Save($ms, [System.Drawing.Imaging.ImageFormat]::Bmp); $big.Dispose()
        $ras = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($ms)
        $dec = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($ras)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bmp = Wait-Op ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $res = Wait-Op ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
        $bmp.Dispose(); $ms.Dispose()
        [Console]::WriteLine((ConvertTo-Json -Compress @{ scale = $f; lines = @($res.Lines | ForEach-Object {
            $b = @($_.Words)[0].BoundingRect; @{ t = $_.Text; x = [int]$b.X; y = [int]$b.Y; h = [int]$b.Height } }) }))
    } catch { [Console]::WriteLine((ConvertTo-Json -Compress @{ error = "$($_.Exception.Message)" })) }
}
