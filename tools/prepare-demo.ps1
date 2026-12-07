#Requires -Version 7.0
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
function New-Secret { return [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLower() }
if (!(Test-Path .env.demo)) {
    $names = @('POSTGRES_PASSWORD','APP_SECRET_KEY','DEVICE_MASTER_KEY','TELEMETRY_API_KEY','GATEWAY_API_KEY','DIGISTAR_DEMO_KEY','FEEDING_MQTT_PASSWORD','GATEWAY_MQTT_PASSWORD')
    $lines = @($names | ForEach-Object { "$_=$(New-Secret)" })
    $lines += "DEFAULT_ADMIN_PASSWORD=$(New-Secret)",'DIGISTAR_DEMO_PASSWORD=DemoTulip2026!','DEMO_CYCLE_SECONDS=180'
    Set-Content -LiteralPath .env.demo -Value $lines -Encoding utf8
}
foreach ($line in Get-Content .env.demo) {
    if ($line -match '^([A-Z_]+)=(.*)$') { [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process') }
}
$certDir = Join-Path (Get-Location) 'deploy/runtime/certs'
New-Item -ItemType Directory -Force -Path $certDir | Out-Null
if (!(Test-Path "$certDir/server.crt")) {
    $caRsa = [System.Security.Cryptography.RSA]::Create(3072)
    $caRequest = [System.Security.Cryptography.X509Certificates.CertificateRequest]::new('CN=SpecAgro Demo CA', $caRsa, 'SHA256', [System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
    $caRequest.CertificateExtensions.Add([System.Security.Cryptography.X509Certificates.X509BasicConstraintsExtension]::new($true,$false,0,$true))
    $caRequest.CertificateExtensions.Add([System.Security.Cryptography.X509Certificates.X509KeyUsageExtension]::new([System.Security.Cryptography.X509Certificates.X509KeyUsageFlags]::KeyCertSign,$true))
    $caCert = $caRequest.CreateSelfSigned([DateTimeOffset]::UtcNow.AddDays(-1), [DateTimeOffset]::UtcNow.AddYears(2))
    $rsa = [System.Security.Cryptography.RSA]::Create(3072)
    $request = [System.Security.Cryptography.X509Certificates.CertificateRequest]::new('CN=digistar-mqtt',$rsa,'SHA256',[System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
    $san = [System.Security.Cryptography.X509Certificates.SubjectAlternativeNameBuilder]::new()
    $san.AddDnsName('digistar-mqtt'); $san.AddDnsName('localhost'); $san.AddIpAddress([System.Net.IPAddress]::Loopback)
    $request.CertificateExtensions.Add($san.Build())
    $request.CertificateExtensions.Add([System.Security.Cryptography.X509Certificates.X509BasicConstraintsExtension]::new($false,$false,0,$true))
    $cert = $request.Create($caCert,[DateTimeOffset]::UtcNow.AddHours(-1),[DateTimeOffset]::UtcNow.AddYears(1),[System.Security.Cryptography.RandomNumberGenerator]::GetBytes(16))
    [IO.File]::WriteAllText("$certDir/ca.crt",$caCert.ExportCertificatePem())
    [IO.File]::WriteAllText("$certDir/server.crt",$cert.ExportCertificatePem())
    [IO.File]::WriteAllText("$certDir/server.key",$rsa.ExportRSAPrivateKeyPem())
    $rsa.Dispose(); $caRsa.Dispose()
}
Copy-Item deploy/acl.example deploy/runtime/acl
$runtimePath = Join-Path (Get-Location) 'deploy/runtime'
docker run --rm --entrypoint sh -v "${runtimePath}:/work" -e FEEDING_MQTT_PASSWORD -e GATEWAY_MQTT_PASSWORD eclipse-mosquitto:2 -c 'mosquitto_passwd -b -c /work/passwords feeding-backend "$FEEDING_MQTT_PASSWORD" && mosquitto_passwd -b /work/passwords demo-gateway "$GATEWAY_MQTT_PASSWORD" && chmod 644 /work/passwords /work/certs/server.key'
if ($LASTEXITCODE -ne 0) { throw 'Cannot prepare MQTT credentials' }
Write-Host 'Demo prepared. Start: docker compose --env-file .env.demo -f compose.demo.yml up -d --build'
