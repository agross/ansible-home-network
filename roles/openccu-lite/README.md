# OpenCCU Lite

1. Define the VM in `host_vars/ccu/proxmox.yml` using the standard `proxmox`
   mapping. Set `proxmox.scsi.scsi0.import: true` alongside its `storage` and
   `size`. The Proxmox role leaves that disk slot empty.
2. Run the site playbook with `--tags vm` to create the VM and configure its
   hardware. Then run it with `--limit ccu --tags openccu-lite`. The role
   delegates to `proxmox.host`. If `scsi0` is empty, it verifies and extracts
   the OVA, attaches the appliance disk, and sets the boot order. The VM must be
   stopped for the import.
3. Start the VM when ready and configure its API credentials. Later runs of
   the same role detect the attached disk and check the running firmware
   through the appliance API. The default HTTPS origin uses the inventory
   hostname and site domain. Override `openccu_lite_api_url` if needed, and
   supply `openccu_lite_api_token` from Vault. The token needs `system:read` and
   `power`. The controller must trust the appliance certificate.

Renovate tracks `openccu_lite_release` for both the initial OVA import and
firmware updates. If the requested firmware is already staged, the role reuses
it. Otherwise, the controller downloads the VM firmware ZIP from
[Gitea releases](https://git.openccu-lite.de/openccu-lite/openccu-lite/releases),
verifies its SHA-256 checksum and uploads it to the appliance. This also works
with appliances whose built-in updater still checks GitHub.

The role checks the staged version before installation and verifies the
running version after reboot.

## Backups on Nest

Create a separate API token with the `backup` scope. Store it as
`vault_iobroker_openccu_lite_backup_token` in
`host_vars/nest/iobroker.vault.yml`. Nest needs to trust the appliance's
HTTPS certificate.

Before Borgmatic creates the ioBroker archive, it exports the appliance's
backup to `/data/iobroker/backups/openccu-lite.sbk` (or `.sbk.age` if
backup encryption is enabled). Restore this file through OpenCCU Lite.
