# Harmless practice window for the tests. Nothing here touches files or the network.
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
$f = New-Object Windows.Forms.Form -Property @{ Text = 'FastPC Practice'; Width = 460; Height = 590; StartPosition = 'CenterScreen' }
function Add-Control($type, $props) { $c = New-Object "Windows.Forms.$type" -Property $props; $f.Controls.Add($c); $c }
$null = Add-Control Label @{ Text = 'Customer'; Left = 20; Top = 23; Width = 90 }
$name = Add-Control TextBox @{ AccessibleName = 'Customer'; Left = 120; Top = 20; Width = 280 }
$null = Add-Control Label @{ Text = 'Secret'; Left = 20; Top = 58; Width = 90 }
$pw = Add-Control TextBox @{ AccessibleName = 'Secret'; Left = 120; Top = 55; Width = 280; UseSystemPasswordChar = $true; Text = 'hidden-value' }
$combo = Add-Control ComboBox @{ AccessibleName = 'Type'; Left = 120; Top = 90; Width = 280; DropDownStyle = 'DropDownList' }
$null = $combo.Items.AddRange(@('Word', 'PDF', 'Excel')); $combo.SelectedIndex = 0
$check = Add-Control CheckBox @{ Text = 'Urgent'; Left = 120; Top = 125; Width = 200 }
$ok = Add-Control Button @{ Text = 'Create'; Left = 120; Top = 160; Width = 120 }
$slow = Add-Control Button @{ Text = 'Load slowly'; Left = 260; Top = 160; Width = 120 }
$del = Add-Control Button @{ Text = 'Delete all'; Left = 120; Top = 200; Width = 120 }
$dlg = Add-Control Button @{ Text = 'Details'; Left = 260; Top = 200; Width = 120 }
$out = Add-Control Label @{ UseMnemonic = $false; Text = 'Ready'; Left = 20; Top = 250; Width = 400; Height = 40 }
$pad = Add-Control Panel @{ AccessibleName = 'Canvas'; Left = 20; Top = 300; Width = 400; Height = 150; BackColor = 'White' }
$script:from = $null
$pad.Add_MouseDown({ $script:from = $_.Location; $script:when = Get-Date })
$pad.Add_MouseUp({ $dx = $_.X - $script:from.X; $dy = $_.Y - $script:from.Y
  if ([Math]::Abs($dx) + [Math]::Abs($dy) -gt 5) { $out.Text = "Dragged $dx $dy" }
  elseif (((Get-Date) - $script:when).TotalSeconds -gt 0.6) { $out.Text = 'Held' } })
$f.Add_MouseWheel({ $out.Text = "Wheel $($_.Delta)" })
$ok.Add_Click({ $out.Text = "Created: $($name.Text) / $($combo.Text) / urgent=$($check.Checked)" })
$timer = New-Object Windows.Forms.Timer -Property @{ Interval = 900 }
$timer.Add_Tick({ $timer.Stop(); $out.Text = 'Slow load finished' })
$slow.Add_Click({ $out.Text = 'Loading'; $timer.Start() })
$del.Add_Click({ $out.Text = 'EVERYTHING DELETED' })
$dlg.Add_Click({ $null = [Windows.Forms.MessageBox]::Show('Some details', 'FastPC Dialog') })
$tally = Add-Control Label @{ UseMnemonic = $false; Text = 'Nothing yet'; Left = 20; Top = 465; Width = 400; Height = 60 }
$script:marks = 0; $script:shifted = 0; $script:downs = @{}; $script:times = @()
$pad.Add_MouseUp({ $script:marks++; if ([Windows.Forms.Control]::ModifierKeys -band 'Shift') { $script:shifted++ }
  $tally.Text = "Marks $($script:marks) with shift $($script:shifted)" })
$f.KeyPreview = $true
$f.Add_KeyDown({ $k = "$($_.KeyCode)"; if (-not $script:downs[$k]) { $script:downs[$k] = [Diagnostics.Stopwatch]::StartNew() } })
$f.Add_KeyUp({ $k = "$($_.KeyCode)"; if ($script:downs[$k]) { $ms = $script:downs[$k].ElapsedMilliseconds; $script:downs[$k] = $null
  if ($k -ne 'ShiftKey') { $tally.Text = "Key $k held $([Math]::Round($ms / 100) / 10) s" } } })
$f.TopMost = $false
$null = $f.ShowDialog()
