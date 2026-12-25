param([ValidateSet('accendi','spegni')][string]$stato)
# Accende o spegne la parte di Skynet che gira sul PC. Il Raspberry continua da solo con il suo assistente.
$d="$env:USERPROFILE\skynet-pc"; $o="$env:LOCALAPPDATA\Programs\Ollama\"
function Get-Skynet($quale){ Get-CimInstance Win32_Process | Where-Object { $p=$_; $c="$($p.CommandLine)"; switch($quale){
  'pannello' { ($p.Name -like 'python*' -and $c -like '*skynet-pc\schermo\server.py*') -or ($p.Name -eq 'msedge.exe' -and $c -like '*skynet-pc\pannello-profilo*') }
  'agente'   { $p.Name -eq 'node.exe' -and $c -like '*skynet-pc\agente*.js*' }
  'whisper'  { $p.Name -like 'python*' -and $c -like '*wyoming_faster_whisper*' }
  'ollama'   { "$($p.ExecutablePath)".StartsWith($o,[StringComparison]::OrdinalIgnoreCase) } } } }
if($stato -eq 'spegni'){ foreach($q in 'pannello','agente','whisper','ollama'){ Get-Skynet $q | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue } } }   # il pannello per primo: riaccenderebbe Whisper
else { foreach($q in 'agente','whisper','ollama'){ if(-not (Get-Skynet $q)){ Start-Process wscript.exe "`"$d\avvia-$q.vbs`"" } } }
