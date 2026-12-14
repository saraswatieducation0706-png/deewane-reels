#!/usr/bin/env bash
# Install DIG Voice (cloud, CPU only). Run once per cloud run, only when it is needed
# (ElevenLabs used up for GATE90; ElevenLabs + Sarvam used up for the job videos and Christ's Blessings).
# Takes ~3-5 min. Models are downloaded on first use into ~/.cache/digvoice (IndicF5 needs env HF_TOKEN).
set -e
PIP="python3 -m pip install -q --break-system-packages"
python3 -c "import torch" 2>/dev/null || $PIP torch torchaudio --index-url https://download.pytorch.org/whl/cpu
$PIP "transformers<5" librosa soundfile numpy tqdm matplotlib huggingface_hub pydub safetensors \
     vocos "x_transformers==1.44.4" torchdiffeq einops jieba pypinyin \
     "kokoro==0.9.4" "misaki[en]>=0.9.4"
python3 -c "import spacy; spacy.load('en_core_web_sm')" 2>/dev/null || python3 -m spacy download en_core_web_sm -q || true
python3 "$(dirname "$0")/digvoice.py" check
