param([int]$Minutes = 300)
$ErrorActionPreference = "Stop"
$log = "C:\Users\LENOVO\Documents\Default Project\ocr_work\keep_awake.log"
try {
    $sig = "using System;using System.Runtime.InteropServices;public class Awake{[DllImport(`"kernel32.dll`")]public static extern uint SetThreadExecutionState(uint f);}"
    if (-not ("Awake" -as [type])) { Add-Type -TypeDefinition $sig }
    $flags = [uint32]2147483649
    $deadline = (Get-Date).AddMinutes($Minutes)
    "start $(Get-Date -f HH:mm:ss) for $Minutes min" | Out-File $log -Encoding utf8
    while ((Get-Date) -lt $deadline) {
        [void][Awake]::SetThreadExecutionState($flags)
        Start-Sleep -Seconds 45
    }
    [void][Awake]::SetThreadExecutionState([uint32]2147483648)
    "end $(Get-Date -f HH:mm:ss)" | Out-File $log -Append -Encoding utf8
} catch {
    "ERROR: $_" | Out-File $log -Append -Encoding utf8
}
