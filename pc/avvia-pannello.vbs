' Apre la finestra di Skynet sul PC e si mette in ascolto.
Set sh = CreateObject("WScript.Shell") : Set fs = CreateObject("Scripting.FileSystemObject")
d = sh.ExpandEnvironmentStrings("%USERPROFILE%") & "\skynet-pc"
Function Attivo()
  On Error Resume Next
  Set h = CreateObject("MSXML2.ServerXMLHTTP.6.0") : h.setTimeouts 500, 500, 1500, 1500
  h.open "GET", "http://127.0.0.1:8790/dati", False : h.send
  Attivo = (Err.Number = 0) : If Attivo Then Attivo = (h.status = 200)
End Function
If Not Attivo() Then
  sh.Environment("PROCESS")("SKYNET_HA") = "http://@@IP_RASPBERRY@@:8123" : sh.Environment("PROCESS")("SKYNET_LOCALE") = "1" : sh.Environment("PROCESS")("PYTHONUNBUFFERED") = "1"
  sh.Run "cmd /c """"" & d & "\pannello\Scripts\python.exe"" """ & d & "\schermo\server.py"" > """ & d & "\pannello.log"" 2>&1""", 0, False
  For i = 1 To 20 : WScript.Sleep 400 : If Attivo() Then Exit For
  Next
End If
If WScript.Arguments.Count > 0 Then WScript.Quit
e = sh.ExpandEnvironmentStrings("%ProgramFiles(x86)%") & "\Microsoft\Edge\Application\msedge.exe"
sh.Run """" & e & """ --app=http://127.0.0.1:8790/?ascolta=1 --user-data-dir=""" & d & "\pannello-profilo"" --no-first-run --autoplay-policy=no-user-gesture-required --window-size=1100,700", 1, False
