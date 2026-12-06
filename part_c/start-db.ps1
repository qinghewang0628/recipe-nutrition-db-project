# From repository root. Requires PostgreSQL 17 Windows binaries.
param([Parameter(Mandatory)][string]$PgBin, [Parameter(Mandatory)][string]$StateDir,
      [int]$Port=55433)
$ErrorActionPreference='Stop'
$repo = Split-Path $PSScriptRoot -Parent
$state = [IO.Path]::GetFullPath($StateDir)
$pgData = Join-Path $state 'data'
$envFile = Join-Path $state 'api.env'
if (Test-Path $state) { throw "Use a NEW state directory. For an existing cluster follow README restart instructions." }
if ($Port -lt 1024 -or $Port -gt 65535) { throw 'Choose an unprivileged TCP port.' }
$version = & (Join-Path $PgBin 'postgres.exe') --version
if ($version -notmatch ' 17\.') { throw "PostgreSQL 17 required: $version" }
$probe = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,$Port)
try { $probe.Start() } finally { $probe.Stop() }
New-Item -ItemType Directory $state | Out-Null
function Run-Pg([string]$Program, [string[]]$PgArgs) {
    & (Join-Path $PgBin "$Program.exe") @PgArgs
    if ($LASTEXITCODE -ne 0) { throw "$Program failed (exit $LASTEXITCODE)" }
}
$secret = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$reader = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$pw = Join-Path $state 'init.pw'
Set-Content -LiteralPath $pw -Value $secret -Encoding ascii
$previousPassword = $env:PGPASSWORD
try {
    Run-Pg initdb @('-D',$pgData,'-U','postgres','-A','scram-sha-256','--pwfile',$pw,'-E','UTF8','--locale=C')
    Run-Pg pg_ctl @('-D',$pgData,'-l',(Join-Path $state 'postgres.log'),'-o',"-p $Port -h 127.0.0.1",'-w','start')
    $env:PGPASSWORD=$secret
    $serverArgs=@('-h','127.0.0.1','-p',"$Port",'-U','postgres')
    Run-Pg createdb ($serverArgs + @('recipe_person_c'))
    $clientArgs=$serverArgs + @('-d','recipe_person_c','-X','-v','ON_ERROR_STOP=1')
    Run-Pg psql ($clientArgs + @('-f',(Join-Path $repo 'sql_part_b/schema.sql')))
    Push-Location (Join-Path $repo 'part_a')
    try { Run-Pg psql ($clientArgs + @('-f','sql/load_clean.sql')) } finally { Pop-Location }
    Run-Pg psql ($clientArgs + @('-f',(Join-Path $repo 'sql_part_b/index.sql')))
    "CREATE ROLE recipe_reader LOGIN PASSWORD '$reader'; GRANT CONNECT ON DATABASE recipe_person_c TO recipe_reader; GRANT USAGE ON SCHEMA public TO recipe_reader; GRANT SELECT ON ALL TABLES IN SCHEMA public TO recipe_reader;" | & (Join-Path $PgBin 'psql.exe') @clientArgs
    if ($LASTEXITCODE -ne 0) { throw 'Reader role setup failed' }
    Set-Content -LiteralPath $envFile -Value "DATABASE_URL=postgresql://recipe_reader:$reader@127.0.0.1:$Port/recipe_person_c" -Encoding ascii
    Run-Pg psql ($clientArgs + @('-c','SELECT current_database(), version(), (SELECT count(*) FROM recipes) AS recipes, (SELECT count(*) FROM ingredients) AS ingredients, (SELECT count(*) FROM nutrition) AS nutrition;'))
    Write-Output "Local API environment file: $envFile"
} finally {
    $env:PGPASSWORD=$previousPassword
    if (Test-Path -LiteralPath $pw) { Remove-Item -LiteralPath $pw }
}

