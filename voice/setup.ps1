$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$chatPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
$voicePython = Join-Path $projectRoot '.voice-venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $chatPython)) { throw 'Run start_local.bat to set up the chatbot first.' }
$engine = Join-Path $projectRoot '.voice-engine'
$revision = 'be1f41915e77c9fecea89ec26abd6722d99c458b'
if (!(Test-Path -LiteralPath $engine)) {
    git clone https://github.com/uziproj/rvc.git $engine
    if ($LASTEXITCODE) { throw 'Could not download the RVC engine.' }
}
git -C $engine checkout $revision
if ($LASTEXITCODE) { throw 'Could not select the verified engine revision.' }
if (!(Test-Path -LiteralPath $voicePython)) {
    & $chatPython -m venv --without-pip .voice-venv
    if ($LASTEXITCODE) { throw 'Could not create the voice environment.' }
}
& $chatPython -m pip --python $voicePython install -r requirements-voice.txt --extra-index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE) { throw 'Could not install voice dependencies.' }
& $voicePython -c "import imageio_ffmpeg,shutil,pathlib; p=pathlib.Path('.voice-bin'); p.mkdir(exist_ok=True); shutil.copy2(imageio_ffmpeg.get_ffmpeg_exe(),p/'ffmpeg.exe')"
if ($LASTEXITCODE) { throw 'Could not prepare the audio decoder.' }
$assets = Join-Path $engine 'assets\models'
New-Item -ItemType Directory -Force -Path $assets | Out-Null
$models = @(
    @{Name='contentvec_base.pt'; Source='hubert_base.pt'; Hash='F54B40FD2802423A5643779C4861AF1E9EE9C1564DC9D32F54F20B5FFBA7DB96'},
    @{Name='rmvpe.pt'; Source='rmvpe.pt'; Hash='6D62215F4306E3CA278246188607209F09AF3DC77ED4232EFDD069798C4EC193'}
)
foreach ($model in $models) {
    $destination = Join-Path $assets $model.Name
    if (!(Test-Path -LiteralPath $destination)) {
        Invoke-WebRequest -Uri ('https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/' + $model.Source) -OutFile $destination
    }
    if ((Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash -ne $model.Hash) {
        throw ('The downloaded inference weights did not match: ' + $model.Name)
    }
}
Write-Host 'Voice runtime ready. Place each character model.pth and model.index under data\voices\ranni or data\voices\melina, then run start_local.bat.'
