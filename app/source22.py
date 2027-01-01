from pathlib import Path
import json,sys
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'studioPR/bridge'))
b=json.load(sys.stdin.buffer)
if b['action']=='lookup':
    import file_graph
    result=file_graph.lookup(SimpleNamespace(tools=Path(b['tools'])),b['folder'],b['text'])
else:
    import reference_sample
    result=reference_sample.collect(b['text'],Path(b['out']),Path(b['tools']))
print(json.dumps(result))
