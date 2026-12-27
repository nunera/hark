import unittest

from hark.devices import FINAL, LIVE, choose


class ChooseTest(unittest.TestCase):
    def test_auto_falls_back_to_what_exists(self):
        self.assertEqual(choose("auto", LIVE, ["CPU", "GPU", "NPU"]), "NPU")
        self.assertEqual(choose("auto", LIVE, ["CPU"]), "CPU")
        self.assertEqual(choose("auto", FINAL, ["CPU", "NPU"]), "CPU")

    def test_auto_recognises_numbered_gpus(self):
        self.assertEqual(choose("auto", FINAL, ["CPU", "GPU.0", "GPU.1"]), "GPU")

    def test_explicit_device_wins(self):
        self.assertEqual(choose("GPU.1", LIVE, ["CPU", "GPU.0", "GPU.1", "NPU"]), "GPU.1")


if __name__ == "__main__":
    unittest.main()
