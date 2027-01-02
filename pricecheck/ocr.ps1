# Dauerläufer: liest "neu x y w h faktor" von stdin, gibt die erkannten Textzeilen als JSON-Zeile aus.
# "alt x y w h faktor" liest einen Ausschnitt des letzten Bilds noch einmal, ohne den Bildschirm neu aufzunehmen.
# "bild faktor [datei]" liest das Bild aus der Zwischenablage, nur wenn der Nutzer es einfügt (oder für Tests eine Datei).
# "hell w h x,y x,y ..." gibt für Ausschnitte des letzten Bilds die Helligkeit jedes Punkts zurück (dunkelster Farbkanal, zwei Hex-Zeichen).
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
Add-Type -AssemblyName System.Drawing, System.Windows.Forms, System.Runtime.WindowsRuntime
Add-Type 'using System.Runtime.InteropServices; public class Dpi { [DllImport("shcore.dll")] public static extern int SetProcessDpiAwareness(int v); }'
[void][Dpi]::SetProcessDpiAwareness(2)
Add-Type -ReferencedAssemblies System.Drawing 'public class Spot { public static string Read(System.Drawing.Bitmap b, int x, int y, int w, int h) {
    var s = new System.Text.StringBuilder();
    for (int j = y; j < y + h; j++) for (int i = x; i < x + w; i++) {
        if (i < 0 || j < 0 || i >= b.Width || j >= b.Height) { s.Append("00"); continue; }
        var c = b.GetPixel(i, j); s.Append(System.Math.Min(c.R, System.Math.Min(c.G, c.B)).ToString("x2"));
    }
    return s.ToString(); } }'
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
        $kind, $x, $y, $w, $h, $f = $line.Split(' ')
        if ($kind -eq 'hell') {
            $at = $line.Split(' ')
            $cells = @($at[3..($at.Count - 1)] | ForEach-Object { $p = $_.Split(','); [Spot]::Read($shot, [int]$p[0], [int]$p[1], [int]$at[1], [int]$at[2]) })
            [Console]::WriteLine((ConvertTo-Json -Compress @{ cells = $cells }))
            continue
        }
        if ($kind -eq 'bild') {
            $null, $f, $file = $line.Split(' ', 3)
            $new = if ($file) { New-Object System.Drawing.Bitmap $file } else { [System.Windows.Forms.Clipboard]::GetImage() }
            if (-not $new) { [Console]::WriteLine('{"error":"Kein Bild in der Zwischenablage."}'); continue }
            if ($shot) { $shot.Dispose() }
            $shot = New-Object System.Drawing.Bitmap $new; $new.Dispose()
            $x = $y = 0; $w = $shot.Width; $h = $shot.Height
        }
        $x, $y, $w, $h = $x, $y, $w, $h | ForEach-Object { [int]$_ }
        $f = [Math]::Min([double]::Parse($f, [Globalization.CultureInfo]::InvariantCulture), [Windows.Media.Ocr.OcrEngine]::MaxImageDimension / [Math]::Max($w, $h))
        if ($kind -eq 'neu') {
            if ($shot) { $shot.Dispose() }
            $shot = New-Object System.Drawing.Bitmap $w, $h
            $g = [System.Drawing.Graphics]::FromImage($shot); $g.CopyFromScreen($x, $y, 0, 0, $shot.Size); $g.Dispose()
            $x = $y = 0
        }
        $big = New-Object System.Drawing.Bitmap ([int]($w * $f)), ([int]($h * $f))
        $g = [System.Drawing.Graphics]::FromImage($big); $g.InterpolationMode = 'HighQualityBicubic'
        $g.DrawImage($shot, (New-Object System.Drawing.Rectangle 0, 0, $big.Width, $big.Height), $x, $y, $w, $h, [System.Drawing.GraphicsUnit]::Pixel); $g.Dispose()
        $ms = New-Object System.IO.MemoryStream; $big.Save($ms, [System.Drawing.Imaging.ImageFormat]::Bmp); $big.Dispose()
        $ras = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($ms)
        $dec = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($ras)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bmp = Wait-Op ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $res = Wait-Op ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
        $bmp.Dispose(); $ms.Dispose()
        [Console]::WriteLine((ConvertTo-Json -Compress -Depth 6 @{ scale = $f; lines = @($res.Lines | ForEach-Object {
            $b = @($_.Words)[0].BoundingRect; @{ t = $_.Text; x = [int]$b.X; y = [int]$b.Y; h = [int]$b.Height; w = @($_.Words | ForEach-Object { $r = $_.BoundingRect; ,@($_.Text, [int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height) }) } }) }))
    } catch { [Console]::WriteLine((ConvertTo-Json -Compress @{ error = "$($_.Exception.Message)" })) }
}
