"""One-shot offline ASR worker. Reads a PCM16 mono 16k WAV, returns JSON only."""
import sys,json,wave
from pathlib import Path
import numpy as np
import sherpa_onnx
root=Path(__file__).resolve().parents[1]
model=root/'private_assets/models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17'
recognizer=sherpa_onnx.OfflineRecognizer.from_sense_voice(model=str(model/'model.int8.onnx'),tokens=str(model/'tokens.txt'),num_threads=2,use_itn=True,language='zh',debug=False)
with wave.open(sys.argv[1]) as f:
 if f.getnchannels()!=1 or f.getsampwidth()!=2 or f.getframerate()!=16000:raise ValueError('Expected PCM16 mono 16kHz')
 samples=np.frombuffer(f.readframes(f.getnframes()),dtype=np.int16).astype(np.float32)/32768
stream=recognizer.create_stream();stream.accept_waveform(16000,samples);recognizer.decode_stream(stream)
print(json.dumps({'text':stream.result.text},ensure_ascii=False))
