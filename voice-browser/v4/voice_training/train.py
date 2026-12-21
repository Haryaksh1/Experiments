"""Fine-tune Whisper on your own recordings (CPU friendly).

    python train.py                       uses data/train1 and data/train2
    python train.py --sessions train1 train2 phone   add more recorded sessions, e.g. from a phone
    python train.py --epochs 8 --lr 1e-5

The encoder (which turns sound into features) stays frozen. Its outputs are computed once per
clip, for the clean clip and AUGMENT_COPIES noisy or speed-changed copies, and cached on disk.
Only the decoder (which turns features into words) trains, which fits an everyday CPU and ~2 GB of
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


def load_clips(session_dirs):
    clips = []
    for folder in session_dirs:
        path = os.path.join(folder, "manifest.jsonl")  # one JSON line per clip: index, file, text, category
        for line in open(path, encoding="utf-8"):
            d = json.loads(line)
            if d.get("file"):
                with wave.open(os.path.join(folder, d["file"])) as w:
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


def train(session_dirs, out_path, base="base", epochs=8, lr=1e-5, batch=8, cache_dir="cache",
          emit=A.print_event):
    """Fine-tunes Whisper's decoder on the clips in session_dirs and saves the best epoch to out_path.
    Events: progress (stage "encode" with done/total, stage "train" with epoch/epochs) and status.
    Returns out_path, or None when training never beat stock Whisper (nothing is saved then)."""
    import whisper

    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    torch.set_num_threads(os.cpu_count())

    clips = load_clips(session_dirs)
    random.Random(0).shuffle(clips)
    n_val = max(2, len(clips) // 10)  # 10% of clips held out to pick the best epoch
    val_clips, train_clips = clips[:n_val], clips[n_val:]
    emit("status", f"{len(train_clips)} training clips, {len(val_clips)} held out for picking the best epoch")

    emit("status", "Loading the speech model...")
    model = whisper.load_model(base, device="cpu")
    tok = whisper.tokenizer.get_tokenizer(model.is_multilingual, num_languages=model.num_languages,
                                          language="en", task="transcribe")

    # Encoder outputs, cached once. Validation uses clean clips only.
    items = [(a, t) for a, t in train_clips] + \
            [(augment(a, rng), t) for a, t in train_clips for _ in range(AUGMENT_COPIES)]
    items += [(a, t) for a, t in val_clips]
    os.makedirs(cache_dir, exist_ok=True)
    feats = np.lib.format.open_memmap(os.path.join(cache_dir, "features.npy"), mode="w+", dtype=np.float16,
                                      shape=(len(items), model.dims.n_audio_ctx, model.dims.n_audio_state))
    model.eval()
    with torch.no_grad():
        for i, (audio, _) in enumerate(items):
            mel = whisper.log_mel_spectrogram(whisper.pad_or_trim(torch.from_numpy(audio)), model.dims.n_mels)
            feats[i] = model.encoder(mel.unsqueeze(0))[0].numpy().astype(np.float16)
            if (i + 1) % 10 == 0 or i + 1 == len(items):
                text = f"  encoded {i + 1}/{len(items)} clips" if (i + 1) % 50 == 0 or i + 1 == len(items) else ""
                emit("progress", text, stage="encode", done=i + 1, total=len(items))
    feats.flush()
    rows = token_rows(tok, [t for _, t in items])
    n_train = len(items) - len(val_clips)
    train_idx, val_idx = list(range(n_train)), list(range(n_train, len(items)))

    for p in model.parameters():
        p.requires_grad = False
    trainable = list(model.decoder.blocks.parameters()) + list(model.decoder.ln.parameters())
    for p in trainable:
        p.requires_grad = True
    opt = torch.optim.AdamW(trainable, lr=lr, weight_decay=0.01)

    def run(idx, train):
        model.train(train)
        total, count = 0.0, 0
        for b in range(0, len(idx), batch):
            ids = idx[b:b + batch]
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
    emit("progress", f"epoch 0  held-out loss {best:.3f}  (stock Whisper)", stage="train", epoch=0, epochs=epochs)
    for epoch in range(1, epochs + 1):
        random.Random(epoch).shuffle(train_idx)
        train_loss = run(train_idx, True)
        val_loss = run(val_idx, False)
        emit("progress", f"epoch {epoch}  train loss {train_loss:.3f}  held-out loss {val_loss:.3f}",
             stage="train", epoch=epoch, epochs=epochs)
        if val_loss < best:
            best, patience = val_loss, 0
            best_state = {k: v.clone() for k, v in model.decoder.state_dict().items()}
        else:
            patience += 1
            if patience >= 2:
                emit("status", "held-out loss stopped improving, stopping early")
                break
    if best_state is None:
        emit("error", "Training never beat stock Whisper on held-out clips, so no model was saved.")
        return None
    model.decoder.load_state_dict(best_state)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    torch.save({"dims": dataclasses.asdict(model.dims), "model_state_dict": model.state_dict()}, out_path)
    emit("status", f"saved {out_path} (held-out loss {best:.3f})")
    return out_path


def export_fast(pt_path, out_dir):
    """Writes a trained .pt as an 8-bit model for the fast engine (faster-whisper), which the app runs:
    a quarter of the RAM and 1.3x the speed in tests. Tokenizer and settings come from the stock small model."""
    import shutil
    from ctranslate2.specs import common_spec, whisper_spec
    from ctranslate2.converters.utils import fuse_linear
    from faster_whisper.utils import download_model

    checkpoint = torch.load(pt_path, map_location="cpu")
    sd = {k: v.float().numpy() for k, v in checkpoint.pop("model_state_dict").items()}
    dims = checkpoint["dims"]
    stock = download_model("small")
    spec = whisper_spec.WhisperSpec(dims["n_audio_layer"], dims["n_audio_head"], dims["n_text_layer"], dims["n_text_head"])

    def linear(spec_, name):
        spec_.weight = sd[name + ".weight"]
        if name + ".bias" in sd:
            spec_.bias = sd[name + ".bias"]

    def norm(spec_, name):
        spec_.gamma, spec_.beta = sd[name + ".weight"], sd[name + ".bias"]

    def attention(spec_, name, cross=False):
        parts = [common_spec.LinearSpec() for _ in range(3)]
        for p, n in zip(parts, ("query", "key", "value")):
            linear(p, f"{name}.{n}")
        if cross:
            fuse_linear(spec_.linear[0], parts[:1])
            fuse_linear(spec_.linear[1], parts[1:])
        else:
            fuse_linear(spec_.linear[0], parts)
        linear(spec_.linear[-1], f"{name}.out")

    enc, dec = spec.encoder, spec.decoder
    linear(enc.conv1, "encoder.conv1")
    linear(enc.conv2, "encoder.conv2")
    enc.position_encodings.encodings = sd["encoder.positional_embedding"]
    norm(enc.layer_norm, "encoder.ln_post")
    for i, layer in enumerate(enc.layer):
        b = f"encoder.blocks.{i}"
        attention(layer.self_attention, f"{b}.attn")
        norm(layer.self_attention.layer_norm, f"{b}.attn_ln")
        linear(layer.ffn.linear_0, f"{b}.mlp.0")
        linear(layer.ffn.linear_1, f"{b}.mlp.2")
        norm(layer.ffn.layer_norm, f"{b}.mlp_ln")
    dec.embeddings.weight = sd["decoder.token_embedding.weight"]
    dec.position_encodings.encodings = sd["decoder.positional_embedding"]
    norm(dec.layer_norm, "decoder.ln")
    dec.projection.weight = sd["decoder.token_embedding.weight"]
    for i, layer in enumerate(dec.layer):
        b = f"decoder.blocks.{i}"
        attention(layer.self_attention, f"{b}.attn")
        norm(layer.self_attention.layer_norm, f"{b}.attn_ln")
        attention(layer.attention, f"{b}.cross_attn", cross=True)
        norm(layer.attention.layer_norm, f"{b}.cross_attn_ln")
        linear(layer.ffn.linear_0, f"{b}.mlp.0")
        linear(layer.ffn.linear_1, f"{b}.mlp.2")
        norm(layer.ffn.layer_norm, f"{b}.mlp_ln")

    config = json.load(open(os.path.join(stock, "config.json"), encoding="utf-8"))
    for key in ("suppress_ids", "suppress_ids_begin", "lang_ids", "alignment_heads"):
        setattr(spec.config, key, config[key])
    vocab = os.path.join(stock, "vocabulary.json")
    spec.register_vocabulary(json.load(open(vocab, encoding="utf-8")) if os.path.exists(vocab) else
                             open(os.path.join(stock, "vocabulary.txt"), encoding="utf-8").read().splitlines())
    spec.validate()
    spec.optimize(quantization="int8")
    tmp = out_dir + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    spec.save(tmp)
    for f in ("tokenizer.json", "preprocessor_config.json"):
        if os.path.exists(os.path.join(stock, f)):
            shutil.copy(os.path.join(stock, f), tmp)
    shutil.rmtree(out_dir, ignore_errors=True)
    os.replace(tmp, out_dir)  # whole folder appears at once, so a crash never leaves half a model
    return out_dir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sessions", nargs="+", default=["train1", "train2"])
    ap.add_argument("--base", default="base")
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--batch", type=int, default=8)
    args = ap.parse_args()
    out = train([os.path.join("data", s) for s in args.sessions], os.path.join("models", f"whisper-{args.base}-me.pt"),
                args.base, args.epochs, args.lr, args.batch)
    if out is None:
        sys.exit(1)


if __name__ == "__main__":
    main()
