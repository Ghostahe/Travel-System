Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
d = fso.GetParentFolderName(WScript.ScriptFullName)
WshShell.Run """" & "C:\Program Files\Python312\python.exe" & """ """ & d & "\launcher.py""", 1, False
Set WshShell = Nothing
Set fso = Nothing
