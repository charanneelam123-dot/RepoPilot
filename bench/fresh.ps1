param([long]$RunId, [int]$Round=1, [int]$MaxRounds=3)
$ErrorActionPreference='Stop'
if (!$RunId -or $Round -lt 1 -or $MaxRounds -gt 9) {throw 'Set a baseline run ID and bounded rounds'}
$uri='https://api.github.com/repos/charanneelam123-dot/RepoPilot';$token=(("protocol=https`nhost=github.com`n`n"| git credential fill) -match '^password=') -replace '^password=','';$headers=@{Authorization="Bearer $token"};
function Invoke-CheckedGit {
    git @args
    if ($LASTEXITCODE) {throw 'Git failed'}
}
for ($i=$Round; $i -le $MaxRounds+1; $i++){
    Write-Output "Checking run $RunId"
    do {
        $job=Invoke-RestMethod -MaximumRetryCount 4 -RetryIntervalSec 10 "$uri/actions/runs/$RunId" -Headers $headers
        if($job.name -ne 'Fresh autonomous trials'){throw 'Wrong workflow'}
        if($job.status -ne 'completed'){Start-Sleep -Seconds 30}
    }while($job.status -ne 'completed')
    if($job.conclusion -ne 'success'){throw 'Infrastructure failure'}
    $arts=(Invoke-RestMethod -MaximumRetryCount 4 -RetryIntervalSec 10 "$uri/actions/runs/$RunId/artifacts" -Headers $headers).artifacts
    foreach($a in $arts){
        $name=$a.name
        if($name -notmatch '^history-native[0-9]$'){continue}
        $file="reports/$name-$RunId.zip"
        Invoke-WebRequest -MaximumRetryCount 4 -RetryIntervalSec 10 $a.archive_download_url -Headers $headers -OutFile $file
        $zip=[System.IO.Compression.ZipFile]::OpenRead((Resolve-Path $file))
        $reader=[System.IO.StreamReader]::new($zip.GetEntry("$name.jsonl").Open())
        $data=$reader.ReadToEnd()
        $reader.Dispose()
        $zip.Dispose()
        [IO.File]::WriteAllText((Join-Path $PWD "reports/$name-$RunId.jsonl"),$data)
    }
    $rows=Get-Content "reports/history-native*-$RunId.jsonl" | ConvertFrom-Json
    if($rows.Count -ne 105){throw 'Incomplete run'}
    $rows | Group-Object status | Select-Object Name,Count | Out-String | Write-Output
    if($i -gt $MaxRounds -or !($rows | Where-Object status -in unresolved,collection_unresolved)){break}
    $path="bench/newset-$i.jsonl"
    if(Test-Path $path){throw 'Existing round'}
    .venv/Scripts/python -W ignore -m bench.fresh_agent $RunId "reports/newset-$i.jsonl"
    if($LASTEXITCODE){throw "Generation paused at $RunId round $i"}
    Copy-Item "reports/newset-$i.jsonl" $path
    Invoke-CheckedGit add -- $path
    Invoke-CheckedGit commit -m "Replay autonomous holdout round $i from $RunId" -- $path
    $sha=git rev-parse HEAD
    Invoke-CheckedGit push origin HEAD:main
    $RunId=0
    for($j=0;$j -lt 24 -and !$RunId;$j++){
        Start-Sleep -Seconds 10
        $runs=(Invoke-RestMethod -MaximumRetryCount 4 -RetryIntervalSec 10 "$uri/actions/runs?head_sha=$sha" -Headers $headers).workflow_runs
        $RunId=($runs | Where-Object name -eq 'Fresh autonomous trials').id
    }
    if(!$RunId){throw 'Workflow missing'}
}
