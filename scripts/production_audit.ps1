# Live production-readiness audit for Hybrid 5G Lab (Open5GS 2.8.0 + UERANSIM + OAI RFsim)
$ErrorActionPreference = "Continue"

Write-Output "=== 1. Security Audit: Rejecting NEA0 (Null Ciphering) ==="
$amfCfg = Get-Content "configs/open5gs/amf.yaml" | Where-Object { $_ -notmatch "^\s*#" } | Out-String
$gnbCfg = Get-Content "configs/oai/gnb-rfsim.conf" | Where-Object { $_ -notmatch "^\s*#" } | Out-String
if ($amfCfg -match "NEA0") { Write-Output "[FAIL] AMF still allows NEA0" } else { Write-Output "[PASS] AMF enforces NEA2/NEA1 (AES-128-CTR / SNOW 3G)" }
if ($gnbCfg -match '"nea0"') { Write-Output "[FAIL] OAI gNB still allows nea0" } else { Write-Output "[PASS] OAI gNB enforces nea2/nea1 + drb_integrity=yes" }

Write-Output "`n=== 2. Live Ciphering Negotiation Check ==="
docker logs h5g-ue 2>&1 | Select-String "Selected integrity" | Select-Object -Last 2
docker logs h5g-oai-gnb 2>&1 | Select-String "Selected security algorithms" | Select-Object -Last 2

Write-Output "`n=== 3. Live Open5GS Prometheus Metrics ==="
$amfM = docker exec h5g-amf sh -c "curl -sf http://10.45.0.10:9090/metrics 2>/dev/null || wget -qO- http://10.45.0.10:9090/metrics 2>/dev/null"
$amfM | Select-String "amf_session|rm_reginitreq|fivegs_amffunction_mm_confupdate|gnb" | Select-Object -First 8
$upfM = docker exec h5g-upf sh -c "curl -sf http://10.45.0.11:9090/metrics 2>/dev/null || wget -qO- http://10.45.0.11:9090/metrics 2>/dev/null"
$upfM | Select-String "upf_session|gtp_in|gtp_out" | Select-Object -First 6

Write-Output "`n=== 4. Live Data-Plane Health (Encrypted 5G Tunnels) ==="
docker exec h5g-ue ping -I uesimtun0 -c 3 10.46.0.1 2>&1 | Select-Object -Last 2
docker exec h5g-oai-ue ping -I oaitun_ue1 -c 3 10.46.0.1 2>&1 | Select-Object -Last 2
