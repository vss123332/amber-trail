param([string]$Base,[string]$Payload,[string]$Feed,[string]$Out)
$ErrorActionPreference='Stop'
$public=(Get-Content -Raw "$PSScriptRoot/public.xml").Trim()
$hash=(Get-FileHash $Payload).Hash
$src=(Get-Content -Raw "$PSScriptRoot/Launcher.cs").Replace('__PUBLIC__',$public).Replace('__FEED__',$Feed.Replace('"','""')).Replace('__BASE__',$Base).Replace('__HASH__',$hash)
$compiled=Join-Path $PSScriptRoot 'generated.cs'
[IO.File]::WriteAllText($compiled,$src,[Text.Encoding]::UTF8)
& "$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /optimize+ /reference:System.Windows.Forms.dll "/resource:$Payload,app" "/out:$Out" $compiled
if($LASTEXITCODE){throw 'Compilation failed'}
