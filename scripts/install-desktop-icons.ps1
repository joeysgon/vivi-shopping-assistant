# install-desktop-icons.ps1 - puts two Vivi icons on your Windows desktop.
#
#   "Vivi"             starts Vivi and opens it in your browser.
#   "Vivi - AWS login" logs you in to AWS (needed for research and chat).
#
# Run it from Windows PowerShell (it is safe to run again):
#   powershell -ExecutionPolicy Bypass -File "\\wsl.localhost\Ubuntu-24.04\home\joeysg\shopping-agent\scripts\install-desktop-icons.ps1"

$ErrorActionPreference = "Stop"
$Distro = "Ubuntu-24.04"
$Project = "/home/joeysg/shopping-agent"

# 1. Draw the icon inside Ubuntu and copy it to a normal Windows folder,
#    so the icon also shows when Ubuntu is not running.
$IconFolder = Join-Path $env:LOCALAPPDATA "Vivi"
New-Item -ItemType Directory -Force -Path $IconFolder | Out-Null
$IconPath = Join-Path $IconFolder "vivi.ico"
& wsl.exe -d $Distro -- python3 "$Project/scripts/make_icon.py" /tmp/vivi.ico | Out-Null
Copy-Item -Force "\\wsl.localhost\$Distro\tmp\vivi.ico" $IconPath

# 2. Create the two shortcuts on the desktop.
$Desktop = [Environment]::GetFolderPath("Desktop")
$Shell = New-Object -ComObject WScript.Shell
$Wsl = Join-Path $env:WINDIR "System32\wsl.exe"

function New-ViviShortcut($Name, $Script, $Description) {
    $link = $Shell.CreateShortcut((Join-Path $Desktop "$Name.lnk"))
    $link.TargetPath = $Wsl
    $link.Arguments = "-d $Distro -- bash $Project/scripts/$Script"
    $link.WorkingDirectory = $env:USERPROFILE
    $link.IconLocation = "$IconPath,0"
    $link.Description = $Description
    $link.Save()
}

New-ViviShortcut "Vivi" "start-vivi.sh" "Start Vivi and open it in the browser"
New-ViviShortcut "Vivi - AWS login" "aws-login.sh" "Log in to AWS so Vivi can research and chat"

Write-Output "Icons created on: $Desktop"
Write-Output "Icon file: $IconPath"
