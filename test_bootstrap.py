"""Offline regression checks for model installation. Never contacts the real Agent."""
import hashlib, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

class Download(unittest.TestCase):
    def test_resume(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,AIDIR_TOOLS=d):
            import bootstrap as b
            root=Path(d)
            data=b'0123456789abcdef'
            calls=[]
            def fake(cmd,**kwargs):
                lo,hi=map(int,cmd[cmd.index('--range')+1].split('-'))
                calls.append((lo,hi))
                target=cmd[cmd.index('-o')+1]
                target.write_bytes(data[lo:hi+1])
                return SimpleNamespace(returncode=0,stdout=b'206')
            sha=hashlib.sha256(data).hexdigest()
            row=('model/file',len(data),sha,'https://example.invalid')
            cache=root/'cache'
            parts=cache/sha
            parts.mkdir(parents=True)
            (parts/'0').write_bytes(data[:8])
            (parts/'8.partial').write_bytes(data[8:11])
            with patch.multiple(b,T=root,cache=cache,chunk=8),patch.object(b.sp,'run',fake):
                self.assertEqual(b.fetch(row).read_bytes(),data)
                self.assertEqual(b.fetch(row).read_bytes(),data)
                self.assertEqual(calls,[(11,15)])
                with self.assertRaisesRegex(RuntimeError,'SHA256'):
                    b.fetch(('model/bad',len(data),'0'*64,row[-1]))
                self.assertFalse((root/'model/bad').exists())

if __name__=='__main__':
    unittest.main()

