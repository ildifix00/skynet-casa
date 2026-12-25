# Permette SOLO al Raspberry (@@IP_RASPBERRY@@) di raggiungere Whisper su questo PC.
$nome = 'Skynet - Whisper solo dal Raspberry'
Get-NetFirewallRule -DisplayName $nome -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName $nome -Direction Inbound -Action Allow -Protocol TCP -LocalPort 10300 -RemoteAddress @@IP_RASPBERRY@@ -Profile Any
