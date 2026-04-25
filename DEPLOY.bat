@echo off
echo ==========================================
echo   Decorauto ML Bot — Setup e Deploy
echo ==========================================
echo.

REM 1. Inicializar Git
echo [1/4] Inicializando repositorio Git...
cd /d "%~dp0"
git init -b main
git add -A
git commit -m "feat: Decorauto ML Bot - automacao de respostas ML"

echo.
echo [2/4] Repositorio local criado!
echo.
echo ==========================================
echo   PROXIMO PASSO (manual):
echo ==========================================
echo.
echo 1. Crie um repositorio no GitHub:
echo    https://github.com/new
echo    Nome: decorauto-ml-bot (privado)
echo.
echo 2. Depois de criar, rode os comandos abaixo
echo    substituindo SEU_USUARIO pelo seu usuario GitHub:
echo.
echo    git remote add origin https://github.com/SEU_USUARIO/decorauto-ml-bot.git
echo    git push -u origin main
echo.
echo 3. Depois va ao Railway (https://railway.app)
echo    e conecte o repositorio para deploy automatico.
echo.
pause
