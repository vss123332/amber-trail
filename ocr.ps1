# Reads text from pictures with the OCR that is part of Windows. Prints one line per text line: file, left, top, right, bottom, text.
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime];$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime];$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime]
$as=([WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function Wait-Op($op,$type){$t=$as.MakeGenericMethod($type).Invoke($null,@($op));$t.Wait();$t.Result}
$e=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if(!$e){exit 3}
foreach($p in $args){
 $f=Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($p)) ([Windows.Storage.StorageFile])
 $s=Wait-Op ($f.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
 $d=Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
 $b=Wait-Op ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
 $r=Wait-Op ($e.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult])
 foreach($l in $r.Lines){$x=$l.Words|%{$_.BoundingRect};$a=($x|%{$_.Left}|measure -Min).Minimum;$t=($x|%{$_.Top}|measure -Min).Minimum;$c=($x|%{$_.Right}|measure -Max).Maximum;$q=($x|%{$_.Bottom}|measure -Max).Maximum
  "$([IO.Path]::GetFileName($p))`t$([int]$a)`t$([int]$t)`t$([int]$c)`t$([int]$q)`t$($l.Text)"}
 $s.Dispose()}
