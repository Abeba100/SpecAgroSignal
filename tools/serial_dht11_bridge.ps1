param(
    [string]$PortName = "COM3",
    [string]$GatewayUrl = "http://localhost:8080/api/v1/readings",
    [string]$GatewayApiKey = $env:SPECAGRO_GATEWAY_API_KEY
)

$ErrorActionPreference = "Stop"
if ([string]::IsNullOrWhiteSpace($GatewayApiKey)) {
    throw "Set SPECAGRO_GATEWAY_API_KEY or pass -GatewayApiKey before starting the bridge."
}

$serialPort = [System.IO.Ports.SerialPort]::new($PortName, 115200, "None", 8, "One")
$serialPort.ReadTimeout = 2000
$serialPort.NewLine = "`n"
$serialPort.DtrEnable = $false
$serialPort.RtsEnable = $false
$celsiusUnit = ([string][char]0x00B0) + "C"
$lastSentAt = [DateTime]::MinValue

try {
    $serialPort.Open()
    Write-Host "DHT11 bridge started on $PortName at 115200 baud."
    Write-Host "Close this window to stop."
    Start-Sleep -Seconds 2
    $serialPort.DiscardInBuffer()

    while ($true) {
        try {
            $line = $serialPort.ReadLine().Trim()
        }
        catch [System.TimeoutException] {
            continue
        }

        if (-not $line) {
            continue
        }

        Write-Host "ESP32: $line"
        if ($line -notmatch '^Temperature:\s*(-?\d+(?:\.\d+)?)\s*C,\s*Humidity:\s*(\d+(?:\.\d+)?)\s*%$') {
            continue
        }

        # Ignore a possible burst of old duplicate lines from the USB serial buffer.
        if (([DateTime]::UtcNow - $lastSentAt).TotalMilliseconds -lt 1500) {
            continue
        }
        $lastSentAt = [DateTime]::UtcNow

        $temperature = [double]::Parse($Matches[1], [Globalization.CultureInfo]::InvariantCulture)
        $humidity = [double]::Parse($Matches[2], [Globalization.CultureInfo]::InvariantCulture)
        $readings = @(
            @{ code = "temp"; value = $temperature; unit = $celsiusUnit },
            @{ code = "humidity"; value = $humidity; unit = "%" }
        )

        foreach ($reading in $readings) {
            $payload = @{
                zone = "section-a"
                code = $reading.code
                value = $reading.value
                unit = $reading.unit
                device_name = "Training DHT11"
            }
            $body = $payload | ConvertTo-Json -Compress
            try {
                $null = Invoke-RestMethod `
                    -Method Post `
                    -Uri $GatewayUrl `
                    -Headers @{ "X-Gateway-Key" = $GatewayApiKey } `
                    -ContentType "application/json; charset=utf-8" `
                    -Body ([Text.Encoding]::UTF8.GetBytes($body)) `
                    -TimeoutSec 5
                Write-Host "Sent $($reading.code)=$($reading.value) $($reading.unit)"
            }
            catch {
                Write-Warning "Gateway is unavailable: $($_.Exception.Message)"
            }
        }
    }
}
catch {
    Write-Error "Cannot open $PortName. Close Arduino Serial Monitor and check the USB cable. $($_.Exception.Message)"
}
finally {
    if ($serialPort.IsOpen) {
        $serialPort.Close()
    }
    $serialPort.Dispose()
}
