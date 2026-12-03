@echo off
rem TypeRush - abre o jogo com dois cliques.
rem Na primeira vez prepara tudo sozinho: encontra (ou instala) o Python,
rem cria o ambiente .venv e instala as dependencias. Depois so abre o app.
setlocal EnableExtensions
cd /d "%~dp0"
title TypeRush
set "VENV_PY=.venv\Scripts\python.exe"
set "REQS=requirements_typerush.txt"
set "STAMP=.venv\typerush-deps.sha256"

rem --- 1. Ambiente Python -----------------------------------------------------
if exist "%VENV_PY%" goto :deps

echo Primeira execucao: preparando o TypeRush. Isso leva alguns minutos.
echo.
call :find_python
if not defined PY call :install_python
if not defined PY goto :fail

echo Criando o ambiente .venv com %PY% ...
%PY% -m venv .venv
if errorlevel 1 (
  echo [ERRO] Nao foi possivel criar o ambiente .venv.
  goto :fail
)

rem --- 2. Dependencias (de novo so quando o requirements mudar) ---------------
:deps
set "HASH="
for /f "delims=" %%H in ('certutil -hashfile "%REQS%" SHA256 ^| findstr /v ":"') do set "HASH=%%H"
set "OLD="
if exist "%STAMP%" set /p OLD=<"%STAMP%"
if defined HASH if "%HASH%"=="%OLD%" goto :config

echo Instalando as dependencias do TypeRush...
"%VENV_PY%" -m pip install --disable-pip-version-check -q --upgrade pip
"%VENV_PY%" -m pip install --disable-pip-version-check -r "%REQS%"
if errorlevel 1 (
  echo [ERRO] A instalacao das dependencias falhou. Confira a internet e tente de novo.
  goto :fail
)
if defined HASH (echo %HASH%)>"%STAMP%"
echo Pronto! Nas proximas vezes o jogo abre direto.
echo.

rem --- 3. Configuracao --------------------------------------------------------
:config
if not exist ".env.supabase" (
  echo [ERRO] Arquivo .env.supabase nao encontrado. Baixe o projeto de novo.
  goto :fail
)
rem Endereco da API: variavel de ambiente ou linha TYPERUSH_API_URL do .env.supabase.
if not defined TYPERUSH_API_URL (
  for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env.supabase") do (
    if /i "%%A"=="TYPERUSH_API_URL" set "TYPERUSH_API_URL=%%B"
  )
)
rem Servidor online: o proprio app acorda o servidor enquanto voce faz login.
if defined TYPERUSH_API_URL goto :open_app

rem --- 4. Sem servidor online: sobe a API local ------------------------------
curl.exe -fsS -o NUL http://127.0.0.1:8001/api/v1/health >nul 2>nul
if not errorlevel 1 goto :open_app
echo Iniciando a API local do TypeRush...
start "TypeRush API" /min "%VENV_PY%" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001
for /L %%I in (1,1,30) do (
  curl.exe -fsS -o NUL http://127.0.0.1:8001/api/v1/health >nul 2>nul
  if not errorlevel 1 goto :open_app
  timeout /t 1 /nobreak >nul
)
echo [ERRO] A API local nao respondeu em http://127.0.0.1:8001.
echo Veja a janela "TypeRush API" para o erro.
goto :fail

rem --- 5. Abre o jogo ---------------------------------------------------------
:open_app
echo Abrindo o TypeRush...
"%VENV_PY%" -m desktop.app.main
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

rem --- Funcoes ----------------------------------------------------------------
:find_python
rem Aceita Python 3.12, 3.13 ou 3.14 (pelo lancador "py" ou pelo "python" do PATH).
set "PY="
for %%V in (3.13 3.12 3.14) do (
  if not defined PY (
    py -%%V -c "import sys" >nul 2>nul && set "PY=py -%%V"
  )
)
if defined PY exit /b 0
python -c "import sys; sys.exit(0 if (3, 12) <= sys.version_info[:2] < (3, 15) else 1)" >nul 2>nul && set "PY=python"
if defined PY exit /b 0
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
exit /b 0

:install_python
echo O TypeRush precisa do Python 3.12 ou mais novo, que nao foi encontrado.
where winget >nul 2>nul
if errorlevel 1 goto :python_manual
choice /c SN /m "Instalar o Python 3.13 agora (winget, so para o seu usuario)"
if errorlevel 2 goto :python_manual
winget install -e --id Python.Python.3.13 --scope user
call :find_python
if defined PY exit /b 0
echo O Python foi instalado. Feche esta janela e abra o init-typerush.bat de novo.
exit /b 1

:python_manual
echo Instale o Python 3.13 em https://www.python.org/downloads/
echo marcando "Add python.exe to PATH", e abra o init-typerush.bat de novo.
exit /b 1
