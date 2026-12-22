# SPDX-License-Identifier: Apache-2.0
"""Unihertz Titan 2 Elite rules that the shared device checks cannot express."""
import re
import tomllib
import unittest
from pathlib import Path

DEVICE = Path(__file__).resolve().parents[1]
ROOT = DEVICE.parents[2]


def toml(path):
    return tomllib.loads(path.read_text())


class UnihertzTitan2Elite(unittest.TestCase):
    def setUp(self):
        self.device = toml(DEVICE / "device.toml")
        self.boot = toml(DEVICE / "boot.toml")
        self.soc = toml(ROOT / "socs" / "mediatek" / "mt6878" / "soc.toml")
        self.guide = (DEVICE / "INSTALL.md").read_text()

    def test_guide_writes_only_boot_b(self):
        writes = re.findall(r"^fastboot\s+(?:flash|erase|format)(?::\S+)?\s+(\S+)", self.guide, re.M)
        self.assertEqual(writes, ["boot_b"])
        self.assertEqual(self.boot["partition"], "boot_b")

    def test_android_stays_on_slot_a(self):
        # Android lives on slot a and Luma on slot b; a guide that checks for
        # the other slot, or switches the active slot to a, would install over
        # the wrong system. The switcher to Android is a tool, not set_active.
        self.assertIn("current-slot", self.guide)
        self.assertIn("must say `a`", self.guide)
        self.assertNotIn("set_active a", self.guide)
        self.assertNotIn("boot_a", self.boot["partition"])

    def test_identity_partitions_are_preserved(self):
        identity = {"nvram", "nvdata", "nvcfg", "protect1", "protect2", "proinfo"}
        self.assertLessEqual(identity, set(self.device["install"]["preserve"]))
        for partition in identity:
            self.assertIn(f"`{partition}`", self.guide)

    def test_android_boot_chain_is_preserved_and_stock(self):
        chain = {"boot_a", "init_boot_a", "dtbo_a", "dtbo_b", "vbmeta_a", "vbmeta_b",
                 "vendor_boot_a", "vendor_boot_b", "modem_a", "modem_b"}
        self.assertLessEqual(chain, set(self.device["install"]["preserve"]))
        self.assertEqual(self.boot["dtbo"]["policy"], "stock")
        self.assertEqual(self.boot["avb"]["vbmeta"], "untouched")
        self.assertEqual(self.boot["avb"]["footer"], "hash")

    def test_misc_stays_writable(self):
        # The boot-slot record and the first-boot success marker live in misc;
        # preserving it would break the slot machinery.
        self.assertNotIn("misc", set(self.device["install"]["preserve"]))
        self.assertIn("`misc`", self.guide)

    def test_kernel_is_a_future_luma_family_tag(self):
        kernel = self.device["kernel"]
        # No source lock and no in-repository patches: the kernel is the one
        # Luma kernel with the mt6878 family branch merged (docs/kernel.md).
        self.assertNotIn("source_lock", kernel)
        self.assertNotIn("patches", kernel)
        self.assertTrue(kernel["tag"].startswith("luma-kernel-"))
        self.assertTrue(kernel["tag"].endswith("-" + kernel["release"]))
        self.assertEqual(self.soc["kernel"]["branch"], "mt6878")
        self.assertEqual(self.soc["kernel"]["repository"], "https://github.com/SimplyLuma/linux")

    def test_cmdline_boots_the_builtin_dtb_from_the_card(self):
        args = self.boot["cmdline"]["args"]
        self.assertIn("rdinit=/init", args)      # built-in initramfs, microSD root
        self.assertIn("clk_ignore_unused", args)  # LK hands clocks over in use
        self.assertIn("pd_ignore_unused", args)
        self.assertIn("panic=5", args)            # a failed start retries the slot
        self.assertNotIn("enforcing=0", args)

    def test_boot_format_is_inherited_from_the_soc(self):
        # The device states only what differs: the Android v4 image, its page
        # size and the A/B slots come from the family.
        self.assertEqual(self.soc["boot"]["format"], "android-boot-v4")
        self.assertEqual(self.soc["boot"]["page_size"], 4096)
        self.assertEqual(self.soc["boot"]["slots"], "ab")
        self.assertFalse(self.soc["boot"]["dtb_in_boot_image"])
        self.assertNotIn("format", self.boot)
        self.assertNotIn("page_size", self.boot)

    def test_firmware_is_listed_not_shipped(self):
        rows = (DEVICE / "firmware.manifest").read_text().splitlines()
        self.assertEqual(rows[0].split("\t")[1], str(self.device["firmware"]["files"]))
        files = [r.split("\t")[3] for r in rows[1:] if r.startswith("F\t")]
        self.assertEqual(len(files), self.device["firmware"]["files"])
        # Per-phone calibration copied into the same store, never listed:
        # it is radio identity data.
        self.assertNotIn("WIFI", files)
        self.assertNotIn("BT_Addr", files)

    def test_userspace_requirements_are_package_names(self):
        requires = self.device["userspace"]["rpm_requires"]
        for name in requires:
            self.assertRegex(name, r"^[a-z0-9][a-z0-9+_.-]*$")
        # The platform package carries connsys/audio/slot machinery; the
        # out-of-tree CONNSYS modules ship beside it.
        self.assertIn("luma-titan2e-platform", requires)
        self.assertIn("titan2e-kernel-modules", requires)


if __name__ == "__main__":
    unittest.main()
