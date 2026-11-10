"""Explicit, free anonymous model download; no inference, private uploads or credentials."""
import os,json,time
from pathlib import Path
os.environ['HF_HUB_DISABLE_XET']='1';os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
import truststore;truststore.inject_into_ssl()
from huggingface_hub import HfApi,snapshot_download
root=Path(__file__).resolve().parents[1]/'private_assets/models/tts-audition';root.mkdir(parents=True,exist_ok=True)
for key,repo,revision in [('kokoro','mlx-community/Kokoro-82M-bf16','a71e4d38b236d968966a2002c4c895dbd12b1c3c'),('qwen','mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit','049ef77fe8816b536193c0c25f9a214d17921282')]:
 info=HfApi(token=False).model_info(repo,revision=revision,files_metadata=True);print(key,info.sha,'bytes',sum(f.size or 0 for f in info.siblings),flush=True)
 path=root/key
 snapshot_download(repo_id=repo,revision=info.sha,token=False,local_dir=path,allow_patterns=['*.json','*.safetensors','*.txt','*.model','*.tiktoken','*.npz','*.npy','voices/*.safetensors','speech_tokenizer/*','LICENSE*','README*'],max_workers=4)
 (path/'source.json').write_text(json.dumps({'repo':repo,'revision':info.sha,'downloaded':time.time()},ensure_ascii=False,indent=2));print(key,'complete',flush=True)
