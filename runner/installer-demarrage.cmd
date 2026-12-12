@echo off
rem Ajoute l executant LOUK au demarrage de Windows (raccourci dans le dossier Demarrage).
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\LOUK runner.lnk'); $s.TargetPath='%~dp0start-runner.cmd'; $s.WorkingDirectory='%~dp0'; $s.WindowStyle=7; $s.Save()"
echo Executant LOUK ajoute au demarrage de Windows.
pause
