"""An OS lock prevents two active workers using the same data directory."""
import os


class RuntimeLock:
    def __init__(self,path): self.path,self.file = path,None
    def acquire(self):
        if self.file: return
        self.file = open(self.path,"a+b")
        try:
            if os.name=="nt":
                import msvcrt
                self.file.seek(0); self.file.write(b"0"); self.file.flush(); self.file.seek(0)
                msvcrt.locking(self.file.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            self.file.close(); self.file=None
            raise RuntimeError("Another worker is using this data directory; stop it first") from exc
    def release(self):
        if self.file:
            if os.name=="nt":
                import msvcrt
                self.file.seek(0); msvcrt.locking(self.file.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(),fcntl.LOCK_UN)
            self.file.close(); self.file=None
