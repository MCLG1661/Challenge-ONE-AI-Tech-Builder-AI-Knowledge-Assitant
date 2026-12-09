import unittest
from prime_knowledge.limits import RateLimiter

class LimitTests(unittest.TestCase):
    def test_actor_isolation_and_reset(self):
        now=[0]
        limiter=RateLimiter(limit=2,window=10,clock=lambda:now[0])
        self.assertTrue(limiter.allow("A"))
        self.assertTrue(limiter.allow("A"))
        self.assertFalse(limiter.allow("A"))
        self.assertTrue(limiter.allow("B"))
        now[0]=10
        self.assertTrue(limiter.allow("A"))

    def test_capacity(self):
        now=[0]
        limiter=RateLimiter(capacity=1,window=10,clock=lambda:now[0])
        self.assertTrue(limiter.allow("A"))
        self.assertFalse(limiter.allow("B"))
        now[0]=10
        self.assertTrue(limiter.allow("B"))
