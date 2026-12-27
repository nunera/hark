# hark

Push-to-talk dictation for NixOS and [niri](https://github.com/niri-wm/niri). Hold a key and talk, and the words show up in whatever window you're in. Whisper runs on your own machine, so no audio leaves it.

Text appears while you speak. When you let go, a second pass over the whole recording fixes what the first one got wrong.

It only does English, and it only works on niri. I've tested it on one laptop: an Intel Core Ultra 7 256V, which has an NPU and an Arc GPU.

## Using an AI agent

Point your agent at this repo and have it read [`AGENTS.md`](AGENTS.md):

> Set up hark on my machine from ~/Projects/hark. Read AGENTS.md first and follow it.

## Install

Add the input. Use the path to your clone, or the URL you cloned from:

```nix
inputs.hark.url = "git+file:///home/you/Projects/hark";
```

Then import one of the two modules and turn it on:

```nix
# NixOS configuration
imports = [ inputs.hark.nixosModules.default ];
services.hark.enable = true;
```

```nix
# or Home Manager
imports = [ inputs.hark.homeManagerModules.default ];
services.hark.enable = true;
```

Add a key bind to your niri config. [`niri/toggle.kdl`](niri/toggle.kdl) starts on one press and stops on the next, and works on niri 26.04. [`niri/hold.kdl`](niri/hold.kdl) is proper hold-to-talk, but needs a niri newer than 26.04.

Switch, log out and back in, then run:

```sh
hark doctor
```

The whole thing takes about 1.2 GiB, model included.

## Hardware

hark picks devices by itself. The live passes prefer the NPU, then the GPU, then the CPU. The final pass prefers the GPU, then the CPU.

Time to transcribe a 10 second clip on the test laptop:

| Device | Seconds |
|---|---|
| GPU | 0.16 |
| NPU | 0.19 |
| CPU | 0.71 |

So a CPU is fine, though the live text lags a bit. Only Intel GPUs and NPUs count here, because hark runs Whisper through OpenVINO. They need their drivers:

```nix
hardware.graphics.enable = true;
hardware.graphics.extraPackages = [ pkgs.intel-compute-runtime ];  # GPU
hardware.cpu.intel.npu.enable = true;                               # NPU
```

To choose yourself, set `services.hark.liveDevice` and `services.hark.finalDevice` to `"NPU"`, `"GPU"` or `"CPU"`.

## Good to know

- hark stays with the window you started in. If you switch windows it stops typing and leaves what's there. It can't tell when you switch tabs inside a window.
- The microphone is only open during a dictation. With the toggle bind, that means until you press the key again.
- Live text stops after 28 seconds, since Whisper listens in 30 second windows. The final pass still covers everything you said.
- Whisper makes up text when it hears silence, so quiet audio is skipped. If hark ignores you, lower the threshold: `services.hark.extraArgs = [ "--speech-threshold" "0.004" ];` (the default is 0.008).
- The first start compiles the model for the NPU and takes about 10 seconds. After that it's cached in `~/.cache/hark`.

## Credits

The model is [whisper-base-fp16-ov](https://huggingface.co/OpenVINO/whisper-base-fp16-ov), OpenAI's Whisper base converted by the OpenVINO team. The code is MIT licensed.
