# Запуск из корня проекта: .\build.ps1
$ErrorActionPreference = "Stop"
$version = python -c "from rpformatter import __version__; print(__version__)"

pyinstaller --clean --noconfirm --onedir --windowed --name Fabula `
  --icon public/theater.ico `
  --add-data "public;public" `
  --add-data "rpformatter/app/styles;rpformatter/app/styles" main.pyw
if ($LASTEXITCODE) { throw "PyInstaller завершился с ошибкой" }

# личные сеттинги автора не должны попасть к пользователям
Remove-Item dist\Fabula\_internal\public\settings_prompts.json -ErrorAction SilentlyContinue

& "${env:ProgramFiles}\Inno Setup 7\ISCC.exe" "/DAppVersion=$version" fabula.iss
if ($LASTEXITCODE) { throw "Inno Setup завершился с ошибкой" }
Write-Host "Готово: dist\FabulaSetup.exe -> прикрепить к релизу v$version"
