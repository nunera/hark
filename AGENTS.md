# Instructions for AI agents

To set hark up on a machine, follow sections 1 to 3. To change this repo, read section 4.

## 1. Check the machine

These are read-only:

```sh
uname -m                              # must be x86_64
grep ^ID= /etc/os-release             # nixos
echo "$XDG_CURRENT_DESKTOP"; niri --version
systemctl --user is-active pipewire graphical-session.target
lspci -nn | grep -Ei 'vga|display|processing accel'
ls /dev/accel /dev/dri
```

- **niri is required.** hark asks niri which window has focus so it never types into the wrong one. On another compositor, stop and tell the user.
- **`graphical-session.target` must be active**, because it starts the service. It is when niri runs as a session (`niri-session`, or `programs.niri.enable`).
- **Intel GPU or NPU:** add the drivers in step 2. Anything else, NVIDIA and AMD included, runs on the CPU and needs no driver.

## 2. Install

1. Read the user's NixOS config and any agent instructions in it. Note whether it uses Home Manager and where its niri config lives.
2. Add the flake input. `HARK_URL` is this repo's remote (`git remote get-url origin`), or `git+file:///absolute/path/to/this/clone` if it has none:

   ```nix
   inputs.hark.url = "HARK_URL";
   ```

   Leave its nixpkgs pin alone at first: that is the tested combination. `inputs.hark.inputs.nixpkgs.follows = "nixpkgs"` saves disk once it works.
3. Import **one** module, `inputs.hark.homeManagerModules.default` in a Home Manager config or `inputs.hark.nixosModules.default` in a NixOS config, and set `services.hark.enable = true;`. `inputs` must reach that file through `specialArgs` / `extraSpecialArgs`. Options: `nix/options.nix`.
4. For Intel hardware, add what is missing to the NixOS config:

   ```nix
   hardware.graphics.enable = true;
   hardware.graphics.extraPackages = [ pkgs.intel-compute-runtime ];  # Xe and Arc graphics
   # hardware.graphics.extraPackages = [ pkgs.intel-compute-runtime-legacy1 ];  # Gen8, Gen9, Gen11 graphics
   hardware.cpu.intel.npu.enable = true;  # only if lspci shows an NPU
   ```

5. Add the bind inside the user's existing `binds` block. Try `niri validate -c niri/hold.kdl` with their niri: if it passes use `niri/hold.kdl`, otherwise `niri/toggle.kdl` (niri 26.04 rejects `press`/`release`). Check that `Mod+BackSpace` is free, and ask for another key if it isn't. Then run `niri validate` on their config.
6. Build the system without switching. Then ask the user to approve the switch.

Done when the switch succeeded and `systemctl --user cat hark` prints the unit. If the service has not started, `systemctl --user start hark`; a GPU or NPU driver added in step 4 may need a reboot.

## 3. Verify

Run `hark doctor` in the user's niri session. It opens the microphone for a second and types nothing. Every line must say `ok`, and the `devices` line must list the hardware you added drivers for.

Then ask the user to focus a text field, dictate a sentence and say what appeared. Only that proves it works, so report it as untested until they answer.

| Symptom | Cause and fix |
|---|---|
| `fail niri` or `fail keyboard` | You are outside the session (SSH, TTY). Take `NIRI_SOCKET` and `WAYLAND_DISPLAY` from `systemctl --user show-environment` |
| `fail microphone` | Wrong or muted default source: `wpctl status`, `wpctl set-default ID` |
| `devices` misses the GPU or NPU | Driver not loaded: redo step 4, reboot |
| `fail daemon` | The first start compiles the model for about 10 s. After that, read `journalctl --user -u hark` |
| Service restarts in a loop after picking a device | That device can't run the model. Set `services.hark.liveDevice` and `finalDevice` to `"CPU"` |
| The key does nothing | niri can't find `hark`. Bind the full path from `command -v hark` |
| State goes to `idle` but no text | Speech under the threshold. Compare the peak in `hark doctor` while the user talks, then lower `--speech-threshold` through `services.hark.extraArgs` |
| State `aborted` | Focus moved to another window during the dictation. Intended |

`hark status` prints the state, and the journal logs each change.

## 4. Change this repo

Keep these true. Each one fixes a bug that is hard to see:

- `keyboard.py` sends modifier state with every key. The user is holding Super while it types, and without this the letters become shortcuts.
- `keyboard.py` sends BackSpace as `<FK24>`. A key the user is physically holding counts as already pressed, so its own keycode gets lost.
- ASCII goes out on real US key positions. Electron and Chromium drop characters on made-up keycodes.
- Text the live passes committed is only rewritten by the final pass (`Agreement` in `text.py`).
- The microphone opens before anything else in a session, and `paths.py` stays free of heavy imports. Otherwise the first word is cut off.
- `model.nix` pins a Hugging Face revision and one hash for all files. Change them together.

Before you commit (new files must be tracked first, or the flake doesn't see them):

```sh
nix fmt
nix flake check       # builds the package, which runs the unit tests
```

The tests cover transcript logic and device choice only. For audio, typing or session changes, stop the service, run `$(nix build --no-link --print-out-paths)/bin/hark daemon`, and have the user dictate into a text editor and an Electron app.
