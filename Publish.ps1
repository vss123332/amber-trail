param([Parameter(Mandatory=$true)][string]$Exe,[Parameter(Mandatory=$true)][version]$Version,[string]$Feed)
$ErrorActionPreference='Stop'
if(!$Feed){$Feed=Join-Path $PSScriptRoot '..\outputs\Updates'}
if($Version.ToString() -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$'){throw 'Use a version like 4.3.1'}
$null=New-Item -ItemType Directory -Force -Path $Feed
$Feed=(Resolve-Path $Feed).Path
$params=New-Object System.Security.Cryptography.CspParameters(24)
$params.KeyContainerName='AmberTrail.Local.Release.v1'
$rsa=[System.Security.Cryptography.RSACryptoServiceProvider]::new(3072,$params)
$rsa.PersistKeyInCsp=$true
$public=$rsa.ToXmlString($false)
$pub=Join-Path $PSScriptRoot 'public.xml'
if(Test-Path $pub){if((Get-Content -Raw $pub).Trim() -ne $public){throw 'Release key mismatch'}}else{[IO.File]::WriteAllText($pub,$public)}
$dest=Join-Path $Feed "AmberTrail-$Version.exe"
$manifest=Join-Path $Feed 'latest.txt'
if(Test-Path $manifest){$old=[version]((Get-Content $manifest -First 1).Split('|')[0]);if($Version -le $old){throw 'Publish a newer version'}}
$hash=(Get-FileHash -LiteralPath $Exe -Algorithm SHA256).Hash
$body="$Version|$hash"
$sig=[Convert]::ToBase64String($rsa.SignData([Text.Encoding]::ASCII.GetBytes($body),'SHA256'))
$rsa.Dispose()
Copy-Item -LiteralPath $Exe -Destination "$dest.part" -Force
if((Get-FileHash -LiteralPath "$dest.part").Hash -ne $hash){throw 'Update copy failed'}
Move-Item -LiteralPath "$dest.part" -Destination $dest -Force
[IO.File]::WriteAllText("$manifest.part","$body|$sig",[Text.Encoding]::ASCII)
Move-Item -LiteralPath "$manifest.part" -Destination $manifest -Force
Write-Output "Published $Version"
