# ppk_rtklib.ps1 (03.12.2026) - PPK of the LC29H and the Pixel 8 Pro in RTKLIB, goal 1 (chapter 4, section PPK).
# PowerShell, because rnx2rtkp.exe called from Git Bash gets mangled arguments ("error : no obs data").
#
# Signal codes of the base. The VRS RINEX files from ASG-EUPOS do not use the same codes every day:
#   05.10 base: GPS L5X, Galileo L1X/L5X, BeiDou L5X
#   03.10, 06.10 bases: GPS L5Q, Galileo L1C/L5Q, BeiDou L5P
# The headers also declare codes that stay empty, so RTKLIB must be told which code to read (misc-rnxopt2).
# The configs in measurement_accuracy/config/ carry "-GL5X -EL1X -CL5X" (right for 05.10 only); this script appends
# the code selection that matches each base to a temporary copy of the config. A wrong selection drops Galileo,
# GPS L5 and BeiDou B2a of the base without any error message (checked 03.12.2026 on single epochs of the files).
#
# Inputs: the files of measurement_accuracy/ unpacked to $In\<DDMM>\ : lc29h\raw_f3_251.obs, pixel\pixel_DDMM.obs,
# base RINEX + nav from base_station_asg_eupos\<date>_*.zip (Krakow: baza_vrs_DDMM.26o; 03.10: order_7\*.26o).
# Binary: RTKLIB EX 2.5.1 (rtklibexplorer), Windows release.
#
# Runs (output into measurement_accuracy\<site>\<date>\<device>\rtklib_ppk\):
#   ppk_lc29h_DDMM.pos               ppk_lc29h.conf          -f 3 -sys G,R,E,C  all signals, fix-and-hold, C/N0 mask 40
#   ppk_lc29h_l1e1_DDMM.pos          ppk_lc29h_l1e1.conf     -f 1 -sys G,E      GPS L1 + Galileo E1 only (control)
#   ppk_pixel_mask35_DDMM.pos        ppk_px35.conf           -f 3 -sys G,R,E,C  fix-and-hold, C/N0 mask 35
#   ppk_pixel_float_mask25_DDMM.pos  ppk_px_noar_snr25.conf  -f 3 -sys G,R,E,C  no ambiguity resolution, mask 25 (control)
#   ppk_pixel_float_nomask_DDMM.pos  ppk_px_noar_snroff.conf -f 3 -sys G,R,E,C  no ambiguity resolution, no mask (control)
# Statistics: scripts/measurement_accuracy/ppk_stats.py.
#
# Usage: powershell -File ppk_rtklib.ps1 -In <unpacked inputs> -Day 0310 [-Rnx <rnx2rtkp.exe>]
param([Parameter(Mandatory)][string]$In, [Parameter(Mandatory)][string]$Day,
      [string]$Rnx = "rnx2rtkp.exe")
$RnxOpt2 = @{ "0310" = "-GL5Q -EL1C -EL5Q -CL5P"; "0610" = "-GL5Q -EL1C -EL5Q -CL5P"; "0510" = "-GL5X -EL1X -EL5X -CL5X" }
$Site = @{ "0310" = "open_sky_swietokrzyskie\2026-10-03"; "0510" = "krakow_urban\2026-10-05"; "0610" = "krakow_urban\2026-10-06" }
$Repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$C = Join-Path $Repo "measurement_accuracy\config"
$S = Join-Path $Repo "measurement_accuracy\$($Site[$Day])"
Set-Location (Join-Path $In $Day)
$B = if (Test-Path "baza_vrs_$Day.26o") { "baza_vrs_$Day.26o" } else { (Get-ChildItem order_*\*.26o | Select-Object -First 1).FullName }
$N = Get-ChildItem order_* -Recurse | Where-Object { $_.Extension -in ".26c", ".26g", ".26j", ".26l", ".26n" } | ForEach-Object FullName
$runs = @(
  @("lc29h", "ppk_lc29h",              "ppk_lc29h.conf",          @("-f", "3", "-sys", "G,R,E,C"), "lc29h\raw_f3_251.obs"),
  @("lc29h", "ppk_lc29h_l1e1",         "ppk_lc29h_l1e1.conf",     @("-f", "1", "-sys", "G,E"),     "lc29h\raw_f3_251.obs"),
  @("pixel", "ppk_pixel_mask35",       "ppk_px35.conf",           @("-f", "3", "-sys", "G,R,E,C"), "pixel\pixel_$Day.obs"),
  @("pixel", "ppk_pixel_float_mask25", "ppk_px_noar_snr25.conf",  @("-f", "3", "-sys", "G,R,E,C"), "pixel\pixel_$Day.obs"),
  @("pixel", "ppk_pixel_float_nomask", "ppk_px_noar_snroff.conf", @("-f", "3", "-sys", "G,R,E,C"), "pixel\pixel_$Day.obs"))
foreach ($r in $runs) {
  $dev, $name, $conf, $opt, $obs = $r
  $O = Join-Path $S "$dev\rtklib_ppk"
  New-Item -ItemType Directory -Force $O | Out-Null
  $k = Join-Path $env:TEMP "ppk_rtklib_${name}_$Day.conf"
  (Get-Content (Join-Path $C $conf)) + "misc-rnxopt2       =$($RnxOpt2[$Day])" | Set-Content -Encoding ascii $k
  Write-Host "$(Get-Date -Format T) start $name $Day"
  & $Rnx -k $k @opt -o (Join-Path $O "${name}_$Day.pos") $obs $B @N 2>$null
  Remove-Item (Join-Path $O "${name}_${Day}_events.pos") -ErrorAction SilentlyContinue
  Write-Host "$(Get-Date -Format T) end $name $Day"
}
Write-Host "KONIEC $Day"
