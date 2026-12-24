# Dot-source this file to check the host and size the guest in image-boot.ps1.

# Returns the reasons this host cannot run the guest; an empty result means it can.
function Test-GamerHost {
  $system = Get-CimInstance Win32_ComputerSystem
  if (-not $system.HypervisorPresent) {
    $feature = (Get-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform -ErrorAction SilentlyContinue).State
    if ($feature -and $feature -ne 'Enabled') {
      'The Windows feature "Windows Hypervisor Platform" is off. Enable it and restart: Enable-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform -All'
    } else {
      'The Windows hypervisor is not running. Turn on CPU virtualization (AMD SVM or Intel VT-x) in the BIOS, and check that the "Windows Hypervisor Platform" feature is enabled.'
    }
  }
  if ([Environment]::UserInteractive -eq $false -or (Get-Process -Id $PID).SessionId -eq 0) {
    'This is not a desktop session, so QEMU cannot reach the GPU. Start from the signed-in desktop, or through a scheduled task created with /it.'
  }
}

# Returns the guest memory in MB that fits this host now. Windows charges a guest's whole size to
# its commit limit at start and supplies physical memory as the guest uses it, so the guest takes
# the smaller of available memory and available commit, minus a reserve: about 0.5 GB that QEMU uses beyond
# the guest's memory (measured on the Legion Go) and 1 GB left to Windows.
# Returns 0 when less than $minimumMb would be left for the guest.
function Get-GamerGuestMemoryMb([int]$maximumMb = 6144, [int]$minimumMb = 3072, [int]$reserveMb = 1536) {
  $availableMb = [int](Get-Counter '\Memory\Available MBytes').CounterSamples[0].CookedValue
  $availableMb = [Math]::Min($availableMb, [int]((Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory / 1024))
  $guestMb = [Math]::Min($maximumMb, [Math]::Floor(($availableMb - $reserveMb) / 512) * 512)
  if ($guestMb -lt $minimumMb) { return 0 }
  [int]$guestMb
}
