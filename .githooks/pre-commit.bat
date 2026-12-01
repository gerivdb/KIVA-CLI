@echo off
pwsh -WindowStyle Hidden -ExecutionPolicy Bypass -File "%~dp0pre-commit.ps1" %*

