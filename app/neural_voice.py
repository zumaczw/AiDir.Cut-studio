"""One private CPU or CUDA process per local voice job. No network or global model cache."""
import json
from pathlib import Path
import sys

def main():
    config=json.loads(sys.stdin.buffer.read())
    engine=config['engine']
    if engine != "qwen":
        raise ValueError("Qwen3-TTS only")
    model=Path.cwd()/'models'/engine
    import torch
    import numpy as np
    import soundfile as sf
    gpu = torch.cuda.is_available()
    device = 'cuda:0' if gpu else 'cpu'
    dtype = (torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16) if gpu else torch.float32
    from qwen_tts import Qwen3TTSModel
    tts=Qwen3TTSModel.from_pretrained(str(model),device_map=device,dtype=dtype,attn_implementation='sdpa')
    print('WEIGHTS_READY',engine,device,torch.cuda.max_memory_allocated() if gpu else 0,flush=True)
    if config.get('check'):
        return
    ref=config.get('ref')
    prompt=config.get('prompt','')
    mode=config['mode']
    if not ref or mode not in {"control", "hifi"}:
        raise ValueError("missing Qwen reference")
    opts=dict(ref_audio=ref,x_vector_only_mode=mode!='hifi')
    if mode == 'hifi':
        opts['ref_text'] = prompt
    profile=tts.create_voice_clone_prompt(**opts)
    with torch.inference_mode():
        for i,text in enumerate(config['lines']):
            waves,rate=tts.generate_voice_clone(text=text,language='Auto',voice_clone_prompt=profile)
            audio=waves[0]
            y=np.asarray(audio,dtype='float32').reshape(-1)
            if len(y)<rate*.1 or not np.isfinite(y).all() or np.max(np.abs(y))<.0005:
                raise ValueError('invalid audio')
            sf.write(str(Path(config['out'])/f'take{i}.wav'),y,rate,subtype='PCM_16')

if __name__=='__main__':
    main()
