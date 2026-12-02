# Builds .venv-cuda next to this script: an isolated GPU environment for ears.
# Needs: uv (https://docs.astral.sh/uv/), Python 3.11 on PATH, and an NVIDIA driver that supports CUDA 13.
# For another CUDA version change the index URL below (https://download.pytorch.org/whl/<cuXXX>).
# Usage (from the ears folder):  powershell -ExecutionPolicy Bypass -File .\setup-cuda-venv.ps1
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$venv = Join-Path $here ".venv-cuda"
$py = Join-Path $venv "Scripts\python.exe"

uv venv $venv --python 3.11
uv pip install --python $py --index-url https://download.pytorch.org/whl/cu130 torch==2.12.1 torchaudio==2.11.0 torchcodec==0.16.0
$rest = Get-Content (Join-Path $here "requirements.txt") | Where-Object { $_ -and $_ -notmatch '^#' -and $_ -notmatch '^(torch|torchaudio|torchcodec)==' }
uv pip install --python $py @rest

# If a system Python has its own nvidia\*\bin folders on PATH, they can shadow this venv's cuDNN
# (error SUBLIBRARY_VERSION_MISMATCH). This strips any PATH entry that looks like "<some python>\site-packages\nvidia\..."
# at interpreter start. Harmless when there is no such entry.
@'
import os
_p = os.environ.get("PATH", "").split(os.pathsep)
def _shadow(d):
    d = d.replace("\\", "/").lower()
    return "/site-packages/nvidia/" in d and ".venv" not in d
os.environ["PATH"] = os.pathsep.join(d for d in _p if not _shadow(d))
'@ | Set-Content -Encoding utf8 (Join-Path $venv "Lib\site-packages\sitecustomize.py")

& $py -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'no GPU seen')"
