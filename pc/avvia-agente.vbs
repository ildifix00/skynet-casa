' Avvia l'agente di Skynet sul PC, senza finestra.
Set sh = CreateObject("WScript.Shell")
d = sh.ExpandEnvironmentStrings("%USERPROFILE%") & "\skynet-pc"
sh.CurrentDirectory = d
sh.Run "cmd /c """"C:\Program Files\nodejs\node.exe"" """ & d & "\agente.js"" > """ & d & "\agente.log"" 2>&1""", 0, False
sh.Run "cmd /c """"C:\Program Files\nodejs\node.exe"" """ & d & "\agente-file.js"" > """ & d & "\agente-file.log"" 2>&1""", 0, False
sh.Run "cmd /c """"C:\Program Files\nodejs\node.exe"" """ & d & "\agente-diagnosi.js"" > """ & d & "\agente-diagnosi.log"" 2>&1""", 0, False
