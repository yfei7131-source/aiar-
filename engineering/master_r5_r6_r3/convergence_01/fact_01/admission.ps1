$root=Join-Path (Get-Location) 'aiar_master_r5r6r3'
$branch='agent/master-r5-r6-r3';$parent='d1cd3a86388016a6d096040155975e49e383674a';$scope='engineering/master_r5_r6_r3/convergence_01/fact_01'
Set-Location -LiteralPath $root
$log=@()
function Read-AdmissionData([string]$exe,[string[]]$argv) {
 $v=(& $exe @argv 2>&1 | Out-String).Trim();$rc=$LASTEXITCODE
 $script:log+=@([pscustomobject]@{exe=$exe;args=$argv;rc=$rc;output=$v})
 if($rc -ne 0){throw "$exe rc $rc $v"};return $v
}
if((Read-AdmissionData git @('branch','--show-current')) -ne $branch){throw 'branch'}
if((Read-AdmissionData git @('rev-parse','HEAD')) -ne $parent){throw 'HEAD'}
if((Read-AdmissionData git @('status','--porcelain=v1','-uall')) -ne ''){throw 'changes'}
if((Read-AdmissionData git @('remote','get-url','origin')) -ne 'https://github.com/yfei7131-source/aiar-.git'){throw 'origin'}
if((Read-AdmissionData git @('ls-remote','--exit-code','origin',"refs/heads/$branch")).Split()[0] -ne $parent){throw 'remote drift'}
if((Read-AdmissionData gh @('repo','view','yfei7131-source/aiar-','--json','viewerPermission','-q','.viewerPermission')) -notin 'ADMIN','WRITE','MAINTAIN'){throw 'repo grant'}
if((Read-AdmissionData gh @('api','--method','GET',('repos/yfei7131-source/aiar-/rules/branches/'+$branch.Replace('/','%2F')),'--jq','[.[]|.type]')) -ne '[]'){throw 'branch rules changed'}
if(Test-Path -LiteralPath $scope){throw 'existing scope'}
$receipt=Get-Content -LiteralPath 'engineering/master_r5_r6_r3/ic01_r1z_closure/delivery/GIT_RECEIPT.json' -Raw -Encoding UTF8 | ConvertFrom-Json
$push=$receipt.commands | Where-Object { $_.argv[1] -eq 'push' -and $_.rc -eq 0 }
if($receipt.commit -ne $parent -or $receipt.remote -ne $parent -or $receipt.branch -ne $branch -or !$push){throw 'no prior push evidence'}
$me=[System.Security.Principal.WindowsIdentity]::GetCurrent()
$ids=@($me.User.Value)+@($me.Groups | ForEach-Object { $_.Value })
$acl=@()
$existing=Split-Path -Parent $scope
while(!(Test-Path -LiteralPath $existing)){$existing=Split-Path -Parent $existing}
$g=Read-AdmissionData git @('rev-parse','--absolute-git-dir')
$c=Read-AdmissionData git @('rev-parse','--path-format=absolute','--git-common-dir')
foreach($item in @($existing,$g,(Join-Path $c 'objects'),(Join-Path $c 'refs/heads'))){
 $attr=Get-Item -Force -LiteralPath $item
 if($attr.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'reparse'}
 $a=(Get-Acl -LiteralPath $item).GetAccessRules($true,$true,[System.Security.Principal.SecurityIdentifier]) | Where-Object {$_.IdentityReference.Value -in $ids}
 $grants=@($a | Where-Object { $_.AccessControlType -eq 'Allow' -and ($_.FileSystemRights -band 6) -eq 6 -and ($_.PropagationFlags -band 2) -eq 0 })
 $inherit=@($a | Where-Object { $_.AccessControlType -eq 'Allow' -and (([int]$_.FileSystemRights -band 0x50000000) -or ([int]$_.FileSystemRights -band 6) -eq 6) -and ([int]$_.InheritanceFlags -band 3) -eq 3 })
 $denies=@($a | Where-Object {$_.AccessControlType -eq 'Deny' -and ($_.FileSystemRights -band 6)})
 $acl+=@([pscustomobject]@{path=$attr.FullName;current_identity_or_group_create_file_and_subdir=$grants.Count;child_grants=$inherit.Count;deny=$denies.Count})
 if(!$grants.Count -or !$inherit.Count -or $denies.Count){throw "insufficient access evidence $item"}
}
$memory=(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory
$disk=(Get-PSDrive D).Free
$runtime=Read-AdmissionData python @('-B','-I','-c','import sys,csv,json,zipfile,hashlib,zlib;print(sys.version.split()[0],zlib.ZLIB_RUNTIME_VERSION)')
if($memory -lt 65536 -or $disk -lt 67108864){throw 'resource'}
[pscustomobject]@{phase='DEC-159 delta only';time=(Get-Date -Format o);cwd=$root;targetAbsent=$true;ACL=$acl;diskBytes=$disk;availableKiB=$memory;previousPushProof=$push;priorReceipt='engineering/master_r5_r6_r3/ic01_r1z_closure/delivery/GIT_RECEIPT.json';commands=$log;admission='PASS for scoped work using matching inherited ACL and prior successful same branch commit/push, write and fresh push confirmed only upon real work. No probe.'} | ConvertTo-Json -Depth 8 -Compress
