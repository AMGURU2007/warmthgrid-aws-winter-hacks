param(
  [string]$Region = "ap-south-1",
  [string]$AlertEmail = "",
  [switch]$Seed
)

$ErrorActionPreference = "Stop"

if (-not $env:AWS_ACCESS_KEY_ID) {
  $env:AWS_ACCESS_KEY_ID = Read-Host "Enter AWS Access Key ID"
}
if (-not $env:AWS_SECRET_ACCESS_KEY) {
  $sec = Read-Host "Enter AWS Secret Access Key" -AsSecureString
  $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
  $env:AWS_SECRET_ACCESS_KEY = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}
$env:AWS_DEFAULT_REGION = $Region

Write-Host "Ensuring boto3 is installed..." -ForegroundColor Cyan
python -m pip install --quiet boto3

$argsList = @("deploy_aws.py", "--region", $Region)
if ($AlertEmail -ne "") { $argsList += @("--alert-email", $AlertEmail) }
if ($Seed) { $argsList += "--seed" }

python @argsList
