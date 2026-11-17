$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path $PSScriptRoot -Parent
$RuntimeDir = Join-Path $ProjectRoot '.runtime'
$PythonDir = Join-Path $RuntimeDir 'python'
New-Item -ItemType Directory -Force -Path $RuntimeDir | Out-Null
if (-not (Test-Path (Join-Path $PythonDir 'python.exe'))) {
    Write-Host 'Downloading portable Python 3.11.9 (about 11 MB)...'
    $ArchivePath = Join-Path $RuntimeDir 'python.zip'
    Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-embed-amd64.zip' -OutFile $ArchivePath
    Expand-Archive -LiteralPath $ArchivePath -DestinationPath $PythonDir -Force
}
Set-Content -LiteralPath (Join-Path $PythonDir 'python311._pth') -Encoding ascii -Value @('python311.zip','.','Lib\site-packages','..\..\backend','..\..','import site')
Write-Host 'Portable Python is ready inside the project.'
