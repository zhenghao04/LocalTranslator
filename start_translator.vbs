Option Explicit

Dim shell, fso, scriptDir, appPath, command, fallbackCommand

Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
appPath = fso.BuildPath(scriptDir, "quick_translator.py")
shell.CurrentDirectory = scriptDir

command = "pyw -3 " & Chr(34) & appPath & Chr(34) & " --hidden"
fallbackCommand = "pythonw " & Chr(34) & appPath & Chr(34) & " --hidden"

On Error Resume Next
Err.Clear
shell.Run command, 0, False

If Err.Number <> 0 Then
    Err.Clear
    shell.Run fallbackCommand, 0, False
End If

If Err.Number <> 0 Then
    MsgBox "Quick Translator failed to start. Make sure Python 3 is installed.", vbExclamation, "Quick Translator"
End If
