#!/usr/bin/env python3
"""cl:[F-17] Tests fuer ParseMoney (m2dev-client/assets/root/moneyinput.py).
Aufruf: python3 -B test_moneyinput.py   (anderer Client-Pfad: Umgebungsvariable M2DEV_CLIENT)"""
import os
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.environ.get("M2DEV_CLIENT", "/home/claude/m2dev-client"), "assets", "root"))

import moneyinput as m

VALID = (
	("0", 0), ("1", 1), ("1000", 1000), ("0010", 10), ("1999999999", 1999999999),
	("1k", 1000), ("10k", 10000), ("100k", 100000), ("1kk", 1000000), ("10kk", 10000000),
	("100kk", 100000000), ("1kkk", 1000000000), ("1K", 1000), ("2Kk", 2000000),
	("1.000", 1000), ("1,000", 1000), ("1 000", 1000), ("1.000.000", 1000000),
	("1,000,000", 1000000), ("1 000 000", 1000000), ("1.999.999.999", 1999999999),
	("1\u00a0000", 1000), (" 2 k ", 2000), ("\t5kk\n", 5000000), ("1  000 k", 1000000),
	("1.5k", 1500), ("1,5k", 1500), ("1.5kk", 1500000), ("1,5kk", 1500000), ("2,5kk", 2500000),
	("0,5k", 500), ("0.500kk", 500000), ("1,25kkk", 1250000000), ("1.999999999kkk", 1999999999),
	("1,0005kk", 1000500), ("1.000.000k", 1000000000), ("999kk", 999000000), ("0k", 0),
	("1999999.999k", 1999999999), ("1,999999kkk", 1999999000), ("1999999k", 1999999000),
)

INVALID = (
	"k", "kk", "abc", "1m", "1x", "k1", "1k5", "1kk k", "1 k k", "-5", "-5k", "+5", "1.5", "12,34",
	"1.00", "1.000,000", "1,000.000", "1.000 000", "10 00", "1 2", "1..000", ".5k", "5.k", "1,,5k",
	"1.2.3k", "1,0005k", "1.5,5k", "1e3", "0x10", "1.000k", "1,000kk", "1.500kk", "250.000k",
	"\u0661", "\uff11k",
)

TOO_LARGE = (
	"2000000000", "2.000.000.000", "2kkk", "2000000k", "2000kk", "999kkk", "1kkkk", "1kkkkk",
	"99999999999999",
)

EMPTY = ("", "   ", "\t", None)


class ParseMoneyTest(unittest.TestCase):

	def assertCode(self, text, code):
		with self.assertRaises(m.MoneyInputError, msg=repr(text)) as ctx:
			m.ParseMoney(text)
		self.assertEqual(ctx.exception.code, code, repr(text))

	def test_valid(self):
		for text, value in VALID:
			with self.subTest(text=text):
				result = m.ParseMoney(text)
				self.assertIs(type(result), int)
				self.assertEqual(result, value)

	def test_invalid(self):
		for text in INVALID:
			with self.subTest(text=text):
				self.assertCode(text, m.ERROR_INVALID)

	def test_too_large(self):
		for text in TOO_LARGE:
			with self.subTest(text=text):
				self.assertCode(text, m.ERROR_TOO_LARGE)

	def test_empty(self):
		for text in EMPTY:
			with self.subTest(text=text):
				self.assertCode(text, m.ERROR_EMPTY)

	def test_limits(self):
		self.assertEqual(m.GOLD_MAX, 2000000000)
		self.assertEqual(m.MONEY_MAX, 1999999999)
		self.assertLessEqual(len("1 999 999 999"), m.INPUT_MAX_CHARS)

	def test_format_number(self):
		self.assertEqual(m.FormatNumber(0), "0")
		self.assertEqual(m.FormatNumber(1999999999), "1.999.999.999")


if __name__ == "__main__":
	print("Faelle: %d" % (len(VALID) + len(INVALID) + len(TOO_LARGE) + len(EMPTY)))
	unittest.main()
