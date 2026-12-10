# Run once from an elevated PowerShell if other devices cannot reach the hub.
# Rules apply only on Private networks and only to the local subnet.
$ErrorActionPreference = 'Stop'
$taskRuleName = 'CancelGroupMics-LocalHub'
if (-not (Get-NetFirewallRule -Name $taskRuleName -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -Name $taskRuleName -DisplayName 'Cancel Group Mics - local devices' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8787,8788 -Profile Private -RemoteAddress LocalSubnet
}
if (-not (Get-NetFirewallRule -Name 'Veyra-Discovery' -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -Name 'Veyra-Discovery' -DisplayName 'Veyra - local room discovery' -Direction Inbound -Action Allow -Protocol UDP -LocalPort 48789 -Profile Private -RemoteAddress LocalSubnet
}
Write-Host 'Veyra local access enabled on Private networks: TCP 8787/8788 and UDP 48789.'
