# `services.hark` options, shared by the NixOS and Home Manager modules.
hark:
{ lib, pkgs, ... }:
let
  device =
    what:
    lib.mkOption {
      type = lib.types.str;
      default = "auto";
      example = "CPU";
      description = "OpenVINO device for ${what}. `hark doctor` lists the ones present.";
    };
in
{
  options.services.hark = {
    enable = lib.mkEnableOption "hark push-to-talk dictation";
    package = lib.mkOption {
      type = lib.types.package;
      default = hark.packages.${pkgs.stdenv.hostPlatform.system}.default;
      defaultText = lib.literalExpression "hark.packages.\${system}.default";
      description = "The hark package to run.";
    };
    liveDevice = device "the passes that run while you speak";
    finalDevice = device "the pass over the whole recording at the end";
    extraArgs = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      example = [
        "--speech-threshold"
        "0.004"
      ];
      description = "More arguments for `hark daemon`; see `hark daemon --help`.";
    };
  };
}
