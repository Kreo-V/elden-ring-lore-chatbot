@echo off
setlocal
title Elden Ring Chatbot - Local Server
pushd "%~dp0"
if errorlevel 1 goto directory_error

if exist ".venv\Scripts\python.exe" goto check_dependencies

echo Creating the local Python environment...
py -3.12 -m venv .venv
if errorlevel 1 (
    echo Python 3.12 is required. Install it with the Windows Python launcher and try again.
    goto failed
)
goto install_dependencies

:check_dependencies
".venv\Scripts\python.exe" -c "import importlib.util, sys; modules = ('uvicorn', 'fastapi', 'pydantic_settings', 'langchain', 'langchain_classic', 'langchain_community', 'langchain_groq', 'langchain_huggingface', 'chromadb', 'pypdf', 'unstructured', 'sentence_transformers'); sys.exit(0 if all(importlib.util.find_spec(name) is not None for name in modules) else 1)" >nul 2>&1
if not errorlevel 1 goto check_config

:install_dependencies
echo Installing chatbot dependencies. The first setup may take several minutes...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed

:check_config
if exist ".env" goto check_key
copy /y ".env.example" ".env" >nul
if errorlevel 1 goto failed

:check_key
".venv\Scripts\python.exe" -c "from backend.settings import settings; import sys; key = (settings.groq_api_key or '').strip(); sys.exit(0 if key and key != 'your-groq-api-key' else 1)"
if errorlevel 1 (
    echo Set GROQ_API_KEY in the .env file, then run this launcher again.
    goto failed
)

echo.
echo Open http://localhost:8000 in your browser once the server starts.
echo The lore archive may take a little time to initialize.
echo Keep this window open. Press Ctrl+C to stop the chatbot.
echo.
".venv\Scripts\python.exe" -m backend.voice_bootstrap
".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
if errorlevel 1 goto failed
popd
exit /b 0

:failed
echo.
echo The chatbot could not start. Review the message above.
pause
popd
exit /b 1

:directory_error
echo Could not open the chatbot folder.
pause
exit /b 1
