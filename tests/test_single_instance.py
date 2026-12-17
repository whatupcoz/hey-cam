import unittest

from core import single_instance


class FakeKernel:
    def __init__(self, handle=1234):
        self.handle = handle
        self.closed = []

    def CreateMutexW(self, attributes, owner, name):
        self.name = name
        return self.handle

    def CloseHandle(self, handle):
        self.closed.append(handle)


def kernel(error, handle=1234):
    fake = FakeKernel(handle)
    return fake, (fake, lambda: error)


class SingleInstanceTests(unittest.TestCase):
    def setUp(self):
        single_instance._handle = None

    def test_first_copy_gets_the_lock(self):
        fake, pair = kernel(0)
        self.assertTrue(single_instance.acquire(pair, "win32"))
        self.assertEqual(fake.name, single_instance.NAME)
        self.assertEqual(single_instance._handle, 1234)

    def test_second_copy_is_refused_and_releases_its_handle(self):
        fake, pair = kernel(single_instance.ERROR_ALREADY_EXISTS)
        self.assertFalse(single_instance.acquire(pair, "win32"))
        self.assertEqual(fake.closed, [1234])

    def test_other_systems_never_block(self):
        self.assertTrue(single_instance.acquire(platform="linux"))

    def test_a_failure_of_the_check_never_blocks_the_app(self):
        broken = (FakeKernel(), lambda: 1 / 0)
        self.assertTrue(single_instance.acquire(broken, "win32"))
        self.assertTrue(single_instance.acquire(kernel(0, handle=0)[1], "win32"))


if __name__ == "__main__":
    unittest.main()
