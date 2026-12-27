# The daemon's command line, from `services.hark`.
{ lib, cfg }:
lib.escapeShellArgs (
  [
    (lib.getExe cfg.package)
    "daemon"
    "--live-device"
    cfg.liveDevice
    "--final-device"
    cfg.finalDevice
  ]
  ++ cfg.extraArgs
)
