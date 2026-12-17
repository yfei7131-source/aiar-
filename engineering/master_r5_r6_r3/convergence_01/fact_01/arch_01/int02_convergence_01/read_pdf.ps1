$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Data.Pdf.PdfDocument,Windows.Data.Pdf,ContentType=WindowsRuntime]
[void][Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
$taskBridge = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
foreach ($src in @('s3','bq25170','csd85301q2')){
 $dir = Join-Path (Get-Location) 'delivery'
 $path = Join-Path $dir ($src+'.pdf')
 $sums = (Get-Content -LiteralPath 'PUBLIC_READS.json' -Raw -Encoding UTF8 | ConvertFrom-Json).$src
 if((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $sums.sha256){throw 'not pinned'}
 $stream=[IO.File]::OpenRead($path)
 $pdf=$taskBridge.MakeGenericMethod([Windows.Data.Pdf.PdfDocument]).Invoke($null,@([Windows.Data.Pdf.PdfDocument]::LoadFromStreamAsync([IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($stream)))).GetAwaiter().GetResult()
 $pages = @{s3=@(78);bq25170=@(3,7,14);csd85301q2=@(1,10)}
 foreach ($p in $pages[$src]){
  $target=Join-Path $dir ($src+$p+'.png')
  $sheet=$pdf.GetPage($p-1)
  $outStream=[Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
  $options=[Windows.Data.Pdf.PdfPageRenderOptions]::new()
  $options.DestinationWidth=1460
  $action=$sheet.RenderToStreamAsync($outStream,$options)
  [void][System.WindowsRuntimeSystemExtensions]::AsTask($action).GetAwaiter().GetResult()
  $outStream.Seek(0)
  $file=[IO.File]::Open($target,'CreateNew')
  [IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($outStream).CopyTo($file)
  $file.Dispose()
  $sheet.Dispose()
  $outStream.Dispose()
  Write-Output ($src+' p'+$p+' '+(Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash)
 }
 $stream.Dispose()
}
