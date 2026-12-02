@echo off
setlocal
cd /d "%~dp0"
title TypeRush - inicializacao

if not exist ".venv\Scripts\python.exe" (
  echo [ERRO] Ambiente Python .venv nao encontrado.
  echo Consulte a secao Preparacao do README.md.
  goto :fail
)

if not exist ".env.supabase" (
  echo [ERRO] Arquivo .env.supabase nao encontrado.
  goto :fail
)

rem Endereco da API: variavel de ambiente ou linha TYPERUSH_API_URL do .env.supabase.
if not defined TYPERUSH_API_URL (
  for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env.supabase") do (
    if /i "%%A"=="TYPERUSH_API_URL" set "TYPERUSH_API_URL=%%B"
  )
)
if defined TYPERUSH_API_URL goto :remote_api

:local_api
curl.exe -fsS -o NUL http://127.0.0.1:8001/api/v1/health >nul 2>nul
if not errorlevel 1 goto :api_ready

echo Iniciando a API local do TypeRush...
start "TypeRush API" /min ".venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001

set "API_READY="
for /L %%I in (1,1,30) do (
  curl.exe -fsS -o NUL http://127.0.0.1:8001/api/v1/health >nul 2>nul
  if not errorlevel 1 set "API_READY=1"
  if defined API_READY goto :api_ready
  timeout /t 1 /nobreak >nul
)
echo [ERRO] A API nao respondeu em http://127.0.0.1:8001.
echo Veja a janela "TypeRush API" para o erro.
goto :fail

:remote_api
echo Conectando ao servidor online: %TYPERUSH_API_URL%
echo Se o servidor estiver dormindo, a primeira conexao pode levar ate 1 minuto...
set "API_READY="
for /L %%I in (1,1,30) do (
  curl.exe -fsS -m 10 -o NUL "%TYPERUSH_API_URL%/api/v1/health" >nul 2>nul
  if not errorlevel 1 set "API_READY=1"
  if defined API_READY goto :api_ready
  timeout /t 3 /nobreak >nul
)
echo [ERRO] O servidor online nao respondeu em %TYPERUSH_API_URL%.
echo Confira a internet e o painel do Render, ou deixe TYPERUSH_API_URL vazio
echo no .env.supabase para usar o servidor local.
goto :fail

:api_ready
echo API pronta. Abrindo o aplicativo...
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
