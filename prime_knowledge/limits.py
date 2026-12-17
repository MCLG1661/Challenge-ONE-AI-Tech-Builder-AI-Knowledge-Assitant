"""Single-process fixed-window limiter for authenticated pilot traffic."""
import time
from threading import Lock

class RateLimiter:
    def __init__(self, limit=30, window=60, capacity=10000, clock=time.monotonic):
        if any(type(v) is not int or v<1 for v in (limit,window,capacity)):
            raise ValueError("Invalid limits")
        self.limit,self.window,self.capacity=limit,window,capacity
        self.clock=clock
        self.entries={}
        self.lock=Lock()

    def allow(self,actor):
        with self.lock:
            now=self.clock()
            expired=[key for key,(end,count) in self.entries.items() if end<=now]
            for key in expired:
                del self.entries[key]
            if actor not in self.entries:
                if len(self.entries)>=self.capacity:
                    return False
                self.entries[actor]=(now+self.window,1)
                return True
            end,count=self.entries[actor]
            if count>=self.limit:
                return False
            self.entries[actor]=(end,count+1)
            return True
