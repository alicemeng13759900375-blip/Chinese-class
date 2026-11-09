#!/bin/zsh
cd "$(dirname "$0")"
export OLLAMA_HOST=127.0.0.1:11434
export OLLAMA_MODELS="$PWD/private_assets/models/ollama"
export OLLAMA_NO_CLOUD=1
export OLLAMA_NUM_PARALLEL=2
export OLLAMA_MAX_LOADED_MODELS=1
export OLLAMA_CONTEXT_LENGTH=3072
if [[ ! -x private_assets/runtime/ollama/ollama ]]; then
  echo '缺少私有Ollama程序，请先按 docs/Agent运行与测试说明.md 配置。'
  read -k 1
  exit 1
fi
exec private_assets/runtime/ollama/ollama serve
