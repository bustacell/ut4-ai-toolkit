# Record only the chosen UT4 game or editor window without desktop or system audio.
param(
    [Parameter(Mandatory)][int]$GamePid,
    [ValidateRange(1,600)][int]$Seconds=60,
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Take='duel'
)
$ErrorActionPreference='Stop'
$process=Get-Process -Id $GamePid
if ($process.ProcessName -notin @('UE4Editor','UE4-Win64-Shipping') -or !$process.MainWindowHandle) {
    throw 'Select a running UT4 window by PID.'
}
$directory=Join-Path $PSScriptRoot '..\..\output\recordings'
New-Item -ItemType Directory -Force $directory | Out-Null
$out=Join-Path $directory "$Take.mp4"
$handle=$process.MainWindowHandle.ToInt64()
$filter="gfxcapture=hwnd=$($handle):capture_cursor=0:capture_border=0:max_framerate=30,hwdownload,format=bgra,scale=1280:720:flags=lanczos,format=yuv420p"
ffmpeg -hide_banner -loglevel warning -n -filter_complex $filter -t $Seconds -r 30 -an -c:v libx264 -preset veryfast -crf 16 -movflags +faststart $out
if ($LASTEXITCODE) {throw 'Window capture failed'}
Write-Output $out
