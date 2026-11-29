# Build the narrated 5-minute walkthrough from docs/screencast.md.
#
# Requirements: Windows PowerShell 7, Python 3.12 with Pillow, ffmpeg/ffprobe on
# PATH, and the Microsoft Zira SAPI voice (falls back to the first installed voice).
# The result is a slide-based walkthrough, not a live screen recording.

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "../..")
$work = Join-Path $root ".harness/screencast"
$segments = Join-Path $work "segments"
New-Item -ItemType Directory -Force -Path $work, $segments | Out-Null

Push-Location $root
try {
  python (Join-Path $PSScriptRoot "extract_narration.py")
  if ($LASTEXITCODE -ne 0) { throw "narration extraction failed" }

  $narration = Get-Content (Join-Path $work "narration.json") -Raw | ConvertFrom-Json
  if ($narration.Count -ne 8) { throw "expected 8 narration sections" }

  Add-Type -AssemblyName System.Speech
  $speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
  try { $speech.SelectVoice("Microsoft Zira Desktop") } catch { }
  $speech.Rate = -1
  $speech.Volume = 100
  for ($i = 0; $i -lt $narration.Count; $i++) {
    $wav = Join-Path $work ("narration-{0}.wav" -f $i)
    $speech.SetOutputToWaveFile($wav)
    $speech.Speak($narration[$i])
    $speech.SetOutputToNull()
  }
  $speech.Dispose()

  python (Join-Path $PSScriptRoot "make_slides.py")
  if ($LASTEXITCODE -ne 0) { throw "slide rendering failed" }

  $concat = @()
  for ($i = 1; $i -le 8; $i++) {
    $n = "{0:D2}" -f $i
    $slide = Join-Path $work "slides/slide-$n.png"
    $wav = Join-Path $work ("narration-{0}.wav" -f ($i - 1))
    $duration = [double](& ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 $wav)
    $total = $duration + 0.8
    $segment = Join-Path $segments "seg-$n.mp4"
    & ffmpeg -y -loglevel error -loop 1 -i $slide -i $wav -t $total `
      -vf "scale=1280:720,format=yuv420p" -r 24 `
      -af "apad=pad_dur=0.8" -ar 44100 -ac 2 `
      -c:v libx264 -preset veryfast -crf 22 -c:a aac -b:a 128k -shortest $segment
    if ($LASTEXITCODE -ne 0) { throw "ffmpeg failed for $segment" }
    $concat += "file '$((Resolve-Path $segment).Path.Replace('\','/'))'"
    "{0} audio={1:N1}s segment={2:N1}s" -f $n, $duration, $total
  }

  $list = Join-Path $work "segments.txt"
  $concat | Set-Content -Encoding ascii $list
  $out = Join-Path $root "docs/screencast-20261130.mp4"
  ffmpeg -y -loglevel error -f concat -safe 0 -i $list -c copy -movflags +faststart $out
  if ($LASTEXITCODE -ne 0) { throw "concat failed" }
  Get-Item $out | Select-Object FullName, Length
} finally {
  Pop-Location
}