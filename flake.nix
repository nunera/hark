{
  description = "Push-to-talk dictation into the focused window on niri, transcribed locally with Whisper";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};
      hark = pkgs.callPackage ./nix/package.nix { };
    in
    {
      packages.${system} = {
        inherit hark;
        default = hark;
      };

      # Builds against your own nixpkgs.
      overlays.default = final: _prev: { hark = final.callPackage ./nix/package.nix { }; };

      nixosModules.default = import ./nix/nixos.nix self;
      homeManagerModules.default = import ./nix/home-manager.nix self;

      # The package build runs the unit tests.
      checks.${system} = { inherit hark; };

      formatter.${system} = pkgs.nixfmt-tree;
    };
}
