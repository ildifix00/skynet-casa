' Avvia Whisper (riconoscimento vocale) per Skynet PC, senza finestra. Firewall: solo Raspberry.
Set sh = CreateObject("WScript.Shell")
d = sh.ExpandEnvironmentStrings("%USERPROFILE%") & "\skynet-pc"
n = d & "\whisper\Lib\site-packages\nvidia\"
Set e = sh.Environment("PROCESS")
e("PATH") = n & "cublas\bin;" & n & "cudnn\bin;" & e("PATH")
sh.CurrentDirectory = d
sh.Run "cmd /c """"" & d & "\whisper\Scripts\python.exe"" -m wyoming_faster_whisper --uri tcp://0.0.0.0:10300 --model large-v3-turbo --stt-library faster-whisper --device cuda --compute-type int8_float16 --language it --beam-size 1 --data-dir """ & d & "\modelli"" > """ & d & "\whisper.log"" 2>&1""", 0, False
