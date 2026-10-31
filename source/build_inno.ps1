param([Parameter(Mandatory=$true)][string]$BuildDirectory, [switch]$Check)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Split-Path $PSScriptRoot -Parent))
$build = [IO.Path]::GetFullPath($BuildDirectory)
if ($build -eq $repository -or $build.StartsWith($repository + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Use an existing runtime build outside the source repository.'
}
if (!(Test-Path -LiteralPath (Join-Path $build 'TDChinese.dll'))) { throw 'Build the runtime first.' }
$ancestor = $build
while ($ancestor) {
    if ((Test-Path -LiteralPath $ancestor) -and
        ((Get-Item -LiteralPath $ancestor -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Build directory must not pass through a link.'
    }
    $ancestor = [IO.Path]::GetDirectoryName($ancestor)
}
if (Get-ChildItem -LiteralPath $build -Recurse -Force | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint } | Select-Object -First 1) {
    throw 'Build directory contains a link.'
}
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Visual Studio C++ Build Tools are required.' }
$environment = Join-Path $vs 'VC\Auxiliary\Build\vcvars64.bat'
Push-Location -LiteralPath $build
try {
    & cmd /d /s /c ('"{0}" >nul && rc /nologo /fo launcher.res "{1}"' -f $environment, (Join-Path $PSScriptRoot 'native\launcher.rc'))
    if ($LASTEXITCODE -ne 0) { throw 'Launcher resource compilation failed.' }
    & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT "{1}" launcher.res /Fe:TDChineseLauncher.exe /link /SUBSYSTEM:WINDOWS user32.lib shell32.lib ole32.lib' -f $environment, (Join-Path $PSScriptRoot 'native\launcher.cpp'))
    if ($LASTEXITCODE -ne 0) { throw 'Launcher compilation failed.' }
    & cmd /d /s /c ('"{0}" >nul && rc /nologo /dTDCH_INSTALLER_SUPPORT /fo support-version.res "{1}"' -f $environment, (Join-Path $PSScriptRoot 'native\runtime.rc'))
    if ($LASTEXITCODE -ne 0) { throw 'Support version resource compilation failed.' }
    & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT /LD "{1}" support-version.res /Fe:installer-support.dll /link /OPT:REF' -f $environment, (Join-Path $PSScriptRoot 'inno\support.cpp'))
    if ($LASTEXITCODE -ne 0) { throw 'Installer support compilation failed.' }
    if ($Check) {
        & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT "{1}" /Fe:InstallerSupportChecks.exe' -f $environment, (Join-Path $PSScriptRoot 'tests\installer_support.cpp'))
        if ($LASTEXITCODE -ne 0) { throw 'Installer support check compilation failed.' }
        & .\InstallerSupportChecks.exe
        if ($LASTEXITCODE -ne 0) { throw 'Installer support checks failed.' }
    }
} finally { Pop-Location }
