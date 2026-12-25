# Legge la finestra che l'utente sta usando: immagine, pulsanti veri con la loro posizione, cursore. Non clicca e non scrive nulla.
$ErrorActionPreference='Stop'; [Console]::OutputEncoding=New-Object Text.UTF8Encoding $false
Add-Type -AssemblyName System.Drawing,System.Windows.Forms,UIAutomationClient,UIAutomationTypes,WindowsBase
Add-Type @"
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public static class F { public delegate bool P(IntPtr h,IntPtr l); [StructLayout(LayoutKind.Sequential)] public struct R { public int L,T,Ri,B; } [StructLayout(LayoutKind.Sequential)] public struct Pt { public int X,Y; }
[DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); [DllImport("user32.dll")] static extern bool EnumWindows(P p,IntPtr l); [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h); [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
[DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h,StringBuilder s,int n); [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow(); [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
[DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h,int a,out int v,int s); [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h,int a,out R v,int s); [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h,IntPtr dc,uint f); [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h,out R r); [DllImport("user32.dll")] public static extern bool GetCursorPos(out Pt p);
public static string Titolo(IntPtr h){ var s=new StringBuilder(300); GetWindowText(h,s,300); return s.ToString(); }
public static List<IntPtr> Finestre(){ var l=new List<IntPtr>(); EnumWindows((h,x)=>{ int c; DwmGetWindowAttribute(h,14,out c,4); if(IsWindowVisible(h)&&!IsIconic(h)&&c==0&&Titolo(h)!="") l.Add(h); return true; },IntPtr.Zero); return l; } }
"@
$null=[F]::SetProcessDPIAware()
$scelta=$null; foreach($h in [F]::Finestre()){ $n=0; $null=[F]::GetWindowThreadProcessId($h,[ref]$n); $p=(Get-Process -Id $n -ErrorAction SilentlyContinue).ProcessName; $t=[F]::Titolo($h); if($t -match '^SKYNET$|^Program Manager$' -or $p -in 'SkynetGlobo','TextInputHost'){continue}; $r=New-Object F+R; $null=[F]::DwmGetWindowAttribute($h,9,[ref]$r,16); if(($r.Ri-$r.L) -lt 200 -or ($r.B-$r.T) -lt 120){continue}; $scelta=$h; break }
if(-not $scelta){ throw 'Non vedo finestre aperte sul PC.' }
$w=$r.Ri-$r.L; $alt=$r.B-$r.T; $davanti=[F]::GetForegroundWindow() -eq $scelta
$bmp=New-Object Drawing.Bitmap $w,$alt; $g=[Drawing.Graphics]::FromImage($bmp)
if($davanti){ $g.CopyFromScreen($r.L,$r.T,0,0,$bmp.Size) } else { $q=New-Object F+R; $null=[F]::GetWindowRect($scelta,[ref]$q); $tmp=New-Object Drawing.Bitmap ($q.Ri-$q.L),($q.B-$q.T); $gt=[Drawing.Graphics]::FromImage($tmp); $dc=$gt.GetHdc(); $null=[F]::PrintWindow($scelta,$dc,2); $gt.ReleaseHdc($dc); $g.DrawImage($tmp,$q.L-$r.L,$q.T-$r.T) }
$k=[math]::Min(1,1280/$w); $s=New-Object Drawing.Bitmap $bmp,([int]($w*$k)),([int]($alt*$k)); $m=New-Object IO.MemoryStream; $s.Save($m,[Drawing.Imaging.ImageFormat]::Jpeg)
# elementi cliccabili, compresi i menu aperti dello stesso programma
$AE=[Windows.Automation.AutomationElement]; $CT=[Windows.Automation.ControlType]; $tipi=@{}; foreach($x in 'Button','MenuItem','TabItem','Hyperlink','Edit','ComboBox','CheckBox','RadioButton','ListItem','TreeItem','SplitButton'){ $tipi[$CT::$x.Id]=$x }
$cond=New-Object Windows.Automation.AndCondition (New-Object Windows.Automation.PropertyCondition $AE::IsOffscreenProperty,$false),(New-Object Windows.Automation.OrCondition ([Windows.Automation.Condition[]]@($tipi.Keys|ForEach-Object{ New-Object Windows.Automation.PropertyCondition $AE::ControlTypeProperty,([Windows.Automation.ControlType]::LookupById($_)) })))
$cr=New-Object Windows.Automation.CacheRequest; foreach($x in $AE::NameProperty,$AE::ControlTypeProperty,$AE::BoundingRectangleProperty,$AE::IsPasswordProperty,$AE::IsEnabledProperty){ $cr.Add($x) }; $cr.AutomationElementMode='None'
$pid2=0; $null=[F]::GetWindowThreadProcessId($scelta,[ref]$pid2); $l=New-Object Collections.ArrayList; $visti=@{}
$rad=@($AE::RootElement.FindAll('Children',([Windows.Automation.PropertyCondition]::new($AE::ProcessIdProperty,[int]$pid2))) | Where-Object { $_.Current.NativeWindowHandle -eq [int]$scelta -or $_.Current.ControlType -eq $CT::Menu -or $_.Current.ClassName -match '#32768|Popup|Menu' })
$act=$cr.Activate(); try{ foreach($e in $rad){ foreach($x in $e.FindAll('Descendants',$cond)){ $n="$($x.Cached.Name)".Trim() -replace '\s+',' '; $b=$x.Cached.BoundingRectangle; if(-not $n -or $n.Length -gt 60 -or $x.Cached.IsPassword -or $b.IsEmpty -or $b.Width -lt 4){continue}; $id="$n|$([int]$b.X)|$([int]$b.Y)"; if($visti[$id]){continue}; $visti[$id]=1; $null=$l.Add(@{n=$n;t=$tipi[$x.Cached.ControlType.Id];x=[int]($b.X+$b.Width/2);y=[int]($b.Y+$b.Height/2);on=$x.Cached.IsEnabled}); if($l.Count -ge 160){break} } } } finally { $act.Dispose() }
$cu=New-Object F+Pt; $null=[F]::GetCursorPos([ref]$cu)
ConvertTo-Json -Compress -Depth 4 @{titolo=[F]::Titolo($scelta);programma=(Get-Process -Id $pid2).ProcessName;x=$r.L;y=$r.T;w=$w;h=$alt;cx=$cu.X;cy=$cu.Y;elementi=@($l);img=[Convert]::ToBase64String($m.ToArray())}
