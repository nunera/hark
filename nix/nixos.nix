hark:
{ config, lib, ... }:
let
  cfg = config.services.hark;
in
{
  imports = [ (import ./options.nix hark) ];

  config = lib.mkIf cfg.enable {
    environment.systemPackages = [ cfg.package ];

    systemd.user.services.hark = {
      description = "hark push-to-talk dictation";
      partOf = [ "graphical-session.target" ];
      after = [
        "graphical-session.target"
        "pipewire.service"
      ];
      wantedBy = [ "graphical-session.target" ];
      serviceConfig = {
        ExecStart = import ./exec-start.nix { inherit lib cfg; };
        Restart = "on-failure";
        RestartSec = 2;
      };
    };
  };
}
