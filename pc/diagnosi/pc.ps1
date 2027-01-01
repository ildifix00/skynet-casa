# Controlli del PC per la diagnosi di Skynet. Legge soltanto, non cambia nulla. Stampa JSON: {fatti, problemi}.
$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.Encoding]::UTF8
$script:p=New-Object Collections.ArrayList; $script:n=0
function Prova($nome,[scriptblock]$f){ $script:n++; try{ & $f | ForEach-Object{ [void]$script:p.Add([string]$_) } }catch{ [void]$script:p.Add("non sono riuscita a controllare: $nome") } }
function Porta($n){ $c=New-Object Net.Sockets.TcpClient; try{ $c.ConnectAsync('127.0.0.1',$n).Wait(1500) -and $c.Connected }catch{ $false }finally{ $c.Close() } }
Prova 'spazio sui dischi' { Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | Where-Object{ $_.Size -gt 20GB -and $_.FreeSpace -lt 15GB } | ForEach-Object{ "sul disco $($_.DeviceID[0]) restano solo $([math]::Floor($_.FreeSpace/1GB)) giga" } }
Prova 'salute dei dischi' { Get-PhysicalDisk | Where-Object{ "$($_.HealthStatus)" -ne 'Healthy' } | ForEach-Object{ "il disco $($_.FriendlyName) segnala un guasto: salva i dati" } }
Prova 'memoria' { $o=Get-CimInstance Win32_OperatingSystem; $l=$o.FreePhysicalMemory/1MB; if($l -lt 1.5){ 'la memoria del PC è quasi finita' } }
Prova 'scheda video' { $g=(& nvidia-smi.exe --query-gpu=temperature.gpu --format=csv,noheader,nounits | Select-Object -First 1); if([int]$g -ge 85){ "la scheda video è troppo calda, $g gradi" } }
Prova 'antivirus' { if(-not (Get-MpComputerStatus).RealTimeProtectionEnabled){ 'la protezione antivirus di Windows è spenta' } }
Prova 'spegnimenti improvvisi' { $e=@(Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='Microsoft-Windows-Kernel-Power';Id=41;StartTime=(Get-Date).AddDays(-1)} -ErrorAction SilentlyContinue); if($e.Count){ 'nelle ultime 24 ore il PC si è spento di colpo' } }
Prova 'cervello di Skynet' { try{ $m=(Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 4).models.name; if($m -notcontains 'skynet:latest'){ 'manca il modello del cervello di Skynet' } }catch{ 'il cervello di Skynet sul PC è spento' } }
Prova 'riconoscimento vocale' { if(-not (Porta 10300)){ 'il riconoscimento della voce sul PC è spento' } }
Prova 'pannello' { if(-not (Porta 8790)){ 'il pannello di Skynet sul PC è chiuso' } }
Prova 'agenti' { $c=@(Get-CimInstance Win32_Process -Filter "name='node.exe'" | Where-Object{ $_.CommandLine -match 'skynet-pc\\agente(-file)?\.js' }); if($c.Count -lt 2){ 'i comandi per il PC non sono tutti attivi' } }
Prova 'collegamento al Raspberry' { $c=New-Object Net.Sockets.TcpClient; try{ if(-not ($c.ConnectAsync('@@IP_RASPBERRY@@',8123).Wait(3000))){ 'il PC non raggiunge il Raspberry' } }finally{ $c.Close() } }
@{fatti=$script:n;problemi=@($script:p)} | ConvertTo-Json -Compress
