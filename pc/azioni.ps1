param([string]$azione)
# Elenco chiuso di azioni consentite a Skynet. Nessun comando libero.
$ErrorActionPreference='Stop'; $valore="$env:SKYNET_VALORE"; [Console]::OutputEncoding=New-Object Text.UTF8Encoding $false
function Send-Key($c){ Add-Type -Name K -Namespace W -MemberDefinition '[DllImport("user32.dll")] public static extern void keybd_event(byte b,byte s,uint f,UIntPtr e);'; [W.K]::keybd_event($c,0,1,[UIntPtr]::Zero); [W.K]::keybd_event($c,0,3,[UIntPtr]::Zero) }
function Get-Vol { Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices;
[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IVol { int a();int b();int c();int d(); int SetL(float v,Guid g); int e(); int GetL(out float v); int f();int h();int i();int j(); int SetM([MarshalAs(UnmanagedType.Bool)] bool m,Guid g); int GetM(out bool m); }
[Guid("D666063F-1587-4E43-81F1-B948E807363F"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IDev { int Activate(ref Guid i,int c,IntPtr p,[MarshalAs(UnmanagedType.IUnknown)] out object o); }
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IEn { int a(); int Def(int f,int r,out IDev d); }
[ComImport,Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class En {}
public static class Vol { static IVol V(){ IDev d; ((IEn)(new En())).Def(0,1,out d); Guid g=typeof(IVol).GUID; object o; d.Activate(ref g,23,IntPtr.Zero,out o); return (IVol)o; }
 public static float L { get{ float v; V().GetL(out v); return v; } set{ V().SetL(value,Guid.Empty); } }
 public static bool M { get{ bool m; V().GetM(out m); return m; } set{ V().SetM(value,Guid.Empty); } } }
"@ }
function Show-Vol { "Volume al $([math]::Round([Vol]::L*100)) per cento$(if([Vol]::M){', muto'})" }
function Set-Tema($v){ $p='HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'; Set-ItemProperty $p AppsUseLightTheme $v -Type DWord; Set-ItemProperty $p SystemUsesLightTheme $v -Type DWord }
switch($azione){
 'leggi_volume' { Get-Vol; Show-Vol }
 'volume' { Get-Vol; if($valore.Trim() -notmatch '^\d{1,3}([.,]0+)?$'){ return (Show-Vol) }; $n=[int]($valore.Trim() -replace '[.,].*'); if($n -lt 0 -or $n -gt 100){throw 'Il volume va da 0 a 100'}; [Vol]::L=$n/100; [Vol]::M=$false; Show-Vol }
 'alza_volume' { Get-Vol; [Vol]::L=[single][math]::Min([double]1,[double][Vol]::L+0.1); Show-Vol }
 'abbassa_volume' { Get-Vol; [Vol]::L=[single][math]::Max([double]0,[double][Vol]::L-0.1); Show-Vol }
 'muto' { Get-Vol; [Vol]::M=$true; Show-Vol }
 'togli_muto' { Get-Vol; [Vol]::M=$false; Show-Vol }
 'tema_scuro' { Set-Tema 0; 'Tema scuro attivato' }
 'tema_chiaro' { Set-Tema 1; 'Tema chiaro attivato' }
 'play_pausa' { Send-Key 0xB3; 'Inviato play o pausa' }
 'brano_successivo' { Send-Key 0xB0; 'Brano successivo' }
 'brano_precedente' { Send-Key 0xB1; 'Brano precedente' }
 'blocca_pc' { rundll32.exe user32.dll,LockWorkStation; 'PC bloccato' }
 'apri_impostazioni' { $m=@{schermo='display';audio='sound';wifi='network-wifi';bluetooth='bluetooth';aggiornamenti='windowsupdate';energia='powersleep';notifiche='notifications';app='appsfeatures';sfondo='personalization-background';archiviazione='storagesense'}; $k="$valore".ToLower().Trim(); if(-not $m[$k]){throw "Pagine disponibili: $($m.Keys -join ', ')"}; Start-Process "ms-settings:$($m[$k])"; "Aperte le impostazioni: $k" }
 'apri_programma' { $q="$valore".Trim(); if($q.Length -lt 2){throw 'Nome del programma mancante'}; $a=@(Get-StartApps | Where-Object { $_.Name.IndexOf($q,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.Name -notmatch 'disinstalla|uninstall|PowerShell|Prompt dei comandi|Terminal' } | Sort-Object {$_.Name.Length}); if(-not $a){throw "Nessun programma trovato con nome $q"}; Start-Process explorer.exe "shell:AppsFolder\$($a[0].AppID)"; "Aperto $($a[0].Name)" }
 'stato' { $o=Get-CimInstance Win32_OperatingSystem; $c=(Get-CimInstance Win32_Processor|Measure-Object LoadPercentage -Average).Average; $d=Get-PSDrive C; $g=(nvidia-smi --query-gpu=utilization.gpu,temperature.gpu --format=csv,noheader,nounits) -split ','; "Processore al $c per cento, memoria usata al $([math]::Round(100-100*$o.FreePhysicalMemory/$o.TotalVisibleMemorySize)) per cento, disco C con $([math]::Round($d.Free/1GB)) giga liberi, scheda video al $($g[0].Trim()) per cento e $($g[1].Trim()) gradi, acceso da $([math]::Round(((Get-Date)-$o.LastBootUpTime).TotalHours)) ore" }
 'cattura' { Add-Type -AssemblyName System.Drawing,System.Windows.Forms; Add-Type -Name D -Namespace W -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'; $null=[W.D]::SetProcessDPIAware()
   $b=[Windows.Forms.Screen]::PrimaryScreen.Bounds; $i=New-Object Drawing.Bitmap $b.Width,$b.Height; $g=[Drawing.Graphics]::FromImage($i); $g.CopyFromScreen($b.Location,[Drawing.Point]::Empty,$b.Size)
   $r=[math]::Min(1,1600/$b.Width); $s=New-Object Drawing.Bitmap $i,([int]($b.Width*$r)),([int]($b.Height*$r)); $m=New-Object IO.MemoryStream; $s.Save($m,[Drawing.Imaging.ImageFormat]::Jpeg); [Convert]::ToBase64String($m.ToArray()) }
 default { throw 'Azione non consentita' }
}
