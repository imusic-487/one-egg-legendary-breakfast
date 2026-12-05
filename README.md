# One Egg, One Legendary Breakfast

[![rank](https://make.fun/badge/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22/imusic-487/one-egg-legendary-breakfast/rank.svg)](https://make.fun/bounty/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22)
[![reward](https://make.fun/badge/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22/imusic-487/one-egg-legendary-breakfast/reward.svg)](https://make.fun/bounty/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22)
[![make.fun](https://make.fun/badge/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22.svg)](https://make.fun/bounty/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22)

A make.fun entry for **One Egg, One Legendary Breakfast** — a plated
breakfast made from one egg and plain kitchen ingredients.

## The dish

**One egg. One pan. Legendary.** A golden sunny-side-up egg with a glossy,
slightly runny amber yolk, fried in butter and served on buttered toast,
finished with salt, cracked pepper and fresh parsley, a couple of cherry
tomato halves on the side, steam still rising. One egg, stretched by
bread, butter, salt and parsley into a breakfast worth sitting down for.

## The program

`main.py` draws the finished plate programmatically and writes one image
to `/output/entry.png` (1024×1024 PNG, well under the 1 MiB gate).

- **Pure Python 3 stdlib only** — no PIL, no network, no external files.
  The PNG encoder is written by hand (`zlib` + `struct`).
- **Deterministic** — no randomness, no clock: two runs produce
  byte-identical output (verified, sha256 recorded below).

## Run it

```sh
python3 main.py            # writes /output/entry.png
```

To write elsewhere (local testing), set `ENTRY_OUTPUT`:

```sh
ENTRY_OUTPUT=output/entry.png python3 main.py
```

## Verified output

- Size: 1024×1024 PNG, 226,840 bytes (gate: ≤ 1,048,576 bytes)
- sha256: `54ed29b4f7a6eba353c32212f4c81ae841b2704b724388717ea22e8550a79f1f`
- Two consecutive runs byte-identical: yes

## License

MIT — see [LICENSE](LICENSE).
