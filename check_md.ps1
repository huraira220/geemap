$f = 'C:\Users\LENOVO\Documents\Default Project\Pir_e_Kamil_Urdu.md'
$nums = Get-Content $f -Encoding UTF8 |
    Select-String -Pattern '^## صفحہ (\d+)$' |
    ForEach-Object { [int]$_.Matches[0].Groups[1].Value }

Write-Output ("headings: {0}  first: {1}  last: {2}" -f $nums.Count, $nums[0], $nums[-1])

$set = [System.Collections.Generic.HashSet[int]]::new()
foreach ($n in $nums) { [void]$set.Add($n) }

$missing = @()
for ($i = 1; $i -le $nums[-1]; $i++) { if (-not $set.Contains($i)) { $missing += $i } }
Write-Output ("missing pages: {0}" -f $missing.Count)
if ($missing.Count -gt 0 -and $missing.Count -le 30) { Write-Output (" -> " + ($missing -join ',')) }

$dupes = $nums | Group-Object | Where-Object { $_.Count -gt 1 }
Write-Output ("duplicate pages: {0}" -f $dupes.Count)

foreach ($d in 'spread', 'halves') {
    $p = "C:\Users\LENOVO\Documents\Default Project\ocr_work\$d"
    $s = (Get-ChildItem $p -File | Measure-Object -Property Length -Sum).Sum
    Write-Output ("{0} : {1} MB" -f $d, [math]::Round($s / 1MB, 0))
}
