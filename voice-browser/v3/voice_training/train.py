"""Fine-tune Whisper on your own recordings (CPU friendly).

    python train.py                       uses data/train1 and data/train2
    python train.py --sessions train1 train2 phone   add more recorded sessions, e.g. from a phone
    python train.py --epochs 8 --lr 1e-5

The encoder (which turns sound into features) stays frozen. Its outputs are computed once per
clip, for the clean clip and AUGMENT_COPIES noisy or speed-changed copies, and cached on disk.
Only the decoder (which turns features into words) trains, which fits a laptop CPU and ~2 GB of
free RAM. The best model by held-out loss is saved to models/whisper-<base>-me.pt, which the app
loads by setting WHISPER_MODEL to that path.
Only the decoder trains. If the accent is still misheard, unfreezing the top encoder blocks is the next step.
"""
import argparse
import dataclasses
import json
import os
import random
import sys
import wave

import numpy as np
import torch
import torch.nn.functional as F

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import assistant as A  # noqa: E402  same vocabulary hint the app uses, so training matches live decoding

AUGMENT_COPIES = 2


def load_clips(sessions):
    clips = []
    for s in sessions:
        path = os.path.join("data", s, "manifest.jsonl")  # one JSON line per clip: index, file, text, category
        for line in open(path, encoding="utf-8"):
            d = json.loads(line)
            if d.get("file"):
                with wave.open(os.path.join("data", s, d["file"])) as w:
                    audio = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
                clips.append((audio, d["text"]))
    return clips


def augment(audio, rng):
    """Speed ±8%, gain, and background noise at 5 to 30 dB SNR, like a different day or room."""
    speed = rng.uniform(0.92, 1.08)
    n = int(len(audio) / speed)
    audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)
    audio *= rng.uniform(0.6, 1.4)
    rms = np.sqrt(np.mean(audio ** 2)) + 1e-8
    noise_rms = rms / 10 ** (rng.uniform(5, 30) / 20)
    audio += rng.normal(0, noise_rms, len(audio)).astype(np.float32)
    return np.clip(audio, -1, 1)


def token_rows(tok, texts):
    """Decoder input/target pairs laid out exactly like whisper.transcribe(initial_prompt=HINT)."""
    prompt = [tok.sot_prev] + tok.encode(" " + A.WHISPER_HINT.strip())
    sot = list(tok.sot_sequence_including_notimestamps)
    rows = []
    for t in texts:
        seq = prompt + sot + tok.encode(" " + t.strip()) + [tok.eot]
        first_target = len(prompt) + len(sot) - 1  # only learn the transcript, not the prompt
        rows.append((seq[:-1], seq[1:], first_target))
    return rows


def batch_loss(model, feats, rows, eot):
    length = max(len(r[0]) for r in rows)
    inp = torch.full((len(rows), length), eot, dtype=torch.long)
    tgt = torch.full((len(rows), length), -100, dtype=torch.long)
    for i, (x, y, start) in enumerate(rows):
        inp[i, :len(x)] = torch.tensor(x)
        tgt[i, start:len(y)] = torch.tensor(y[start:])
    logits = model.decoder(inp, feats)
    return F.cross_entropy(logits.reshape(-1, logits.size(-1)), tgt.reshape(-1), ignore_index=-100)


def main():
    import whisper

    ap = argparse.ArgumentParser()
    ap.add_argument("--sessions", nargs="+", default=["train1", "train2"])
    ap.add_argument("--base", default="base")
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--batch", type=int, default=8)
    args = ap.parse_args()
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    torch.set_num_threads(os.cpu_count())

    clips = load_clips(args.sessions)
    random.Random(0).shuffle(clips)
    n_val = max(2, len(clips) // 10)  # 10% of clips held out to pick the best epoch
    val_clips, train_clips = clips[:n_val], clips[n_val:]
    print(f"{len(train_clips)} training clips, {len(val_clips)} held out for picking the best epoch")

    model = whisper.load_model(args.base, device="cpu")
    tok = whisper.tokenizer.get_tokenizer(model.is_multilingual, num_languages=model.num_languages,
                                          language="en", task="transcribe")

    # Encoder outputs, cached once. Validation uses clean clips only.
    items = [(a, t) for a, t in train_clips] + \
            [(augment(a, rng), t) for a, t in train_clips for _ in range(AUGMENT_COPIES)]
    items += [(a, t) for a, t in val_clips]
    os.makedirs("cache", exist_ok=True)
    feats = np.lib.format.open_memmap("cache/features.npy", mode="w+", dtype=np.float16,
                                      shape=(len(items), model.dims.n_audio_ctx, model.dims.n_audio_state))
    model.eval()
    with torch.no_grad():
        for i, (audio, _) in enumerate(items):
            mel = whisper.log_mel_spectrogram(whisper.pad_or_trim(torch.from_numpy(audio)), model.dims.n_mels)
            feats[i] = model.encoder(mel.unsqueeze(0))[0].numpy().astype(np.float16)
            if (i + 1) % 50 == 0 or i + 1 == len(items):
                print(f"  encoded {i + 1}/{len(items)} clips")
    feats.flush()
    rows = token_rows(tok, [t for _, t in items])
    n_train = len(items) - len(val_clips)
    train_idx, val_idx = list(range(n_train)), list(range(n_train, len(items)))

    for p in model.parameters():
        p.requires_grad = False
    trainable = list(model.decoder.blocks.parameters()) + list(model.decoder.ln.parameters())
    for p in trainable:
        p.requires_grad = True
    opt = torch.optim.AdamW(trainable, lr=args.lr, weight_decay=0.01)

    def run(idx, train):
        model.train(train)
        total, count = 0.0, 0
        for b in range(0, len(idx), args.batch):
            ids = idx[b:b + args.batch]
            f = torch.from_numpy(np.asarray(feats[ids], dtype=np.float32))
            with torch.set_grad_enabled(train):
                loss = batch_loss(model, f, [rows[i] for i in ids], tok.eot)
            if train:
                opt.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(trainable, 1.0)
                opt.step()
            total, count = total + loss.item() * len(ids), count + len(ids)
        return total / count

    best, best_state, patience = run(val_idx, False), None, 0
    print(f"epoch 0  held-out loss {best:.3f}  (stock Whisper)")
    for epoch in range(1, args.epochs + 1):
        random.Random(epoch).shuffle(train_idx)
        train_loss = run(train_idx, True)
        val_loss = run(val_idx, False)
        print(f"epoch {epoch}  train loss {train_loss:.3f}  held-out loss {val_loss:.3f}")
        if val_loss < best:
            best, patience = val_loss, 0
            best_state = {k: v.clone() for k, v in model.decoder.state_dict().items()}
        else:
            patience += 1
            if patience >= 2:
                print("held-out loss stopped improving, stopping early")
                break
    if best_state is None:
        sys.exit("Training never beat stock Whisper on held-out clips, so no model was saved.")
    model.decoder.load_state_dict(best_state)
    os.makedirs("models", exist_ok=True)
    out = os.path.join("models", f"whisper-{args.base}-me.pt")
    torch.save({"dims": dataclasses.asdict(model.dims), "model_state_dict": model.state_dict()}, out)
    print(f"saved {out} (held-out loss {best:.3f})")


if __name__ == "__main__":
    main()
