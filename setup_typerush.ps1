# TypeRush - ambiente local para Windows (PowerShell)
# Requisitos: Docker Desktop instalado e em execução.
# Execute na pasta do projeto:
#   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
#   .\setup_typerush.ps1

$ErrorActionPreference = "Stop"

$ContainerName = "typerush-postgres"
$VolumeName = "typerush_pgdata"
$PostgresImage = "postgres:16"
$Database = "typerush"
$DbUser = "typerush"
$Port = 5432

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SchemaFile = Join-Path $ProjectDir "db/typerush_schema.sql"
$EnvFile = Join-Path $ProjectDir ".env"

function Stop-WithError([string]$Message) {
    Write-Host "`n[ERRO] $Message" -ForegroundColor Red
    exit 1
}

Write-Host "`n=== TypeRush | Configuracao do PostgreSQL ===" -ForegroundColor Cyan

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Stop-WithError "Docker nao foi encontrado. Instale o Docker Desktop."
}

try {
    docker info *> $null
    if ($LASTEXITCODE -ne 0) { throw "Docker indisponivel" }
    docker compose version *> $null
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose indisponivel" }
} catch {
    Stop-WithError "Inicie o Docker Desktop e tente novamente."
}

if (-not (Test-Path $SchemaFile)) {
    Stop-WithError "Arquivo typerush_schema.sql nao encontrado em: $ProjectDir"
}

$PasswordSecure = Read-Host "Defina uma senha local para o PostgreSQL" -AsSecureString
$Bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($PasswordSecure)
try {
    $DbPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Bstr)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Bstr)
}
if ([string]::IsNullOrWhiteSpace($DbPassword)) {
    Stop-WithError "A senha nao pode ficar vazia."
}

# Cria volume persistente se ainda nao existir.
$VolumeExists = docker volume ls --format "{{.Name}}" | Where-Object { $_ -eq $VolumeName }
if (-not $VolumeExists) {
    Write-Host "Criando volume persistente..."
    docker volume create $VolumeName | Out-Null
    if ($LASTEXITCODE -ne 0) { Stop-WithError "Falha ao criar volume Docker." }
}

# Reutiliza o container existente sem apagar dados.
$ContainerExists = docker container inspect $ContainerName 2>$null
if ($LASTEXITCODE -eq 0) {
    $Running = docker inspect -f "{{.State.Running}}" $ContainerName
    if ($Running -ne "true") {
        Write-Host "Iniciando container PostgreSQL existente..."
        docker start $ContainerName | Out-Null
        if ($LASTEXITCODE -ne 0) { Stop-WithError "Nao foi possivel iniciar o container existente." }
    }
} else {
    Write-Host "Baixando imagem $PostgresImage..."
    docker pull $PostgresImage
    if ($LASTEXITCODE -ne 0) { Stop-WithError "Falha ao baixar imagem PostgreSQL." }

    Write-Host "Criando container PostgreSQL..."
    docker run -d `
        --name $ContainerName `
        --restart unless-stopped `
        -e "POSTGRES_DB=$Database" `
        -e "POSTGRES_USER=$DbUser" `
        -e "POSTGRES_PASSWORD=$DbPassword" `
        -p "127.0.0.1:${Port}:5432" `
        -v "${VolumeName}:/var/lib/postgresql/data" `
        --health-cmd "pg_isready -U $DbUser -d $Database" `
        --health-interval 5s `
        --health-timeout 5s `
        --health-retries 20 `
        $PostgresImage | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Stop-WithError "Falha ao criar container. Verifique se a porta $Port ja esta em uso."
    }
}

Write-Host "Aguardando PostgreSQL ficar pronto..."
$Ready = $false
for ($i = 1; $i -le 60; $i++) {
    docker exec $ContainerName pg_isready -U $DbUser -d $Database *> $null
    if ($LASTEXITCODE -eq 0) {
        $Ready = $true
        break
    }
    Start-Sleep -Seconds 2
}
if (-not $Ready) {
    docker logs --tail 80 $ContainerName
    Stop-WithError "PostgreSQL nao ficou pronto no tempo esperado."
}

# Verifica a tabela principal antes de aplicar o schema.
$UsersTable = docker exec $ContainerName psql -U $DbUser -d $Database -tAc "SELECT to_regclass('public.users') IS NOT NULL;"
if ($LASTEXITCODE -ne 0) { Stop-WithError "Nao foi possivel consultar o banco." }

if ($UsersTable.Trim() -eq "t") {
    Write-Host "Schema TypeRush ja existe. Nenhuma tabela sera recriada." -ForegroundColor Yellow
} else {
    Write-Host "Aplicando typerush_schema.sql..."
    Get-Content -Raw $SchemaFile | docker exec -i $ContainerName psql -v ON_ERROR_STOP=1 -U $DbUser -d $Database
    if ($LASTEXITCODE -ne 0) { Stop-WithError "Falha ao aplicar o schema. Confira o erro acima." }
}

# Cria .env para os scripts Python. A senha e codificada para uso seguro na URL.
$EncodedPassword = [Uri]::EscapeDataString($DbPassword)
$DatabaseUrl = "postgresql://${DbUser}:${EncodedPassword}@localhost:${Port}/${Database}"
@"
POSTGRES_USER=$DbUser
POSTGRES_DB=$Database
POSTGRES_PORT=$Port
POSTGRES_PASSWORD=$DbPassword
DATABASE_URL=$DatabaseUrl
"@ | Set-Content -Path $EnvFile -Encoding UTF8

Write-Host "`nBanco TypeRush pronto!" -ForegroundColor Green
Write-Host "Container: $ContainerName"
Write-Host "Banco:     $Database"
Write-Host "Usuario:   $DbUser"
Write-Host "Porta:     $Port"
Write-Host "`nPara carregar DATABASE_URL nesta janela do PowerShell:"
Write-Host 'Get-Content .env | ForEach-Object { if ($_ -match "^DATABASE_URL=(.*)$") { $env:DATABASE_URL = $Matches[1] } }'
Write-Host "`nDepois execute:"
Write-Host "python POO_CriaTypeRush.py"
Write-Host "python POO_CadTypeRush.py"
Write-Host "`nComandos uteis:"
Write-Host "docker logs -f $ContainerName"
Write-Host "docker stop $ContainerName"
Write-Host "docker start $ContainerName"
Write-Host "docker exec -it $ContainerName psql -U $DbUser -d $Database"
Write-Host "`nOs dados permanecem no volume '$VolumeName'. Nao o remova se quiser preservar o banco."
