@echo off
cd /d "%~dp0"
if "%~1"=="" (
 echo Usage: SET_EXPRESSION.bat talk ^| think ^| celebrate ^| wake ^| sleep ^| idle
 pause
 exit /b 1
)
echo %~1>command.txt
echo Requested expression: %~1
