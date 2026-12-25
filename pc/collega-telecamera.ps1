Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$f=New-Object Windows.Forms.Form -Property @{Text='Skynet - telecamera EZVIZ';ClientSize='440,170';StartPosition='CenterScreen';TopMost=$true;FormBorderStyle='FixedDialog';MaximizeBox=$false;MinimizeBox=$false}
$l=New-Object Windows.Forms.Label -Property @{Text="Scrivi il codice di verifica della telecamera (etichetta, di solito 6 lettere maiuscole).`r`nServe ad attivare il video in casa e a collegarla a Home Assistant.";Location='15,15';Size='410,50'}
$t=New-Object Windows.Forms.TextBox -Property @{Location='15,75';Size='410,25';UseSystemPasswordChar=$true;MaxLength=64}
$v=New-Object Windows.Forms.CheckBox -Property @{Text='Mostra';Location='15,108';AutoSize=$true};$v.Add_CheckedChanged({$t.UseSystemPasswordChar=-not $v.Checked})
$b=New-Object Windows.Forms.Button -Property @{Text='Collega';Location='245,125';Size='85,30';DialogResult='OK'}
$a=New-Object Windows.Forms.Button -Property @{Text='Annulla';Location='340,125';Size='85,30';DialogResult='Cancel'}
$f.Controls.AddRange(@($l,$t,$v,$b,$a));$f.AcceptButton=$b;$f.CancelButton=$a;$f.Add_Shown({$f.Activate();$t.Focus()})
if($f.ShowDialog() -ne 'OK'){'ANNULLATO';exit 2}
$p=New-Object Diagnostics.Process;$p.StartInfo.FileName='node';$p.StartInfo.Arguments='"'+$PSScriptRoot+'\collega-telecamera.js"';$p.StartInfo.UseShellExecute=$false;$p.StartInfo.CreateNoWindow=$true;$p.StartInfo.RedirectStandardInput=$true;$p.StartInfo.RedirectStandardOutput=$true
[void]$p.Start();$p.StandardInput.Write($t.Text);$p.StandardInput.Close();$t.Text='';$o=$p.StandardOutput.ReadToEnd();$p.WaitForExit();$o
[void][Windows.Forms.MessageBox]::Show(($o.Trim() -split "`n")[-1],'Skynet - telecamera EZVIZ')
exit $p.ExitCode
