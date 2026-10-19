param([Parameter(Mandatory=$true)][string]$OutputDirectory, [switch]$FontPixelProbe, [switch]$Check, [switch]$InterfaceProbe)
$ErrorActionPreference = 'Stop'
$outputPath = [IO.Path]::GetFullPath($OutputDirectory)
$repository = [IO.Path]::GetFullPath((Split-Path $PSScriptRoot -Parent))
if ($outputPath.StartsWith($repository + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase) -or $outputPath -eq $repository) {
    throw 'Build in a temporary directory outside the repository.'
}
# A junction/symlink must not redirect an external output back into source.
$ancestorPath = $outputPath
while ($ancestorPath) {
    if (Test-Path -LiteralPath $ancestorPath) {
        $ancestor = Get-Item -LiteralPath $ancestorPath -Force
        if ($ancestor.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'Build output must use ordinary directories without junctions or symbolic links.'
        }
    }
    $ancestorPath = [IO.Path]::GetDirectoryName($ancestorPath)
}
if (Test-Path -LiteralPath $outputPath) {
    $linkedOutput = Get-ChildItem -LiteralPath $outputPath -Recurse -Force |
        Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint } |
        Select-Object -First 1
    if ($linkedOutput) { throw 'Build output contains a junction or symbolic link.' }
}
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
if (!(Test-Path -LiteralPath $vswhere)) { throw 'Visual Studio Build Tools are required.' }
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'The x64 C++ compiler is missing.' }
$environment = Join-Path $vs 'VC\Auxiliary\Build\vcvars64.bat'
$source = Join-Path $PSScriptRoot 'native\display_hook.cpp'
$controlSource = Join-Path $PSScriptRoot 'native\ui_control.cpp'
$launcherSource = Join-Path $PSScriptRoot 'native\launcher.cpp'
$decoderDirectory = Join-Path $repository 'third_party\zydis'
$decoderSource = Join-Path $decoderDirectory 'Zydis.c'
New-Item -ItemType Directory -Path $outputPath -Force | Out-Null
$menuPython = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'native\menu_control.py'), [Text.Encoding]::UTF8)
$menuLiteral = ConvertTo-Json -InputObject $menuPython -Compress
$bootstrapPython = @"
import sys, types
name = '_touchdesigner_chinese_menu'
if name not in sys.modules:
    module = types.ModuleType(name)
    sys.modules[name] = module
    exec($menuLiteral, module.__dict__)
    module.attach()
"@
$bootstrapLiteral = ConvertTo-Json -InputObject $bootstrapPython -Compress
$menuHeader = '#pragma once' + "`n" + 'namespace tdch { constexpr char menuBootstrap[] = R"TDCH_SCRIPT(exec(' + $bootstrapLiteral + ', {}))TDCH_SCRIPT"; }' + "`n"
if ($menuPython.Contains(')TDCH_SCRIPT"')) { throw 'Menu source conflicts with its C++ literal delimiter.' }
[IO.File]::WriteAllText((Join-Path $outputPath 'menu_control_source.h'), $menuHeader, [Text.UTF8Encoding]::new($false))
Push-Location -LiteralPath $outputPath
try {
    $diagnosticDefine = if ($FontPixelProbe) { '/DTDCH_FONT_PIXEL_PROBE' } else { '' }
    & cmd /d /s /c ('"{0}" >nul && cl /nologo /W3 /wd4201 /TC /O2 /Gy /Gw /MT /DZYDIS_STATIC_BUILD /I "{1}" /c "{2}" /Fo:zydis.obj' -f $environment, $decoderDirectory, $decoderSource)
    if ($LASTEXITCODE -ne 0) { throw "Instruction decoder build failed: $LASTEXITCODE" }
    & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT /DZYDIS_STATIC_BUILD /I "{5}" /I "{4}" /LD {3} "{1}" "{2}" zydis.obj /Fe:TDChinese.dll /link user32.lib gdi32.lib shell32.lib /OPT:REF' -f $environment, $source, $controlSource, $diagnosticDefine, $outputPath, $decoderDirectory)
    if ($LASTEXITCODE -ne 0) { throw "Build failed: $LASTEXITCODE" }
    & cmd /d /s /c ('"{0}" >nul && rc /nologo /fo launcher.res "{1}"' -f $environment, (Join-Path $PSScriptRoot 'native\launcher.rc'))
    if ($LASTEXITCODE -ne 0) { throw "Launcher resource build failed: $LASTEXITCODE" }
    & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT "{1}" launcher.res /Fe:TDChineseLauncher.exe /link /SUBSYSTEM:WINDOWS user32.lib shell32.lib ole32.lib' -f $environment, $launcherSource)
    if ($LASTEXITCODE -ne 0) { throw "Launcher build failed: $LASTEXITCODE" }
    if ($Check) {
        $dictionaryTest = Join-Path $PSScriptRoot 'tests\dictionary_json.cpp'
        & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT "{1}" /Fe:DictionaryChecks.exe' -f $environment, $dictionaryTest)
        if ($LASTEXITCODE -ne 0) { throw "Dictionary checks compilation failed: $LASTEXITCODE" }
        & .\DictionaryChecks.exe (Join-Path $repository 'translations\dictionary_zh.json')
        if ($LASTEXITCODE -ne 0) { throw "Dictionary checks failed: $LASTEXITCODE" }
        $testSource = Join-Path $PSScriptRoot 'tests\translation_matching.cpp'
        & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT "{1}" /Fe:TranslationChecks.exe' -f $environment, $testSource)
        if ($LASTEXITCODE -ne 0) { throw "Core checks compilation failed: $LASTEXITCODE" }
        & .\TranslationChecks.exe
        if ($LASTEXITCODE -ne 0) { throw "Core checks failed: $LASTEXITCODE" }
        $controlTest = Join-Path $PSScriptRoot 'tests\ui_control_boundary.cpp'
        & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT /I "{2}" "{1}" /Fe:ControlChecks.exe /link user32.lib gdi32.lib shell32.lib' -f $environment, $controlTest, $outputPath)
        if ($LASTEXITCODE -ne 0) { throw "Control checks compilation failed: $LASTEXITCODE" }
        & .\ControlChecks.exe
        if ($LASTEXITCODE -ne 0) { throw "Control checks failed: $LASTEXITCODE" }
        $graphTest = Join-Path $PSScriptRoot 'tests\instruction_graph.cpp'
        & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT /DZYDIS_STATIC_BUILD /I "{2}" "{1}" zydis.obj /Fe:InstructionChecks.exe /link /OPT:REF' -f $environment, $graphTest, $decoderDirectory)
        if ($LASTEXITCODE -ne 0) { throw "Instruction checks compilation failed: $LASTEXITCODE" }
        & .\InstructionChecks.exe
        if ($LASTEXITCODE -ne 0) { throw "Instruction checks failed: $LASTEXITCODE" }
        $resolverTest = Join-Path $PSScriptRoot 'tests\resolver_contracts.cpp'
        & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT /DZYDIS_STATIC_BUILD /I "{2}" "{1}" zydis.obj /Fe:ResolverChecks.exe /link user32.lib gdi32.lib shell32.lib /OPT:REF' -f $environment, $resolverTest, $decoderDirectory)
        if ($LASTEXITCODE -ne 0) { throw "Resolver checks compilation failed: $LASTEXITCODE" }
        & .\ResolverChecks.exe
        if ($LASTEXITCODE -ne 0) { throw "Resolver checks failed: $LASTEXITCODE" }
    }
    if ($InterfaceProbe) {
        $probeSource = Join-Path $PSScriptRoot 'tools\probe_native_calls.cpp'
        & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT /DZYDIS_STATIC_BUILD /I "{2}" "{1}" zydis.obj /Fe:ProbeNativeCalls.exe /link /OPT:REF' -f $environment, $probeSource, $decoderDirectory)
        if ($LASTEXITCODE -ne 0) { throw "Interface probe compilation failed: $LASTEXITCODE" }
        $structureProbe = Join-Path $PSScriptRoot 'tools\probe_interface_structure.cpp'
        & cmd /d /s /c ('"{0}" >nul && cl /nologo /W4 /WX /EHsc /std:c++17 /utf-8 /O2 /MT /DZYDIS_STATIC_BUILD /I "{2}" "{1}" zydis.obj /Fe:ProbeInterfaceStructure.exe /link user32.lib gdi32.lib shell32.lib /OPT:REF' -f $environment, $structureProbe, $decoderDirectory)
        if ($LASTEXITCODE -ne 0) { throw "Structural interface probe compilation failed: $LASTEXITCODE" }
    }
} finally { Pop-Location }
# Keep the standalone launcher usable directly from the build directory.
foreach ($resource in @('translations\dictionary_zh.json', 'compatibility\native-ui-v1.sig', 'compatibility\palette-ui-v1.templates')) {
    $destination = Join-Path $outputPath $resource
    New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $repository $resource) -Destination $destination -Force
}
