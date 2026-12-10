param(
    [ValidateSet('all', 'compile', 'test', 'test-ui', 'run', 'clean')]
    [string]$Action = 'all',
    [string]$JdkHome = $env:JAVA_HOME
)

$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$utf8 = New-Object System.Text.UTF8Encoding($false)
$previousOutputEncoding = $OutputEncoding
$previousConsoleInputEncoding = [Console]::InputEncoding
$previousConsoleOutputEncoding = [Console]::OutputEncoding
Push-Location -LiteralPath $projectRoot

try {
    $OutputEncoding = $utf8
    [Console]::InputEncoding = $utf8
    [Console]::OutputEncoding = $utf8

    function Remove-BuildDirectory([string]$Name) {
        if ($Name -notin @('classes', 'test')) {
            throw 'Only out/classes and out/test can be cleaned.'
        }
        $outputRoot = [System.IO.Path]::GetFullPath((Join-Path $projectRoot 'out'))
        $target = [System.IO.Path]::GetFullPath((Join-Path $outputRoot $Name))
        if (-not $target.StartsWith($outputRoot + [System.IO.Path]::DirectorySeparatorChar,
                [System.StringComparison]::OrdinalIgnoreCase)) {
            throw "Unsafe output path: $target"
        }
        if (Test-Path -LiteralPath $target) {
            if ((Get-Item -LiteralPath $target).Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
                throw "Refusing to clean a linked directory: $target"
            }
            Remove-Item -LiteralPath $target -Recurse -Force
        }
    }

    if ($Action -eq 'clean') {
        Remove-BuildDirectory 'classes'
        Remove-BuildDirectory 'test'
        Write-Host '[INFO] Build output cleaned. Database and exports are kept.'
        return
    }

    if ($JdkHome) {
        $java = Join-Path $JdkHome 'bin\java.exe'
        $javac = Join-Path $JdkHome 'bin\javac.exe'
        if (-not (Test-Path -LiteralPath $java) -or -not (Test-Path -LiteralPath $javac)) {
            throw 'JAVA_HOME (or -JdkHome) must point to a JDK folder containing bin/java.exe and bin/javac.exe.'
        }
    } else {
        $javaCommand = Get-Command java.exe -CommandType Application -ErrorAction SilentlyContinue
        $javacCommand = Get-Command javac.exe -CommandType Application -ErrorAction SilentlyContinue
        if (-not $javaCommand -or -not $javacCommand) {
            throw 'Java tools not found. Install JDK 21 and set JAVA_HOME or add its bin folder to PATH.'
        }
        $java = $javaCommand.Source
        $javac = $javacCommand.Source
    }

    foreach ($tool in @($java, $javac)) {
        $versionText = (& $tool '--version' | Out-String).Trim()
        if ($LASTEXITCODE -ne 0 -or $versionText -notmatch '(?m)^(?:javac\s+|openjdk\s+|java\s+)?(?<major>\d+)[.\s]') {
            throw "Cannot check Java version: $tool"
        }
        if ([int]$Matches['major'] -lt 21) {
            throw "JDK 21 or newer is required. Current tool: $tool ($versionText)"
        }
    }
    Write-Host "[INFO] Compiler: $javac"
    Write-Host "[INFO] Runtime:  $java"

    foreach ($jarName in @('sqlite-jdbc-3.46.1.0.jar', 'slf4j-api-2.0.16.jar', 'slf4j-nop-2.0.16.jar')) {
        if (-not (Test-Path -LiteralPath (Join-Path 'lib' $jarName))) {
            throw "Missing dependency: lib/$jarName. Restore the lib folder from the repository."
        }
    }

    Remove-BuildDirectory 'classes'
    Remove-BuildDirectory 'test'
    New-Item -ItemType Directory -Force -Path 'out\classes' | Out-Null

    function Write-SourceList([string]$SourceDirectory, [string]$ArgumentFile) {
        $sourceFiles = @(Get-ChildItem -LiteralPath $SourceDirectory -Recurse -File -Filter '*.java' |
            Sort-Object FullName)
        if ($sourceFiles.Count -eq 0) {
            throw "No Java source files in $SourceDirectory."
        }
        $lines = @($sourceFiles | ForEach-Object {
            $relativePath = $_.FullName.Substring($projectRoot.Length + 1).Replace('\', '/')
            '"' + $relativePath + '"'
        })
        [System.IO.File]::WriteAllLines((Join-Path $projectRoot $ArgumentFile), [string[]]$lines, $utf8)
    }

    Write-SourceList 'src' 'out\sources.txt'
    Copy-Item -LiteralPath 'src\resources' -Destination 'out\classes\resources' -Recurse -Force
    Write-Host '[INFO] Compiling Java sources...'
    & $javac '-encoding' 'UTF-8' '--release' '21' '-d' 'out/classes' '-cp' 'lib/*' '@out/sources.txt'
    if ($LASTEXITCODE -ne 0) { throw 'Source compilation failed.' }
    Write-Host '[INFO] Compiled -> out/classes'

    $javaEncodingArgs = @('-Dfile.encoding=UTF-8', '-Dstdout.encoding=UTF-8', '-Dstderr.encoding=UTF-8')
    if ($Action -eq 'run') {
        Write-Host '[INFO] Starting MindFlow...'
        & $java @javaEncodingArgs '-cp' 'out/classes;lib/*' 'Main'
        if ($LASTEXITCODE -ne 0) { throw 'MindFlow exited with an error.' }
    } elseif ($Action -in @('all', 'test', 'test-ui')) {
        $junitJar = 'lib/junit-platform-console-standalone-1.10.3.jar'
        if (-not (Test-Path -LiteralPath $junitJar)) { throw "Missing dependency: $junitJar" }
        New-Item -ItemType Directory -Force -Path 'out\test' | Out-Null
        Write-SourceList 'test' 'out\test-sources.txt'
        & $javac '-encoding' 'UTF-8' '--release' '21' '-d' 'out/test' '-cp' 'out/classes;lib/*' '@out/test-sources.txt'
        if ($LASTEXITCODE -ne 0) { throw 'Test compilation failed.' }

        # JUnit does not expand lib/* itself, so list each dependency explicitly.
        $dependencyJars = @(Get-ChildItem -LiteralPath 'lib' -File -Filter '*.jar' |
            Where-Object { $_.Name -notlike 'junit-platform-console-standalone*' } |
            ForEach-Object { $_.FullName })
        $testClassPath = (@('out/test', 'out/classes') + $dependencyJars) -join ';'
        # UI tests (@Tag("ui")) really open always-on-top modal password dialogs and steal
        # focus, so they are excluded from the default run. Use '.\build.ps1 test-ui' to run them.
        $tagArgs = @('--exclude-tag', 'ui')
        if ($Action -eq 'test-ui') {
            Write-Host '[INFO] Running UI tests (password dialogs will appear)...'
            $tagArgs = @('--include-tag', 'ui')
        } else {
            Write-Host '[INFO] Running JUnit tests (UI dialog tests excluded)...'
        }
        & $java @javaEncodingArgs '-Dmindflow.ui.quiet=true' '-jar' $junitJar 'execute' '--class-path' $testClassPath '--scan-class-path' 'out/test' @tagArgs '--details' 'summary'
        if ($LASTEXITCODE -ne 0) { throw 'JUnit tests failed.' }
    }
} finally {
    Pop-Location
    $OutputEncoding = $previousOutputEncoding
    [Console]::InputEncoding = $previousConsoleInputEncoding
    [Console]::OutputEncoding = $previousConsoleOutputEncoding
}
