@echo off
setlocal
cd /d "%~dp0"
title TypeRush - inicializacao

where docker >nul 2>nul
if errorlevel 1 (
  echo [ERRO] Docker Desktop nao foi encontrado.
  goto :fail
)

docker info >nul 2>nul
if errorlevel 1 (
  echo [ERRO] Docker Desktop nao esta pronto ou o Docker Engine negou acesso.
  echo Abra o Docker Desktop, aguarde Engine running e execute este arquivo de novo.
  goto :fail
)

if not exist ".venv\Scripts\python.exe" (
  echo [ERRO] Ambiente Python .venv nao encontrado.
  echo Consulte a secao Preparacao local do README.md.
  goto :fail
)

where npx >nul 2>nul
if errorlevel 1 (
  echo [ERRO] Node.js / npx nao foi encontrado; necessario para iniciar Supabase local.
  goto :fail
)

echo Verificando Supabase local...
curl.exe -fsS -o NUL http://127.0.0.1:54321/auth/v1/health >nul 2>nul
if errorlevel 1 (
  echo Iniciando Supabase local; isso pode levar alguns minutos na primeira vez...
  npx --yes supabase start >nul 2>nul
  if errorlevel 1 (
    echo [ERRO] Supabase nao iniciou. Consulte Docker Desktop e tente npx supabase start.
    goto :fail
  )
)

set "SUPABASE_READY="
for /L %%I in (1,1,30) do (
  curl.exe -fsS -o NUL http://127.0.0.1:54321/auth/v1/health >nul 2>nul
  if not errorlevel 1 set "SUPABASE_READY=1"
  if defined SUPABASE_READY goto :supabase_ready
  timeout /t 2 /nobreak >nul
)
echo [ERRO] Supabase nao respondeu em http://127.0.0.1:54321.
goto :fail

:supabase_ready
echo Supabase esta pronto.
echo Iniciando banco e API do TypeRush...
docker compose --env-file .env.example --env-file .env.supabase-local --project-name typerush-foundation up -d --build
if errorlevel 1 (
  echo [ERRO] Docker Compose nao conseguiu iniciar banco e API.
  goto :fail
)

set "API_READY="
for /L %%I in (1,1,30) do (
  curl.exe -fsS -o NUL http://127.0.0.1:8001/api/v1/health >nul 2>nul
  if not errorlevel 1 set "API_READY=1"
  if defined API_READY goto :api_ready
  timeout /t 2 /nobreak >nul
)
echo [ERRO] API nao respondeu em http://127.0.0.1:8001.
echo Consulte os logs com: docker compose --project-name typerush-foundation logs --tail 80 api
goto :fail

:api_ready
echo API TypeRush esta pronta.
echo Abrindo aplicativo...
".venv\Scripts\python.exe" -m desktop.app.main
if errorlevel 1 (
  echo [ERRO] O aplicativo encerrou com erro.
  goto :fail
)
endlocal
exit /b 0

:fail
echo.
pause
endlocal
exit /b 1
