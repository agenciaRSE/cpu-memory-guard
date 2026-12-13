# Read-only diagnosis of a slow Windows PC: who uses the CPU, and who keeps launching short-lived processes.
#   powershell -NoProfile -ExecutionPolicy Bypass -File diagnose.ps1 [-Seconds 30]
# Uses WMI so protected processes (Microsoft Defender) are counted too, without admin rights.
param([ValidateRange(5, 300)][int]$Seconds = 30)

$cores = [Environment]::ProcessorCount
$sessionDir = Join-Path $env:USERPROFILE '.claude\sessions'
$boundary = 'explorer.exe', 'services.exe', 'svchost.exe', 'wininit.exe', 'winlogon.exe'
$procs = @{}; $firstCpu = @{}; $fresh = @{}

function Read-Snapshot([bool]$isFirst) {
    foreach ($p in Get-CimInstance Win32_Process -Property ProcessId, ParentProcessId, Name, CommandLine, CreationDate, KernelModeTime, UserModeTime) {
        if ($p.ProcessId -eq 0 -or -not $p.CreationDate) { continue }
        $key = "$($p.ProcessId)|$($p.CreationDate.Ticks)"
        $cpu = ($p.KernelModeTime + $p.UserModeTime) / 1e7
        if (-not $firstCpu.ContainsKey($key)) {
            $firstCpu[$key] = $(if ($isFirst) { $cpu } else { 0 })
            if (-not $isFirst) { $fresh[$key] = $true }
        }
        $procs[$key] = [pscustomobject]@{ Key = $key; Id = [int]$p.ProcessId; Parent = [int]$p.ParentProcessId; Name = $p.Name; Cmd = "$($p.CommandLine)"; Start = $p.CreationDate; Cpu = $cpu }
    }
}

$clock = [Diagnostics.Stopwatch]::StartNew()
Read-Snapshot $true
$measureFrom = $clock.Elapsed.TotalSeconds
while ($clock.Elapsed.TotalSeconds -lt $Seconds) { Start-Sleep -Milliseconds 800; Read-Snapshot $false }
$span = [math]::Max(1, $clock.Elapsed.TotalSeconds - $measureFrom)

$byId = @{}
foreach ($p in $procs.Values) { if (-not $byId.ContainsKey($p.Id) -or $byId[$p.Id].Start -lt $p.Start) { $byId[$p.Id] = $p } }

# Nearest Claude Code session above the process; otherwise the outermost app that started it.
function Get-Owner($p) {
    $root = $p.Name; $q = $p
    for ($i = 0; $i -lt 20 -and $q; $i++) {
        if ($q.Id -eq $PID) { return '(this diagnosis)' }
        if ($q.Name -eq 'claude.exe') {
            $label = "claude $($q.Id)"
            try { $s = [IO.File]::ReadAllText((Join-Path $sessionDir "$($q.Id).json")) | ConvertFrom-Json; if ($s.name) { $label += " [$($s.name)]" } } catch {}
            return $label
        }
        if ($boundary -contains $q.Name) { break }
        if ($q.Name -ne 'conhost.exe') { $root = $q.Name; if ($q.Cmd -match '([^\\/"]+\.ps1)') { $root += " ($($Matches[1]))" } }
        $up = $byId[$q.Parent]
        if ($up -and $up.Start -gt $q.Start) { $up = $null }   # parent id reused by a newer process
        $q = $up
    }
    $root
}

$now = Get-Date
"== CPU during ${Seconds}s (% of the whole machine, $cores logical cores)"
$procs.Values | ForEach-Object {
    $up = [math]::Max(1, ($now - $_.Start).TotalSeconds)
    [pscustomobject]@{ 'CPU%' = [math]::Round(($_.Cpu - $firstCpu[$_.Key]) / $span / $cores * 100, 1)
        'SinceStart%' = [math]::Round($_.Cpu / $up / $cores * 100, 1); Name = $_.Name; Id = $_.Id; Owner = (Get-Owner $_) }
} | Sort-Object 'CPU%' -Descending | Select-Object -First 12 | Format-Table -AutoSize | Out-String -Width 200

$launched = @($fresh.Keys | ForEach-Object { $procs[$_] } | ForEach-Object {
        [pscustomobject]@{ Owner = (Get-Owner $_); Name = $_.Name; Cmd = $_.Cmd } } | Where-Object Owner -ne '(this diagnosis)')
"== New processes: $([int]($launched.Count / $span * 60)) per minute (a minimum: the shortest ones are missed)"
$launched | Group-Object Owner | Sort-Object Count -Descending | Select-Object -First 8 |
    Format-Table @{n = 'PerMin'; e = { [int]($_.Count / $span * 60) } }, @{n = 'Owner'; e = { $_.Name } } -AutoSize | Out-String -Width 200
"== Most repeated commands"
$launched | Where-Object { $_.Name -ne 'conhost.exe' -and $_.Cmd } | Group-Object Owner, Cmd | Sort-Object Count -Descending | Select-Object -First 8 |
    ForEach-Object { $t = $_.Name; "{0,4}x  {1}" -f $_.Count, $t.Substring(0, [math]::Min(230, $t.Length)) }

''
'== Live Claude Code sessions'
foreach ($p in ($procs.Values | Where-Object Name -eq 'claude.exe')) {
    try { $s = [IO.File]::ReadAllText((Join-Path $sessionDir "$($p.Id).json")) | ConvertFrom-Json } catch { continue }
    $flag = $(if ($s.cwd -match '\\(kDrive|OneDrive[^\\]*|Dropbox|Google Drive|My Drive|iCloudDrive)(\\|$)') { '  <- inside a cloud-synced folder' } else { '' })
    "$($p.Id) [$($s.name)] $($s.status) $($s.cwd)$flag"
}
