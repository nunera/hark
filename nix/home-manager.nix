hark:
{ config, lib, ... }:
let
  cfg = config.services.hark;
in
{
  imports = [ (import ./options.nix hark) ];

  config = lib.mkIf cfg.enable {
    home.packages = [ cfg.package ];

    systemd.user.services.hark = {
      Unit = {
        Description = "hark push-to-talk dictation";
        PartOf = [ "graphical-session.target" ];
        After = [
          "graphical-session.target"
          "pipewire.service"
        ];
      };
      Service = {
        ExecStart = import ./exec-start.nix { inherit lib cfg; };
        Restart = "on-failure";
        RestartSec = 2;
      };
      Install.WantedBy = [ "graphical-session.target" ];
    };
  };
}
