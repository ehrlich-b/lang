#!/usr/bin/env python3
"""Exercise real baseline inventories against short synthetic suite logs."""
import json
from pathlib import Path
import unittest

from run_baseline import check_skips

SKIPS = json.loads(Path(__file__).with_name('baseline_skips.json').read_text())
END = 'All tests passed!'
C = 'SKIP C reader fixtures (requires Linux x86-64)'
LINUX, MAC, WASM = 'llvm-linux', 'llvm-macos', 'llvm-wasm32'


class SkipLedgerTest(unittest.TestCase):
    def reject(self, profile, lines, suite, skip, *, combined=True):
        with self.subTest(profile=profile, lines=lines):
            with self.assertRaises(RuntimeError) as failure:
                check_skips('\n'.join(lines), profile, combined=combined)
            self.assertIn(suite, str(failure.exception))
            self.assertIn(skip, str(failure.exception))

    def test_native(self):
        for profile, suffix in ((LINUX, []), (MAC, [C])):
            lines = [*reversed(SKIPS[profile]), 'Passed: 300 / 300', END]
            native = check_skips('\n'.join(lines), profile)
            self.assertEqual(native[profile]['actual'], sorted(SKIPS[profile]))
            ledger = check_skips('\n'.join(lines + suffix), profile, combined=True)
            self.assertEqual(ledger['c-reader'], {'expected': suffix, 'actual': suffix})
            self.reject(profile, lines + [C], 'after LLVM', C, combined=False)
            self.reject(profile, lines[:-1], profile, END)

    def test_llvm_mutations(self):
        for profile, suffix in ((LINUX, []), (MAC, [C])):
            lines = SKIPS[profile]
            extra = 'SKIP replacement'
            for changed, skip in ((lines + [extra], extra), (lines + lines[:1], lines[0]),
                                  (lines[1:] + [extra], extra), (lines[1:], lines[0])):
                self.reject(profile, changed + [END] + suffix, profile, skip)
            self.reject(profile, lines[1:] + [END, lines[0]] + suffix, profile, lines[0])

    def test_c_reader(self):
        mac = SKIPS[MAC]
        self.reject(MAC, mac + [C, END], MAC, C)
        self.reject(MAC, mac + [END], 'c-reader', C)
        self.reject(MAC, mac + [END, C, C], 'c-reader', C)
        self.reject(LINUX, SKIPS[LINUX] + [END, C], 'c-reader', C)
        self.reject(MAC, mac + [END, C, 'SKIP unknown'], 'c-reader', 'SKIP unknown')

    def test_wasm(self):
        lines = SKIPS[WASM]
        ledger = check_skips('\n'.join(reversed(lines)), WASM)
        self.assertEqual(ledger[WASM]['actual'], sorted(lines))
        self.reject(WASM, lines[1:], WASM, lines[0], combined=False)
        self.reject(WASM, lines + lines[:1], WASM, lines[0], combined=False)


if __name__ == '__main__':
    unittest.main()
