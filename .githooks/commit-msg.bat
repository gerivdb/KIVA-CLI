@echo off
pwsh -WindowStyle Hidden -ExecutionPolicy Bypass -File "%~dp0commit-msg.ps1" %*

