param([Parameter(Mandatory=$true)][version]$Version,[string]$Feed)
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try{
 $source=Get-Content AmberTrail.py -Raw -Encoding utf8
 if (!$source.Contains("ready-$Version") -or !$source.Contains("Amber Trail $Version ")){throw 'Update the title, sidebar and ready marker to the same release version first.'}
 $spec=if(Test-Path 'track.spec'){'track.spec'}else{'pine.spec'}
 if(Test-Path 'buildtools'){$env:PYTHONPATH=(Resolve-Path buildtools).Path}
 py -m PyInstaller --noconfirm --distpath release --workpath temp $spec
 if($LASTEXITCODE -ne 0){throw 'Build failed'}
 & ./Publish.ps1 -Exe release/AmberTrail.exe -Version $Version -Feed $Feed
}finally{Pop-Location}
