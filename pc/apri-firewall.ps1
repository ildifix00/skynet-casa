# Permette SOLO al Raspberry (@@IP_RASPBERRY@@) di raggiungere Ollama su questo PC.
$nome = 'Skynet - Ollama solo dal Raspberry'
Get-NetFirewallRule -DisplayName $nome -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName $nome -Direction Inbound -Action Allow -Protocol TCP -LocalPort 11434 `
  -RemoteAddress @@IP_RASPBERRY@@ -Profile Any -Program "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
